#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenAlex Abstract Fetcher
=========================

Reads DOIs from the Ricgraph nodes CSV (path set in config.py) and downloads the corresponding abstracts from the OpenAlex API.

Abstracts are saved as individual .txt files in the texts/ folder, one per DOI,
in the format:

    Title: <title>
    DOI: <doi>

    <abstract text>

Already-downloaded abstracts are skipped on re-runs.

Requirements:
  See requirements.txt
"""

import os
import sys
import time
import logging
import re
import csv
from pathlib import Path
from typing import List
import pyalex
from pyalex import Works
from tqdm import tqdm
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.append(project_root)
from config import YOUR_EMAIL, NODES_CSV

# Set your polite pool email
pyalex.config.email = YOUR_EMAIL

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def safe_filename_from_doi(doi: str) -> str:
    """
    Convert a DOI into a filesystem-safe filename base.

    Args:
        doi: DOI string

    Returns:
        Alphanumeric string safe for use as a filename.
    """
    return re.sub(r'[^a-zA-Z0-9]+', '_', doi).strip('_')


def inverted_index_to_text(inv) -> str | None:
    """
    Convert an OpenAlex abstract_inverted_index to plain text.

    Args:
        inv: inverted index dict mapping words to position lists

    Returns:
        Reconstructed abstract string, or None if input is empty.
    """
    if not inv:
        return None

    words = {}
    for word, positions in inv.items():
        for p in positions:
            words[p] = word

    return " ".join(words[i] for i in sorted(words))


def normalize_doi(doi: str) -> str:
    """
        Strip common DOI prefixes and whitespace.

        Args:
            doi: raw DOI string

        Returns:
            Cleaned DOI string.
        """
    doi = doi.strip()
    doi = doi.replace("https://doi.org/", "")
    doi = doi.replace("http://doi.org/", "")
    doi = doi.replace("doi:", "")
    return doi


def read_dois_from_csv(csv_path: Path) -> List[str]:
    """
    Read unique DOIs from the Ricgraph nodes CSV.

    Expects rows where the 'name' column equals 'DOI' and the 'value'
    column contains the DOI string.

    Args:
        csv_path: path to the nodes CSV file

    Returns:
        List of unique normalized DOI strings.
    """
    dois = set()

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        logger.info(f"CSV columns: {reader.fieldnames}")

        for row in reader:
            if row.get("name") == "DOI":
                doi = row.get("value")
                if doi:
                    dois.add(normalize_doi(doi))

    unique_dois = list(dois)
    logger.info(f"CSV read: {len(unique_dois)} unique DOIs found.")
    return unique_dois


def fetch_and_save_abstract(doi: str, text_dir: Path) -> str:
    """
    Fetch an abstract from OpenAlex and save it as a .txt file.

    Args:
        doi: normalized DOI string
        text_dir: directory to save the abstract file

    Returns:
        Status string, one of:
            "saved"       — abstract fetched and saved
            "no_abstract" — work found but has no abstract
            "not_found"   — DOI not found in OpenAlex
            "error"       — unexpected error during fetch
            "skipped"     — output file already exists
    """
    filename_base = safe_filename_from_doi(doi)
    txt_path = text_dir / f"{filename_base}_abstract.txt"

    if txt_path.exists():
        return "skipped"

    try:
        work = Works()[f"doi:{doi}"]

        inv = work.get("abstract_inverted_index")
        abstract = inverted_index_to_text(inv)

        if not abstract:
            return "no_abstract"

        title = work.get("title", "Untitled")

        content = f"Title: {title}\nDOI: {doi}\n\n{abstract}"
        txt_path.write_text(content, encoding="utf-8")

        return "saved"

    except KeyError:
        return "not_found"

    except Exception as e:
        logger.error(f"❌ Error fetching DOI {doi}: {e}")
        return "error"


def main():
    script_dir = Path(__file__).resolve().parent
    text_dir = script_dir / "texts"
    text_dir.mkdir(parents=True, exist_ok=True)

    csv_path = Path(NODES_CSV)

    dois = read_dois_from_csv(csv_path)
    logger.info(f"Total DOIs: {len(dois)}")

    stats = {
        "saved": 0,
        "no_abstract": 0,
        "not_found": 0,
        "error": 0,
        "skipped": 0,
    }

    for doi in tqdm(dois, desc="Fetching abstracts"):
        result = fetch_and_save_abstract(doi, text_dir)
        stats[result] += 1
        time.sleep(0.05)  # polite rate limiting

    print("\n=== RESULTS ===")
    for k, v in stats.items():
        print(f"{k:12}: {v}")
    print(f"Total processed: {sum(stats.values())}")


if __name__ == "__main__":
    main()