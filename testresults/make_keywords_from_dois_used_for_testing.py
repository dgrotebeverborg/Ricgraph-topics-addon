"""
OpenAlex Topic Classification Pipeline (TXT abstracts)
=====================================================

Classifies scientific abstracts into standardized OpenAlex Topics using text
embeddings and optionally a local LLM.

Requires topics.jsonl and topics_embeddings.npy to already exist.
Run create_embeddings_from_open_alex_topics.py first if they are missing.

Workflow:
  1) Load topic embeddings from topics_embeddings.npy (built by create_embeddings_from_open_alex_topics.py)
  2) Load .txt abstracts from the texts/ folder
  3) Classify each abstract with three methods:
       - Whole-abstract cosine similarity
       - Sentence-level aggregated cosine similarity
       - (Optional) LLM-generated topics, then mapped to OpenAlex via cosine similarity
  4) Fuse method scores into final_keywords
  5) Validate final_keywords against official OpenAlex topic names
  6) Export:
       - classified_registry.json (tracks classified DOIs to skip on re-runs)
       - nodes.csv and edges.csv updated with TOPIC nodes/edges (paths from config.py)
       - doi_keyword_ricgraph.csv (doi, keyword)
       - doi_keyword_ricgraph_with_ids.csv (doi, topic_display_name, topic_id)
       - classified_abstracts_openalex.csv (full table)
       - classified_abstracts_openalex_extended.csv (multi-file report)

Requirements:
  See requirements.txt
"""

import os
import sys
import re
import atexit
import numpy as np
import pandas as pd
import requests
from collections import defaultdict
import pyalex
import json
from datetime import datetime, timezone
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.append(project_root)
from config import YOUR_EMAIL, NODES_CSV, EDGES_CSV, Willma_api_key


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ===================== Configuration =====================
TEXTS_FOLDER            = "scripts/texts"                      # Folder containing .txt abstracts
TOPICS_JSONL            = "topics.jsonl"                  # Local OpenAlex topics file
EMBEDDINGS_NPY          = "topics_embeddings.npy"      # Cached topic embeddings
RESULT_CSV              = "results/classified_abstracts_openalex.csv"
RICGRAPH_CSV            = "results/doi_keyword_ricgraph.csv"
RICGRAPH_CSV_WITH_IDS   = "results/doi_keyword_ricgraph_with_ids.csv"
EXT_output_DIR          = "results"
CLASSIFIED_REGISTRY     = "results/classified_registry.json"
RESULT_NODES_CSV        = "results/classified-nodes.csv"
RESULT_EDGES_CSV        = "results/classified-edges.csv"

MODEL_NAME              = "sentence-transformers/all-MiniLM-L6-v2"  # consider "sentence-transformers/all-mpnet-base-v2"
TEXT_MODE               = "name+desc+labels"  # "name" | "name+desc" | "name+desc+labels"

pyalex.config.email     = YOUR_EMAIL

# ===================== LLM backend configuratie =====================
BACKEND = "embedding_only"   # "willma" | "llama_local" | "embedding_only"

BACKEND_CONFIGS = {
    "willma": {
        "api_key": Willma_api_key,
        "base_url": "https://willma.surf.nl/api/v0",
        "model": "openai/gpt-oss-120b",
        "max_tokens": 150,
        "temperature": 0.1,
        "top_p": 0.9,
    },
    "llama_local": {
        "model_path": os.path.join(BASE_DIR, "models", "meta-llama-3-8b-instruct.Q4_K_M.gguf"),
        "n_ctx": 2048,
        "n_gpu_layers": -1,  #only use these params if ran on Nvidia gpu
        "max_tokens": 150,
        "temperature": 0.2,
        "top_p": 0.9,
        "top_k": 50,
        "repeat_penalty": 1.1,
    },
    "embedding_only": {},
}

USE_LLM = BACKEND != "embedding_only"

# ===================== TXT abstracts loader =====================
_DOI_RX = re.compile(r"\b(10\.\d{4,9}/\S+)\b")

def _extract_doi_from_text(text: str) -> str | None:
    """
    Extract a DOI from free text, if present.

    Args:
        text: text content

    Returns:
        DOI string or None.
    """
    m = _DOI_RX.search(text)
    return m.group(1).lower() if m else None

def _doi_from_filename(fname: str) -> str:
    """
    Construct a DOI-like identifier from filename (best-effort).

    Args:
        fname: file name

    Returns:
        Lowercased identifier (may be DOI-like if filename encodes it).
    """
    base = os.path.splitext(fname)[0]
    base = re.sub(r"(_abstract|_abs|_txt)$", "", base, flags=re.IGNORECASE)
    parts = base.split("_")
    if len(parts) >= 2 and parts[0].startswith("10"):
        return (parts[0] + "/" + "".join(parts[1:])).lower()
    return base.lower()

def _strip_metadata_lines(lines: list[str]) -> str:
    """
    Remove Title: and DOI: header lines and return the cleaned abstract body.

    Args:
        lines: list of raw lines

    Returns:
        Cleaned abstract string.
    """
    body = []
    for line in lines:
        ls = line.strip().lower()
        if ls.startswith("title:") or ls.startswith("doi:"):
            continue
        body.append(line.rstrip())
    text = "\n".join(body).strip()
    return re.sub(r"\n{3,}", "\n\n", text)

def load_abstracts_from_txt(folder: str, limit: int | None = None, registry: dict | None = None) -> list[dict]:
    """
    Load abstracts from .txt files in a folder, skipping already classified DOIs.

    Args:
        folder: directory containing .txt files
        registry: registry of already classified abstracts
        limit: optional max number of files to read

    Returns:
        List of dicts: [{"doi": str, "abstract": str}, ...]
    """
    if registry is None:
        registry = {}

    sanitized_registry = {
        re.sub(r'[^a-zA-Z0-9]+', '_', doi).strip('_').lower()
        for doi in registry
    }

    records = []
    for filename in os.listdir(folder):
        if not filename.lower().endswith(".txt"):
            continue

        base = os.path.splitext(filename)[0].lower()

        if base in sanitized_registry:
            continue

        full = os.path.join(folder, filename)
        try:
            with open(full, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception as e:
            print(f"Could not read {filename}: {e}")
            continue

        raw = "".join(lines)
        doi = _extract_doi_from_text(raw) or _doi_from_filename(filename)
        abstract = _strip_metadata_lines(lines).strip()
        if doi and abstract:
            records.append({
                "doi": doi.lower().replace("https://doi.org/", "").strip(),
                "abstract": abstract
            })
            if limit and len(records) >= limit:
                break
    print(f"Loaded {len(records)} abstracts from TXT files")
    return records


# ===================== Topics + embeddings =====================
def load_topics_and_embeddings(topics_path: str,
                               embeddings_npy: str,
                               text_mode: str = "name+desc+labels") -> tuple[pd.DataFrame, list[str], np.ndarray]:
    """
    Load OpenAlex topics from JSONL and embeddings from .npy cache.

    Raises FileNotFoundError if either file is missing. run
    create_embeddings_from_open_alex_topics.py first.

    Args:
        topics_path: path to topics.jsonl
        embeddings_npy: path to cached embeddings .npy
        text_mode: unused here, kept for consistency with embedding script

    Returns:
        (topics_df, topic_names, topic_embeddings)
    """
    if not os.path.exists(topics_path):
        raise FileNotFoundError(
            f"{topics_path} not found. Run create_embeddings_from_open_alex_topics.py first."
        )
    if not os.path.exists(embeddings_npy):
        raise FileNotFoundError(
            f"{embeddings_npy} not found. Run create_embeddings_from_open_alex_topics.py first."
        )

    df = pd.read_json(topics_path, lines=True, dtype=False)

    if "id" not in df.columns or "display_name" not in df.columns:
        raise ValueError("Expected 'id' and 'display_name' columns in topics.")
    if df["id"].duplicated().any():
        df = df.drop_duplicates(subset=["id"], keep="last").reset_index(drop=True)

    topic_names = df["display_name"].astype(str).tolist()
    X = np.load(embeddings_npy)

    if X.shape[0] != len(topic_names):
        raise ValueError(
            f"Embedding count ({X.shape[0]}) does not match topic count ({len(topic_names)}). "
            f"Re-run create_embeddings_from_open_alex_topics.py to rebuild the cache."
        )

    print(f"Loaded {len(df)} topics and embeddings {X.shape} from cache.")
    return df, topic_names, X

# ===================== Cosine-based classifiers =====================
def classify_abstract_whole(abstract: str,
                            topic_names: list[str],
                            topic_embeddings: np.ndarray,
                            model: SentenceTransformer,
                            top_k: int = 5) -> list[tuple[str, float]]:
    """
    Compute cosine similarity using the full abstract text.

    Returns:
        List of (topic_name, score) pairs.
    """
    emb = model.encode([abstract], convert_to_numpy=True)
    sims = cosine_similarity(emb, topic_embeddings)[0]
    top_idx = sims.argsort()[-top_k:][::-1]
    return [(topic_names[i], float(sims[i])) for i in top_idx]

def simple_sentence_split(text: str) -> list[str]:
    """
    Split text into sentences with a simple regex heuristic.

    Returns:
        List of sentence strings.
    """
    return re.split(r'(?<=[.!?])\s+', text.strip())

def classify_abstract_by_sentences(abstract: str,
                                   topic_names: list[str],
                                   topic_embeddings: np.ndarray,
                                   model: SentenceTransformer,
                                   top_k: int = 5) -> list[tuple[str, float]]:
    """
    Aggregate cosine similarities over individual sentences in the abstract.

    Returns:
        Top-K topics with highest aggregated scores.
    """
    sentences = simple_sentence_split(abstract)
    topic_scores: dict[str, float] = {}
    for sentence in sentences:
        s = sentence.strip()
        if not s:
            continue
        emb = model.encode([s], convert_to_numpy=True)
        sims = cosine_similarity(emb, topic_embeddings)[0]
        top_idx = sims.argsort()[-top_k:]
        for i in top_idx:
            topic = topic_names[i]
            topic_scores[topic] = topic_scores.get(topic, 0.0) + float(sims[i])
    return sorted(topic_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

# ===================== LLM topic extraction (optional) =====================
_llama_instance = None

def _get_llama_local(cfg: dict):
    """
    Load a local llama.cpp model once. Returns a cached instance or None.
    """
    global _llama_instance
    if _llama_instance is not None:
        return _llama_instance
    try:
        from llama_cpp import Llama
    except Exception as e:
        print(f"[Llama local] llama_cpp import failed: {e}")
        return None
    try:
        print(f"[Llama local] Loading model from: {cfg['model_path']}")
        _llama_instance = Llama(
            model_path=cfg["model_path"],
            n_ctx=cfg["n_ctx"],
            n_gpu_layers=cfg["n_gpu_layers"],
        )
        print("[Llama local] Model loaded.")
        return _llama_instance
    except Exception as e:
        print(f"[Llama local] Model load failed: {e}")
        _llama_instance = None
        return None

def _close_llama_local():
    global _llama_instance
    try:
        if _llama_instance is not None and hasattr(_llama_instance, "close"):
            _llama_instance.close()
    except Exception:
        pass
    finally:
        _llama_instance = None

atexit.register(_close_llama_local)


def _parse_llm_csv(text: str) -> list[str]:
    """
    Parse a comma-separated line of topics into a clean list.

    Returns:
        List of non-empty topic strings.
    """
    if not isinstance(text, str):
        return []
    items = [t.strip().strip(",.;:") for t in text.split(",")]
    return [t for t in items if t]

def build_prompt(abstract: str) -> str:
    return f"""You are a scientific classification assistant.
Return ONLY a comma-separated list of 4 to 10 concise research topics (no extra words).
Use standardized academic phrasing (e.g., Medical informatics, Data privacy, Bayesian statistics).
Do not repeat or number items. Do not add explanations.

Abstract:
{abstract}

Topics:"""

def _generate_topics_willma(abstract: str, cfg: dict) -> list[str]:
    headers = {"X-API-KEY": cfg["api_key"], "Content-Type": "application/json"}
    payload = {
        "model": cfg["model"],
        "messages": [{"role": "user", "content": build_prompt(abstract)}],
        "max_tokens": cfg["max_tokens"],
        "temperature": cfg["temperature"],
        "top_p": cfg["top_p"],
    }
    try:
        r = requests.post(f"{cfg['base_url']}/chat/completions", headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        text = r.json()["choices"][0]["message"]["content"].strip()
        return _parse_llm_csv(text)
    except Exception as e:
        print(f"[WILLMa] Inference error: {e}")
        return []

def _generate_topics_llama_local(abstract: str, cfg: dict) -> list[str]:
    llm = _get_llama_local(cfg)
    if llm is None:
        return []

    def _ask(stops):
        try:
            out = llm(
                build_prompt(abstract),
                max_tokens=cfg["max_tokens"],
                stop=stops,
                temperature=cfg["temperature"],
                top_p=cfg["top_p"],
                top_k=cfg["top_k"],
                repeat_penalty=cfg["repeat_penalty"],
            )
            text = (out.get("choices", [{}])[0].get("text") or "").strip()
            return _parse_llm_csv(text)
        except Exception as e:
            print(f"[Llama local] Inference error: {e}")
            return []

    topics = _ask(stops=["\n\n", "\nAbstract:", "\nTopics:"])
    if not topics:
        topics = _ask(stops=None)
    return topics

def generate_llm_topics(abstract: str, backend: str = BACKEND) -> list[str]:
    """
    Generate topics using the configured backend. Returns [] for
    "embedding_only" (the calling code falls back to embedding similarity).

    Args:
        abstract: abstract text (already truncated by caller)
        backend: one of BACKEND_CONFIGS keys

    Returns:
        List of topic strings (possibly empty).
    """
    if backend == "embedding_only":
        return []

    cfg = BACKEND_CONFIGS[backend]
    if backend == "willma":
        topics = _generate_topics_willma(abstract, cfg)
    elif backend == "llama_local":
        topics = _generate_topics_llama_local(abstract, cfg)
    else:
        raise ValueError(f"Unknown backend: {backend}")

    # Deduplicate while preserving order
    seen, deduped = set(), []
    for t in topics:
        tl = t.lower()
        if tl and tl not in seen:
            seen.add(tl)
            deduped.append(t)
    return deduped[:10]

def match_llm_topics_to_openalex(llm_topics: list[str],
                                 topic_names: list[str],
                                 topic_embeddings: np.ndarray,
                                 model: SentenceTransformer,
                                 top_k: int = 3) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
    """
    Map LLM-generated topics to official OpenAlex topics using cosine similarity.

    Args:
        llm_topics: list of topic strings from the LLM
        topic_names: official OpenAlex topic names
        topic_embeddings: embedding matrix for topics
        model: SentenceTransformer for encoding queries
        top_k: number of nearest topics to return

    Returns:
        (top1_matches, topk_matches) where each is a list of (topic_name, score).
    """
    results_1: list[tuple[str, float]] = []
    results_3: list[tuple[str, float]] = []
    if not llm_topics:
        return results_1, results_3
    for topic in llm_topics:
        emb = model.encode([topic], convert_to_numpy=True)
        sims = cosine_similarity(emb, topic_embeddings)[0]
        top_idx = sims.argsort()[-top_k:][::-1]
        top_matches = [(topic_names[i], float(sims[i])) for i in top_idx]
        if top_matches:
            results_1.append(top_matches[0])
        results_3.extend(top_matches)
    return results_1, results_3


# ===================== Utilities =====================
def format_topic_matches(matches: list[tuple[str, float]]) -> str:
    """
    Format a list of (topic, score) pairs into a semicolon-separated string.
    """
    return "; ".join([f"{name} ({score:.2f})" for name, score in matches])

def truncate_text(text: str, max_words: int = 300) -> str:
    """
    Shorten a text to a maximum number of words.
    """
    return " ".join((text or "").split()[:max_words])

def parse_topic_score_column(col: str | None) -> list[tuple[str, float]]:
    """
    Parse a string like 'Topic (0.83); Topic2 (0.72)' into a list of pairs.

    Args:
        col: scored column string

    Returns:
        List of (topic, score) tuples.
    """
    out: list[tuple[str, float]] = []
    if isinstance(col, str):
        for part in col.split(";"):
            part = part.strip()
            if "(" in part and ")" in part:
                try:
                    topic, score = part.rsplit("(", 1)
                    out.append((topic.strip(), float(score.replace(")", ""))))
                except:
                    pass
    return out

def add_final_keywords_column(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """
    Combine multiple scoring methods into a single final keyword list.

    Args:
        df: results dataframe with scored columns
        top_n: number of final keywords to keep

    Returns:
        DataFrame with a new 'final_keywords' column.
    """
    weights = {
        "top_topics_llm_matched_1a": 1.0,
        "top_topics_whole": 0.8,
        "top_topics_sentences": 0.6,
    }
    finals = []
    for _, row in df.iterrows():
        scores = defaultdict(float)
        for col, w in weights.items():
            for topic, sc in parse_topic_score_column(row.get(col, "")):
                scores[topic] += w * sc
        top = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_n]
        finals.append("; ".join([t for t, _ in top]))
    df["final_keywords"] = finals
    return df

def validate_final_keywords(df: pd.DataFrame,
                            column: str,
                            official_names_set: set[str]) -> pd.DataFrame:
    """
    Keep only official OpenAlex topic names in final_keywords.

    Args:
        df: results dataframe
        column: column name to validate
        official_names_set: set of allowed names (lowercased)

    Returns:
        DataFrame with validated column.
    """
    cleaned = []
    for _, row in df.iterrows():
        names = [x.strip() for x in str(row.get(column, "")).split(";") if x.strip()]
        names_ok = [n for n in names if n.lower() in official_names_set]
        cleaned.append("; ".join(names_ok))
    df[column] = cleaned
    return df

def expand_final_keywords_with_ids(df: pd.DataFrame,
                                   topics_jsonl_path: str,
                                   keyword_column: str = "final_keywords",
                                   output_path: str = "doi_keyword_ricgraph_with_ids.csv") -> None:
    """
    Export DOI-topic pairs with OpenAlex topic IDs.

    Args:
        df: results dataframe
        topics_jsonl_path: path to topics.jsonl
        keyword_column: column containing topic names
        output_path: output csv path
    """
    topics_df = pd.read_json(topics_jsonl_path, lines=True)
    name_to_id = {str(n).lower(): str(i) for n, i in zip(topics_df["display_name"], topics_df["id"])}

    rows = []
    for _, row in df.iterrows():
        doi = str(row.get("doi") or "").strip()
        for name in str(row.get(keyword_column, "")).split(";"):
            nm = name.strip()
            if not nm:
                continue
            tid = name_to_id.get(nm.lower(), "")
            rows.append({"doi": doi, "topic_display_name": nm, "topic_id": tid})
    file_exists = os.path.exists(output_path)
    pd.DataFrame(rows).to_csv(output_path, mode='a', header=not file_exists, index=False)
    print(f"Wrote extended mapping CSV: {output_path}")

def export_doi_keywords_long_format(df: pd.DataFrame,
                                    keyword_column: str = "final_keywords",
                                    output_path: str = "doi_keyword_ricgraph.csv") -> None:
    """
    Export a simple DOI-keyword CSV (one keyword per row).

    Args:
        df: results dataframe
        keyword_column: column with semicolon-separated topic names
        output_path: csv path
    """
    rows = []
    for _, row in df.iterrows():
        doi = (row.get("doi") or "").strip()
        for kw in str(row.get(keyword_column, "")).split(";"):
            if kw.strip():
                rows.append({"doi": doi, "keyword": kw.strip()})
    file_exists = os.path.exists(output_path)
    pd.DataFrame(rows).to_csv(output_path, mode='a', header=not file_exists, index=False)
    print(f"Wrote CSV: {output_path}")

def _name_to_id_map(topics_df: pd.DataFrame) -> dict:
    """
    Build a lowercase name -> OpenAlex topic_id map.

    Args:
        topics_df: topics dataframe

    Returns:
        Dict mapping display_name.lower() to id.
    """
    if not {"id", "display_name"}.issubset(topics_df.columns):
        raise ValueError("topics_df must contain 'id' and 'display_name'")
    return {str(n).lower(): str(i) for n, i in zip(topics_df["display_name"], topics_df["id"])}

def _column_to_long_rows(df: pd.DataFrame,
                         column: str,
                         method_label: str,
                         name2id: dict) -> list[dict]:
    """
    Convert a scored column like 'Topic (0.83); Topic2 (0.72)' into long rows.

    Args:
        df: results dataframe
        column: column name to expand
        method_label: method identifier
        name2id: mapping name.lower() -> topic_id

    Returns:
        List of row dicts for long-format export.
    """
    rows = []
    for _, row in df.iterrows():
        doi = str(row.get("doi") or "").strip()
        scored = parse_topic_score_column(row.get(column, ""))
        for rank, (name, score) in enumerate(scored, start=1):
            topic_id = name2id.get(name.lower(), "")
            rows.append({
                "doi": doi,
                "method": method_label,
                "rank": rank,
                "topic_display_name": name,
                "topic_id": topic_id,
                "score": float(score),
            })
    return rows

def export_extended_csvs(df_results: pd.DataFrame,
                          topics_df: pd.DataFrame,
                          EXT_output_DIR: str = "../results",
                          include_llm_raw: bool = True) -> None:
    """
    Write a multi-csv report:
      - Summary: per-abstract overview
      - Candidates_long: all candidates from all methods with topic_id and scores
      - LLM_raw: raw LLM topics (optional)
      - Topics_snapshot: subset of topics metadata
    """
    os.makedirs(EXT_output_DIR, exist_ok=True)
    name2id = _name_to_id_map(topics_df)

    long_rows = []
    if "top_topics_whole" in df_results.columns:
        long_rows += _column_to_long_rows(df_results, "top_topics_whole", "whole_abstract", name2id)
    if "top_topics_sentences" in df_results.columns:
        long_rows += _column_to_long_rows(df_results, "top_topics_sentences", "sentence_aggregate", name2id)
    if "top_topics_llm_matched_1a" in df_results.columns:
        long_rows += _column_to_long_rows(df_results, "top_topics_llm_matched_1a", "llm_top1", name2id)
    if "top_topics_llm_matched_3b" in df_results.columns:
        long_rows += _column_to_long_rows(df_results, "top_topics_llm_matched_3b", "llm_top3", name2id)
    df_long = pd.DataFrame(long_rows, columns=["doi", "method", "rank", "topic_display_name", "topic_id", "score"])

    summary_cols = [
        "doi",
        "final_keywords",
        "top_topics_whole",
        "top_topics_sentences",
        "top_topics_llm_raw",
        "top_topics_llm_matched_1a",
        "top_topics_llm_matched_3b",
    ]
    summary_cols = [c for c in summary_cols if c in df_results.columns]
    df_summary = df_results.loc[:, summary_cols].copy()

    # --- EXPORT 1: Summary ---
    summary_path = os.path.join(EXT_output_DIR, "extended_report_summary.csv")
    file_exists = os.path.exists(summary_path)
    df_summary.to_csv(summary_path, mode='a', header=not file_exists, index=False)
    print(f"Wrote report: {summary_path}")

    # --- EXPORT 2: Candidates Long ---
    if not df_long.empty:
        df_long.sort_values(by=["doi", "method", "rank"], inplace=True)
        candidates_path = os.path.join(EXT_output_DIR, "extended_report_candidates_long.csv")
        file_exists = os.path.exists(candidates_path)
        df_long.to_csv(candidates_path, mode='a', header=not file_exists, index=False)
        print(f"Wrote report: {candidates_path}")

    # --- EXPORT 3: LLM Raw ---
    if include_llm_raw and "top_topics_llm_raw" in df_results.columns:
        df_llm_raw = df_results.loc[:, ["doi", "top_topics_llm_raw"]].copy()
        llm_raw_path = os.path.join(EXT_output_DIR, "extended_report_llm_raw.csv")
        file_exists = os.path.exists(llm_raw_path)
        df_llm_raw.to_csv(llm_raw_path, mode='a', header=not file_exists, index=False)
        print(f"Wrote report: {llm_raw_path}")

    # --- EXPORT 4: Topics Snapshot ---
    topic_cols_pref = ["id", "display_name", "domain", "field", "subfield", "works_count", "cited_by_count",
                       "updated_date"]
    topic_cols = [c for c in topic_cols_pref if c in topics_df.columns]
    df_topics_snap = topics_df.loc[:, topic_cols].copy()

    topics_snap_path = os.path.join(EXT_output_DIR, "extended_report_topics_snapshot.csv")
    df_topics_snap.to_csv(topics_snap_path, index=False)
    print(f"Wrote report: {topics_snap_path}")

def load_registry(path: str) -> dict:
    """
        Load the classification registry from JSON.

        Args:
            path: path to the registry JSON file

        Returns:
            Dict mapping DOI strings to ISO timestamp strings, or empty dict if file missing.
        """
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_registry(registry: dict, path: str) -> None:
    """
        Persist the classification registry to JSON.

        Args:
            registry: dict mapping DOI strings to ISO timestamp strings
            path: output path for the registry JSON file
        """
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)

def rebuild_nodes_with_dois_and_topics(df: pd.DataFrame, source_csv: str, output_csv: str) -> None:
    """
    Rebuild the Ricgraph nodes CSV with DOI nodes and new TOPIC nodes.

    Keeps all existing DOI nodes intact and replaces all other nodes with
    TOPIC nodes derived from final_keywords.

    TOPIC node convention:
        name     = "TOPIC"
        category = "topic"
        value    = topic display name

    Args:
        df: results dataframe containing 'final_keywords'
        nodes_csv: path to the Ricgraph nodes CSV (will be overwritten)
    """
    base_csv = output_csv if os.path.exists(output_csv) else source_csv
    nodes_df = pd.read_csv(base_csv)

    if base_csv == source_csv:
        doi_nodes = nodes_df[nodes_df["name"] == "DOI"].copy()
    else:
        doi_nodes = nodes_df.copy()

    topic_rows = []

    for kw_str in df.get("final_keywords", []).dropna():
        for kw in kw_str.split(";"):
            topic = kw.strip()
            if not topic:
                continue

            topic_rows.append({
                "name": "TOPIC",
                "category": "topic",
                "value": topic,
                "comment": "",
                "url_main": "",
                "url_other": "",
                "year": "",
                "source_event": "",
                "history_event": "",
                "_key": "",
                "_source": "Ricgraph generated topic",
                "_history": "Import from topic generation",
            })

    if topic_rows:
        topic_df = pd.DataFrame(topic_rows)
        final_nodes_df = pd.concat([doi_nodes, topic_df], ignore_index=True)
    else:
        final_nodes_df = doi_nodes

    os.makedirs(os.path.dirname(output_csv) or ".", exist_ok=True)
    final_nodes_df.to_csv(output_csv, index=False)
    print(f"Updated {output_csv}: {len(topic_rows)} new TOPIC nodes added.")

def rebuild_edges_from_dois_to_topics(df: pd.DataFrame, edges_csv: str) -> None:
    """
    Fully rebuild the Ricgraph edges CSV with DOI -> TOPIC edges.

    Removes all existing edges and writes one edge per (doi, topic) pair.

    Edge schema:
        name_from  = "DOI"
        value_from = doi
        name_to    = "TOPIC"
        value_to   = topic display name

    Args:
        df: results dataframe containing 'doi' and 'final_keywords'
        edges_csv: path to the Ricgraph edges CSV (will be overwritten)
    """
    edge_rows = []

    for _, row in df.iterrows():
        doi = str(row.get("doi", "")).strip()
        if not doi:
            continue

        kw_str = row.get("final_keywords", "")
        if not isinstance(kw_str, str):
            continue

        for kw in kw_str.split(";"):
            topic = kw.strip()
            if not topic:
                continue

            edge_rows.append({
                "name_from": "DOI",
                "value_from": doi,
                "name_to": "TOPIC",
                "value_to": topic,
            })

    edges_df = pd.DataFrame(
        edge_rows,
        columns=["name_from", "value_from", "name_to", "value_to"],
    )

    file_exists = os.path.exists(edges_csv)
    edges_df.to_csv(edges_csv, mode='a', header=not file_exists, index=False)

    print(f"Rebuilt {edges_csv}: {len(edges_df)} edges written")




# ===================== Orchestration =====================
def classify_all(records: list[dict],
                 topic_names: list[str],
                 topic_embeddings: np.ndarray,
                 model: SentenceTransformer,
                 registry=None) -> pd.DataFrame:
    """
    Run all classification methods for a list of abstracts and return a results DataFrame.

    Args:
        records: [{"doi": str, "abstract": str}, ...]
        topic_names: official OpenAlex topic names
        topic_embeddings: embedding matrix for topics
        model: SentenceTransformer used for encoding abstracts/queries
        registry: dict of already-classified DOIs to skip; updated in-place

    Returns:
        DataFrame with per-abstract results for newly classified abstracts only.
    """
    if registry is None:
        registry = {}
    output = []
    for record in records:
        doi = record["doi"]
        if doi in registry:
            print(f"Skipping already classified DOI: {doi}")
            continue

        abstract = record["abstract"]

        # Method 1: whole abstract similarity
        top_whole = classify_abstract_whole(abstract, topic_names, topic_embeddings, model)
        print(f"  Whole-abstract top topic : {top_whole[0][0]} ({top_whole[0][1]:.2f})")

        # Method 2: sentence-level aggregated similarity
        top_sent = classify_abstract_by_sentences(abstract, topic_names, topic_embeddings, model)
        print(f"  Sentence-aggregate top   : {top_sent[0][0]} ({top_sent[0][1]:.2f})")

        # Method 3: LLM topics mapped to OpenAlex
        short_abs = truncate_text(abstract)
        llm_topics = generate_llm_topics(short_abs)

        # Fallback: synthesize topic strings from embedding results if LLM returns nothing
        if not llm_topics:
            if not USE_LLM:
                print(f"  LLM disabled - using embedding fallback for LLM column")
            else:
                print(f"  LLM returned no topics - using embedding fallback")
            fallback = []
            fallback += [t for t, _ in top_whole[:3]]
            fallback += [t for t, _ in top_sent[:2]]
            seen = set()
            tmp = []
            for t in fallback:
                tl = t.lower()
                if tl not in seen:
                    seen.add(tl)
                    tmp.append(t)
            llm_topics = tmp[:5]

        llm_match_1, llm_match_3 = match_llm_topics_to_openalex(llm_topics, topic_names, topic_embeddings, model)
        print(f"  Final LLM-matched top    : {llm_match_1[0][0]} ({llm_match_1[0][1]:.2f})" if llm_match_1 else "  Final LLM-matched top    : none")

        output.append({
            "doi": record["doi"],
            "abstract": abstract,
            "top_topics_whole": "; ".join([f"{t[0]} ({t[1]:.2f})" for t in top_whole]),
            "top_topics_sentences": "; ".join([f"{t[0]} ({t[1]:.2f})" for t in top_sent]),
            "top_topics_llm_raw": "; ".join(llm_topics),
            "top_topics_llm_matched_1a": format_topic_matches(llm_match_1),
            "top_topics_llm_matched_3b": format_topic_matches(llm_match_3),
        })
        registry[doi] = datetime.now(timezone.utc).isoformat()
    return pd.DataFrame(output)


# ===================== Main =====================
if __name__ == "__main__":
    # load registry
    registry = load_registry(CLASSIFIED_REGISTRY)

    # Load abstracts
    print("Loading TXT abstracts...")
    abstracts = load_abstracts_from_txt(TEXTS_FOLDER, registry=registry)

    # Load topics and embeddings
    print("Loading topics and embeddings...")
    # Explicitly load the model onto the GPU with arg ", device="cuda")" below.
    # Note: this requires the installed PyTorch version to have CUDA support.
    embedder = SentenceTransformer(MODEL_NAME)
    topics_df, topic_names, topic_embeddings = load_topics_and_embeddings(
        TOPICS_JSONL, EMBEDDINGS_NPY, text_mode=TEXT_MODE
    )

    # Classify
    print("Classifying abstracts...")
    df_results = classify_all(abstracts, topic_names, topic_embeddings, embedder, registry=registry)

    if df_results.empty:
        print("\n[INFO] No new abstracts to classify (everything was skipped by the registry).")
        print("[INFO] Stopping script to protect existing nodes, edges, and reports from being overwritten.\n")
        print("Done.")
        sys.exit(0)

    # Build final keywords
    print("Computing final keywords...")
    df_results = add_final_keywords_column(df_results)

    # Validate final keywords against official OpenAlex names
    official_names = set(n.lower() for n in topics_df["display_name"].astype(str).tolist())
    df_results = validate_final_keywords(df_results, "final_keywords", official_names)

    # Rebuilds nodes file with doi and final keyword/topic rows
    print("Rebuilding nodes...")
    rebuild_nodes_with_dois_and_topics(
        df=df_results,
        source_csv=NODES_CSV,
        output_csv=RESULT_NODES_CSV
    )

    # Rebuilds edges with connections between topics and dois
    print("Rebuilding edges...")
    rebuild_edges_from_dois_to_topics(
        df=df_results,
        edges_csv=RESULT_EDGES_CSV,
    )

    # Export doi-keyword CSV
    export_doi_keywords_long_format(df_results, output_path=RICGRAPH_CSV)

    # Extended export with topic_id
    expand_final_keywords_with_ids(
        df_results,
        topics_jsonl_path=TOPICS_JSONL,
        keyword_column="final_keywords",
        output_path=RICGRAPH_CSV_WITH_IDS
    )

    # Simple CSV export
    os.makedirs(os.path.dirname(RESULT_CSV), exist_ok=True)
    file_exists = os.path.exists(RESULT_CSV)
    df_results.to_csv(RESULT_CSV, mode='a', header=not file_exists, index=False)
    print(f"Wrote CSV: {RESULT_CSV}")

    # Extended csv exports
    print("Writing extended CSV report sheets...")
    export_extended_csvs(
            df_results,
            topics_df,
            EXT_output_DIR,
            include_llm_raw=True
    )

    print("All exports completed successfully. Updating registry...")
    save_registry(registry, CLASSIFIED_REGISTRY)
    print("Registry updated on disk. Remember to run the construct script (construct_ricgraph_from_csv.py) to bring the DB up to date.")

    print("Done.")