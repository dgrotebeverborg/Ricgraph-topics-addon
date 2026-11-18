import os
import glob
import pandas as pd
import re
from collections import defaultdict

# ===================== Configuration =====================
RESULT_DIRS = [
    "../results/repeatabilitytest1",
    "../results/repeatabilitytest2",
    "../results/repeatabilitytest3"
]

OUTPUT_FILE = "../results/jaccard_vergelijking_resultaten.txt"


def parse_keywords(keyword_str):
    """Split the keyword string into a cleaned set."""
    if not isinstance(keyword_str, str) or not keyword_str.strip():
        return set()
    return {k.strip().lower() for k in keyword_str.split(";") if k.strip()}


def calculate_jaccard(set_a, set_b):
    """Calculate the Jaccard index between two sets."""
    if not set_a and not set_b:
        return 1.0
    return len(set_a & set_b) / len(set_a | set_b)


if __name__ == "__main__":
    output_lines = []

    for directory in RESULT_DIRS:
        test_name = os.path.basename(directory)

        header = f"=== Results for: {test_name} ==="
        print(f"\n{header}")
        output_lines.append("=" * 80)
        output_lines.append(header)
        output_lines.append("=" * 80)

        if not os.path.exists(directory):
            msg = f"Warning: Directory '{directory}' does not exist."
            print(msg)
            output_lines.append(msg + "\n")
            continue

        csv_files = glob.glob(os.path.join(directory, "*.csv"))
        if not csv_files:
            msg = f"No CSV files found in {directory}."
            print(msg)
            output_lines.append(msg + "\n")
            continue

        # Structure: data[backend][run_id][doi] = set(keywords)
        backend_data = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
        print("Reading results and organizing them by run...")

        for file_path in csv_files:
            filename = os.path.basename(file_path)

            # Safely extract the backend name and numeric run identifier
            match = re.search(r'(.+)_run.*?(\d+)', filename, re.IGNORECASE)
            if not match:
                continue

            backend = match.group(1).strip()
            run_id = int(match.group(2))  # Convert '01', '_1', etc. to the integer 1

            try:
                df = pd.read_csv(file_path)
                if "doi" not in df.columns or "final_keywords" not in df.columns:
                    continue
                for _, row in df.iterrows():
                    doi = str(row["doi"]).strip().lower()
                    keywords = parse_keywords(row["final_keywords"])
                    backend_data[backend][run_id][doi].update(keywords)
            except Exception as e:
                print(f"Error reading {filename}: {e}")

        backends = list(backend_data.keys())

        if len(backends) < 2:
            msg = "At least 2 different backends are needed to compare results in this directory."
            print(msg)
            output_lines.append(msg + "\n")
            continue

        output_lines.append(f"{'Backend A':<18} {'vs':<4} {'Backend B':<18} {'Run':<6} {'Mean Jaccard overlap'}")
        output_lines.append("-" * 80)

        for i in range(len(backends)):
            for j in range(i + 1, len(backends)):
                b1 = backends[i]
                b2 = backends[j]

                shared_runs = set(backend_data[b1].keys()) & set(backend_data[b2].keys())

                if not shared_runs:
                    line = f"{b1:<18} {'vs':<4} {b2:<18} {'N/A':<6} No shared runs."
                    print(line)
                    output_lines.append(line)
                    continue

                b1_b2_run_scores = []

                # Process runs in numeric order (1, 2, 3...)
                for run_id in sorted(shared_runs):
                    shared_dois = set(backend_data[b1][run_id].keys()) & set(backend_data[b2][run_id].keys())

                    if not shared_dois:
                        continue

                    jaccard_scores = []
                    for doi in shared_dois:
                        score = calculate_jaccard(backend_data[b1][run_id][doi], backend_data[b2][run_id][doi])
                        jaccard_scores.append(score)

                    if jaccard_scores:
                        avg_run_jaccard = sum(jaccard_scores) / len(jaccard_scores)
                        b1_b2_run_scores.append(avg_run_jaccard)

                        line = f"{b1:<18} {'vs':<4} {b2:<18} {run_id:<6} {avg_run_jaccard:.4f}  ({len(shared_dois)} abstracts)"
                        print(line)
                        output_lines.append(line)

                if b1_b2_run_scores:
                    total_avg = sum(b1_b2_run_scores) / len(b1_b2_run_scores)
                    summary_line = f"{b1:<18} {'vs':<4} {b2:<18} {'TOTAL':<6} {total_avg:.4f}  (Average over {len(shared_runs)} runs)"
                    print(summary_line)
                    output_lines.append(summary_line)
                    output_lines.append("-" * 80)

        output_lines.append("\n")

    if output_lines:
        try:
            os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
            with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                f.write("\n".join(output_lines))
            print(f"\nAll analyses are complete. Results saved to: {OUTPUT_FILE}")
        except Exception as e:
            print(f"\nError saving results: {e}")