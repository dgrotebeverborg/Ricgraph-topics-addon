"""Install the small optional hook into an explicitly selected Ricgraph 3.5 tree."""

import argparse
from pathlib import Path
import shutil
import tomllib

ORIGINAL = "from ricgraph_explorer_topics import _topicspage_bp"
HOOK = """from ricgraph_explorer_topics import _topicspage_bp
# BEGIN optional ricgraph-topics add-on
try:
    from ricgraph_topics.explorer.integration import build_explorer_blueprint
except ModuleNotFoundError as exc:
    if exc.name != 'ricgraph_topics':
        raise
else:
    _topicspage_bp = build_explorer_blueprint()
# END optional ricgraph-topics add-on"""


def install(root):
    root = Path(root).resolve()
    with (root / "pyproject.toml").open("rb") as stream:
        metadata = tomllib.load(stream)
    if metadata.get("project", {}).get("version") != "3.5":
        raise ValueError("Hook supports Ricgraph3.5 only")
    path = root / "ricgraph_explorer/ricgraph_explorer.py"
    text = path.read_text()
    if HOOK in text:
        return False
    if "# BEGIN optional ricgraph-topics add-on" in text or text.count(ORIGINAL) != 1:
        raise ValueError("Unexpected Explorer source; refusing replacement")
    backup = path.with_suffix(".py.before-topics-addon")
    if backup.exists():
        raise ValueError("Existing backup; inspect before reinstalling")
    shutil.copy2(path, backup)
    path.write_text(text.replace(ORIGINAL, HOOK, 1))
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ricgraph-root", type=Path, required=True)
    args = parser.parse_args()
    print(
        "Explorer hook installed; restart Explorer"
        if install(args.ricgraph_root)
        else "Explorer hook already installed"
    )


if __name__ == "__main__":
    main()
