# config_example.py — copy this to config.py and fill in your settings
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

YOUR_EMAIL = "your@email.com"
NODES_CSV = os.path.join(PROJECT_ROOT, "import_export/nodes.csv")
EDGES_CSV = os.path.join(PROJECT_ROOT, "import_export/edges.csv")

OpenAlex_api_key = "OpenAlex_api_key"
Willma_api_key = "Willma_api_key"
