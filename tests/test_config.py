from pathlib import Path

import pytest


def test_paths_are_relative_to_config_not_working_directory(tmp_path, monkeypatch):
    from ricgraph_topics.config import load_settings
    path = tmp_path / 'settings.toml'
    path.write_text('[paths]\ncache_path="cache/results.sqlite3"\nricgraph_ini="../ricgraph.ini"\n')
    monkeypatch.chdir(tmp_path.parent)
    settings = load_settings(path)
    assert settings.cache_path == tmp_path / 'cache/results.sqlite3'
    assert settings.ricgraph_ini == tmp_path.parent / 'ricgraph.ini'
    assert not (tmp_path / 'cache').exists()


@pytest.mark.parametrize('content', [
    '', '[paths]\ncache_path="x"',
    '[paths]\ncache_path=42\nricgraph_ini="y"',
    '[paths]\ncache_path=""\nricgraph_ini="y"',
    '[paths]\ncache_path="x"\nricgraph_ini="y"\ncache_pth="z"',
    '[paths\n',
    '[paths]\ncache_path="bad\\u0000.db"\nricgraph_ini="x"',
])
def test_invalid_settings_give_actionable_validation_error(tmp_path, content):
    from ricgraph_topics.config import ConfigError, load_settings
    path = tmp_path / 'settings.toml'
    path.write_text(content)
    with pytest.raises(ConfigError):
        load_settings(path)
