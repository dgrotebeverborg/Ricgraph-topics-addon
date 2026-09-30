import os
import glob
import pandas as pd
import re
from collections import defaultdict

# ===================== Configuratie =====================
RESULT_DIRS = [
    "../results/repeatabilitytest1",
    "../results/repeatabilitytest2",
    "../results/repeatabilitytest3"
]

OUTPUT_FILE = "../results/jaccard_vergelijking_resultaten.txt"


def parse_keywords(keyword_str):
    """Splitst de trefwoordenstring naar een opgeschoonde set."""
    if not isinstance(keyword_str, str) or not keyword_str.strip():
        return set()
    return {k.strip().lower() for k in keyword_str.split(";") if k.strip()}


def calculate_jaccard(set_a, set_b):
    """Berekent de Jaccard-index tussen twee sets."""
    if not set_a and not set_b:
        return 1.0
    return len(set_a & set_b) / len(set_a | set_b)


if __name__ == "__main__":
    output_lines = []

    for directory in RESULT_DIRS:
        test_name = os.path.basename(directory)

        header = f"=== Resultaten voor: {test_name} ==="
        print(f"\n{header}")
        output_lines.append("=" * 80)
        output_lines.append(header)
        output_lines.append("=" * 80)

        if not os.path.exists(directory):
            msg = f"Waarschuwing: Map '{directory}' bestaat niet."
            print(msg)
            output_lines.append(msg + "\n")
            continue

        csv_files = glob.glob(os.path.join(directory, "*.csv"))
        if not csv_files:
            msg = f"Geen CSV-bestanden gevonden in {directory}."
            print(msg)
            output_lines.append(msg + "\n")
            continue

        # Structuur: data[backend][run_id][doi] = set(keywords)
        backend_data = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
        print("Resultaten inlezen en structureren per run...")

        for file_path in csv_files:
            filename = os.path.basename(file_path)

            # Extraheer veilig de backend naam en het pure run-cijfer
            match = re.search(r'(.+)_run.*?(\d+)', filename, re.IGNORECASE)
            if not match:
                continue

            backend = match.group(1).strip()
            run_id = int(match.group(2))  # Zet '01', '_1' etc. om naar het pure getal 1

            try:
                df = pd.read_csv(file_path)
                if "doi" not in df.columns or "final_keywords" not in df.columns:
                    continue
                for _, row in df.iterrows():
                    doi = str(row["doi"]).strip().lower()
                    keywords = parse_keywords(row["final_keywords"])
                    backend_data[backend][run_id][doi].update(keywords)
            except Exception as e:
                print(f"Fout bij lezen van {filename}: {e}")

        backends = list(backend_data.keys())

        if len(backends) < 2:
            msg = "Er zijn minimaal 2 verschillende backends nodig om een vergelijking te maken voor deze map."
            print(msg)
            output_lines.append(msg + "\n")
            continue

        output_lines.append(f"{'Backend A':<18} {'vs':<4} {'Backend B':<18} {'Run':<6} {'Gem. Jaccard Overlap'}")
        output_lines.append("-" * 80)

        for i in range(len(backends)):
            for j in range(i + 1, len(backends)):
                b1 = backends[i]
                b2 = backends[j]

                shared_runs = set(backend_data[b1].keys()) & set(backend_data[b2].keys())

                if not shared_runs:
                    line = f"{b1:<18} {'vs':<4} {b2:<18} {'N/A':<6} Geen gemeenschappelijke runs."
                    print(line)
                    output_lines.append(line)
                    continue

                b1_b2_run_scores = []

                # Zorg dat de runs netjes op numerieke volgorde worden verwerkt (1, 2, 3...)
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
                    summary_line = f"{b1:<18} {'vs':<4} {b2:<18} {'TOTAAL':<6} {total_avg:.4f}  (Gemiddelde over {len(shared_runs)} runs)"
                    print(summary_line)
                    output_lines.append(summary_line)
                    output_lines.append("-" * 80)

        output_lines.append("\n")

    if output_lines:
        try:
            os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
            with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                f.write("\n".join(output_lines))
            print(f"\nAlle analyses zijn voltooid. Resultaten zijn opgeslagen in: {OUTPUT_FILE}")
        except Exception as e:
            print(f"\nFout bij het opslaan van de resultaten: {e}")