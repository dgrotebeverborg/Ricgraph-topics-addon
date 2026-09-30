"""
Repeatability Test (DV4) — jaccard index
===============================================
Runs each backend N times on the same fixed abstract set.
Saves per-run CSV + JSON metadata for testlog documentation.

Output per run:
  results/repeatability/<backend>_run<N>_<timestamp>.csv
  results/repeatability/<backend>_run<N>_<timestamp>_meta.json
  results/repeatability/repeatability_summary.json
"""

import os
import sys
import json
import time
import psutil
import torch
from datetime import datetime, timezone

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.append(project_root)

from sentence_transformers import SentenceTransformer
from make_keywords_from_dois import (
    classify_all,
    add_final_keywords_column,
    load_abstracts_from_txt,
    load_topics_and_embeddings,
    reset_token_counter,
    get_token_counter,
    TOPICS_JSONL,
    EMBEDDINGS_NPY,
    MODEL_NAME,
    BACKEND_CONFIGS,
    TEXTS_FOLDER,
    get_error_log,
)

# ===================== Test configuration =====================
BACKENDS_TO_TEST = ["embedding_only", "willma", "llama_local"]
N_RUNS           = 5
OUTPUT_DIR       = "results/repeatabilitytest1"

# ===================== Hardware info =====================
def get_hardware_info() -> dict:
    info = {
        "cpu_count_physical": psutil.cpu_count(logical=False),
        "cpu_count_logical":  psutil.cpu_count(logical=True),
        "ram_total_gb":       round(psutil.virtual_memory().total / 1e9, 1),
        "gpu_available":      torch.cuda.is_available(),
    }
    if torch.cuda.is_available():
        info["gpu_count"] = torch.cuda.device_count()
        info["gpu_names"] = [
            torch.cuda.get_device_name(i)
            for i in range(torch.cuda.device_count())
        ]
        info["gpu_memory_gb"] = [
            round(torch.cuda.get_device_properties(i).total_memory / 1e9, 1)
            for i in range(torch.cuda.device_count())
        ]
    return info

# ===================== Jaccard =====================
def jaccard(set_a: set, set_b: set) -> float:
    if not set_a and not set_b:
        return 1.0
    return len(set_a & set_b) / len(set_a | set_b)

def avg_pairwise_jaccard(topic_sets: list[set]) -> float:
    pairs = [
        jaccard(topic_sets[a], topic_sets[b])
        for a in range(len(topic_sets))
        for b in range(a + 1, len(topic_sets))
    ]
    return round(sum(pairs) / len(pairs), 4) if pairs else 1.0

# ===================== Main =====================
if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("Collecting hardware info...")
    hardware = get_hardware_info()
    print(f"  CPU (physical/logical) : {hardware['cpu_count_physical']}/{hardware['cpu_count_logical']}")
    print(f"  RAM                    : {hardware['ram_total_gb']} GB")
    print(f"  GPU available          : {hardware['gpu_available']}")
    if hardware["gpu_available"]:
        for name, mem in zip(hardware["gpu_names"], hardware["gpu_memory_gb"]):
            print(f"  GPU                    : {name} ({mem} GB)")

    print("\nLoading abstracts (fixed input)...")
    abstracts = load_abstracts_from_txt(TEXTS_FOLDER, registry={})
    print(f"  {len(abstracts)} abstracts loaded — same set used for all runs.\n")

    print("Loading embedder + topics...")
    embedder = SentenceTransformer(MODEL_NAME)
    topics_df, topic_names, topic_embeddings = load_topics_and_embeddings(TOPICS_JSONL, EMBEDDINGS_NPY)

    summary = []

    for backend in BACKENDS_TO_TEST:
        print(f"\n{'='*60}")
        print(f"Backend: {backend}  ({N_RUNS} runs)")
        print(f"{'='*60}")

        run_topic_sets: dict[str, list[set]] = {rec["doi"]: [] for rec in abstracts}
        backend_token_totals = []
        backend_durations = []
        backend_api_errors = []

        for run_n in range(1, N_RUNS + 1):
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            run_label = f"{backend}_run{run_n:02d}_{timestamp}"
            print(f"\n--- Run {run_n}/{N_RUNS} ---")

            reset_token_counter()

            t_start = time.time()
            df = classify_all(
                abstracts,
                topic_names,
                topic_embeddings,
                embedder,
                registry={},
                backend=backend,
            )
            df = add_final_keywords_column(df)
            duration = round(time.time() - t_start, 2)
            backend_durations.append(duration)

            error_log = get_error_log()
            if error_log:
                error_path = os.path.join(OUTPUT_DIR, f"{run_label}_errors.json")
                with open(error_path, "w", encoding="utf-8") as f:
                    json.dump(error_log, f, indent=2)
                print(f"  Errors   : {len(error_log)} logged → {error_path}")
            else:
                print(f"  Errors   : none")

            tokens = get_token_counter()
            backend_api_errors.append(tokens.get("errors", 0))
            n_abstracts = len(df)
            avg_tokens = (
                round(tokens["total"] / n_abstracts, 1)
                if tokens["calls"] > 0 and n_abstracts > 0
                else None
            )
            if tokens["calls"] > 0:
                backend_token_totals.append(tokens["total"])

            # Save CSV
            csv_path = os.path.join(OUTPUT_DIR, f"{run_label}.csv")
            df.to_csv(csv_path, index=False)

            # Save metadata JSON
            meta = {
                "backend":          backend,
                "model":            BACKEND_CONFIGS.get(backend, {}).get("model", "sentence-transformer"),
                "run_number":       run_n,
                "n_abstracts":      n_abstracts,
                "duration_seconds": duration,
                "timestamp_utc":    timestamp,
                "backend_config":   BACKEND_CONFIGS.get(backend, {k: v for k, v in BACKEND_CONFIGS.get(backend, {}).items() if k != "api_key"}),
                "embedding_model":  MODEL_NAME,
                "texts_folder":     TEXTS_FOLDER,
                "token_usage": {
                    "prompt_tokens":            tokens["prompt"],
                    "completion_tokens":        tokens["completion"],
                    "total_tokens":             tokens["total"],
                    "llm_calls":                tokens["calls"],
                    "api_errors":               tokens["errors"],
                    "avg_total_per_abstract":   avg_tokens if avg_tokens is not None else "n/a (embedding_only)",
                },
                "hardware": hardware,
            }
            meta_path = os.path.join(OUTPUT_DIR, f"{run_label}_meta.json")
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2)

            print(f"  Duration : {duration}s")
            print(f"  Tokens   : {tokens['total']} total ({avg_tokens if avg_tokens is not None else 'n/a'} avg/abstract)")
            print(f"  CSV      : {csv_path}")
            print(f"  Meta     : {meta_path}")

            # Collect topic sets per DOI for Jaccard
            for _, row in df.iterrows():
                doi = row["doi"]
                topics = set(
                    t.strip() for t in str(row.get("final_keywords", "")).split(";") if t.strip()
                )
                if doi in run_topic_sets:
                    run_topic_sets[doi].append(topics)

        # Jaccard per DOI averaged over abstract set
        jaccard_scores = [
            avg_pairwise_jaccard(run_topic_sets[doi])
            for doi in run_topic_sets
            if len(run_topic_sets[doi]) == N_RUNS
        ]
        overall_jaccard = round(sum(jaccard_scores) / len(jaccard_scores), 4) if jaccard_scores else None
        avg_tokens_across_runs = (
            round(sum(backend_token_totals) / len(backend_token_totals), 1)
            if backend_token_totals else None
        )

        total_duration = round(sum(backend_durations), 2)
        avg_duration = round(total_duration / len(backend_durations), 2) if backend_durations else 0.0

        summary.append({
            "backend":                  backend,
            "model":                    BACKEND_CONFIGS.get(backend, {}).get("model", "sentence-transformer"),
            "n_runs":                   N_RUNS,
            "n_abstracts":              len(abstracts),
            "avg_jaccard":              overall_jaccard,
            "total_duration_seconds":   total_duration,
            "avg_duration_seconds":     avg_duration,
            "avg_total_tokens_per_run": avg_tokens_across_runs if avg_tokens_across_runs is not None else "n/a",
            "total_tokens_all_runs":    sum(backend_token_totals) if backend_token_totals else "n/a",
            "total_api_errors":         sum(backend_api_errors),
            "backend_config":           BACKEND_CONFIGS.get(backend, {k: v for k, v in BACKEND_CONFIGS.get(backend, {}).items() if k != "api_key"}),
            "hardware":                 hardware,
        })
        print(f"\n  Avg Jaccard ({backend}, {N_RUNS} runs): {overall_jaccard}")
        print(f"  Total Duration: {total_duration}s (Avg: {avg_duration}s)")
        print(f"  Total API Errors: {sum(backend_api_errors)}")

        # Final overview
        table_str = f"{'=' * 125}\n"
        table_str += "REPEATABILITY SUMMARY\n"
        table_str += f"{'=' * 125}\n"
        table_str += (
            f"{'Backend':<20} {'Runs':>6} {'Abstracts':>10} {'Avg Jaccard':>12} "
            f"{'Avg Time(s)':>13} {'Total Time(s)':>15} {'Avg Tokens/Run':>15} {'Total Tokens':>13} {'Errors':>8}\n"
        )
        table_str += "-" * 125 + "\n"
        for s in summary:
            table_str += (
                f"{s['backend']:<20} {s['n_runs']:>6} {s['n_abstracts']:>10} "
                f"{str(s['avg_jaccard']):>12} {s['avg_duration_seconds']:>13.2f} "
                f"{s['total_duration_seconds']:>15.2f} "
                f"{str(s['avg_total_tokens_per_run']):>15} {str(s['total_tokens_all_runs']):>13} {s['total_api_errors']:>8}\n"
            )

        print(f"\n{table_str}")

        txt_path = os.path.join(OUTPUT_DIR, "repeatability_summary_table.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(table_str)

        summary_path = os.path.join(OUTPUT_DIR, "repeatability_summary.json")
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

        print(f"report table (TXT) saved: {txt_path}")
        print(f"Data (JSON) saved: {summary_path}")