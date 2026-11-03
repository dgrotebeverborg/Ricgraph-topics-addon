import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

SRC = Path(__file__).resolve().parents[1] / 'src'


def run_cli(tmp_path, *args):
    env = dict(os.environ, PYTHONPATH=str(SRC))
    return subprocess.run([sys.executable, '-m', 'ricgraph_topics.cli', *args],
                          cwd=tmp_path, env=env, capture_output=True, text=True)


def setup_files(tmp_path, source='openalex'):
    config = tmp_path / 'settings.toml'
    config.write_text('[paths]\ncache_path="cache/results.db"\nricgraph_ini="missing.ini"\n')
    data = tmp_path / 'abstracts.csv'
    data.write_text('NAME,CATEGORY,VALUE,ABSTRACT\nDOI,article,10.1234/a,secret abstract\n'
                    'DOI,article,,another secret\n')
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({'source': source, 'files': ['abstracts.csv']}))
    return ['run', '--config', str(config), '--input', str(manifest)]


def test_help_works_without_configuration_or_services(tmp_path):
    result = run_cli(tmp_path, '--help')
    assert result.returncode == 0, result.stderr
    assert 'run' in result.stdout


def test_dry_run_from_other_directory_reports_validation_only(tmp_path):
    args = setup_files(tmp_path)
    result = run_cli(tmp_path, *args, '--dry-run')
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report['status'] == 'validation_only'
    assert (report['rows_read'], report['accepted'], report['skipped'], report['duplicates']) == (2, 1, 1, 0)
    assert report['issues'][0]['reason'] == 'missing_doi'
    assert 'secret' not in result.stdout + result.stderr
    assert not (tmp_path / 'cache').exists()


def test_non_dry_run_cannot_claim_processing_success(tmp_path):
    result = run_cli(tmp_path, *setup_files(tmp_path))
    assert result.returncode != 0
    assert '--dry-run' in result.stderr
    assert not result.stdout


def test_unsupported_source_is_an_error_without_traceback(tmp_path):
    result = run_cli(tmp_path, *setup_files(tmp_path, source='pure'), '--dry-run')
    assert result.returncode != 0
    assert 'source' in result.stderr
    assert 'Traceback' not in result.stderr
    assert not result.stdout
