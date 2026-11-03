"""Command-line entry point; this first stage only validates local input."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

from .config import ConfigError, load_settings
from .inputs import InputError, read_manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Validate input for the Ricgraph topics add-on.')
    commands = parser.add_subparsers(dest='command', required=True)
    run = commands.add_parser('run', help='Validate an explicit OpenAlex harvest manifest')
    run.add_argument('--config', type=Path, required=True)
    run.add_argument('--input', type=Path, required=True, help='JSON manifest with source and files')
    run.add_argument('--dry-run', action='store_true', help='Validate only; no model or database calls')
    args = parser.parse_args(argv)
    if not args.dry_run:
        parser.error('Classification is not implemented yet; use --dry-run to validate input.')
    try:
        load_settings(args.config)
        batch = read_manifest(args.input)
    except (ConfigError, InputError) as exc:
        parser.error(str(exc))
    report = {
        'status': 'validation_only',
        'rows_read': batch.rows_read,
        'accepted': len(batch.records),
        'duplicates': batch.duplicates,
        'skipped': len(batch.issues),
        'issues': [dict(asdict(issue), path=str(issue.path)) for issue in batch.issues],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
