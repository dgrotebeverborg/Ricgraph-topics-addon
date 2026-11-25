"""Start the original Explorer with an in-memory topics integration."""

import argparse
import importlib
from pathlib import Path
import sys
import tomllib


def validate_root(root):
    root = Path(root).resolve()
    with (root / 'pyproject.toml').open('rb') as stream:
        metadata = tomllib.load(stream)
    if metadata.get('project', {}).get('version') != '3.5':
        raise ValueError('Explorer integration supports Ricgraph 3.5')
    for name in ('ricgraph_explorer.py', 'ricgraph_explorer_topics.py'):
        if not (root / 'ricgraph_explorer' / name).is_file():
            raise ValueError('Expected original Ricgraph Explorer source layout')
    return root


def create_app(ricgraph_root):
    """Supply the add-on blueprint before the unmodified app imports it.

    The integration exists only in this process. It never patches source files
    or installs a Python-global import hook. Start in a fresh Python process.
    """
    root = validate_root(ricgraph_root)
    if 'ricgraph_explorer' in sys.modules:
        raise RuntimeError('Explorer already imported; use a fresh launcher process')
    # Keep imports from creating or refreshing caches in the upstream tree.
    sys.dont_write_bytecode = True
    appdir = root / 'ricgraph_explorer'
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(appdir))
    topics = importlib.import_module('ricgraph_explorer_topics')
    if Path(topics.__file__).resolve() != (appdir / 'ricgraph_explorer_topics.py').resolve():
        raise RuntimeError('Topics module belongs to another Ricgraph installation')
    from .integration import build_explorer_blueprint

    topics._topicspage_bp = build_explorer_blueprint()
    explorer = importlib.import_module('ricgraph_explorer')
    if Path(explorer.__file__).resolve() != (appdir / 'ricgraph_explorer.py').resolve():
        raise RuntimeError('Explorer module belongs to another Ricgraph installation')
    return explorer.create_ricgraph_explorer_app()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ricgraph-root', required=True, type=Path)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=3030)
    parser.add_argument('--log-level', default='warning')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('port must be between 1 and 65535')
    import uvicorn

    uvicorn.run(create_app(args.ricgraph_root), host=args.host,
                port=args.port, log_level=args.log_level)


if __name__ == '__main__':
    main()
