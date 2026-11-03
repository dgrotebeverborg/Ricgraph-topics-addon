import pytest


def test_paths_are_relative_to_config_not_working_directory(tmp_path, monkeypatch):
    from ricgraph_topics.config import load_settings

    path = tmp_path / "settings.toml"
    path.write_text(
        '[paths]\ncache_path="cache/results.sqlite3"\nricgraph_ini="../ricgraph.ini"\n'
    )
    monkeypatch.chdir(tmp_path.parent)
    settings = load_settings(path)
    assert settings.cache_path == tmp_path / "cache/results.sqlite3"
    assert settings.ricgraph_ini == tmp_path.parent / "ricgraph.ini"
    assert not (tmp_path / "cache").exists()


@pytest.mark.parametrize(
    "content",
    [
        "",
        '[paths]\ncache_path="x"',
        '[paths]\ncache_path=42\nricgraph_ini="y"',
        '[paths]\ncache_path=""\nricgraph_ini="y"',
        '[paths]\ncache_path="x"\nricgraph_ini="y"\ncache_pth="z"',
        "[paths\n",
        '[paths]\ncache_path="bad\\u0000.db"\nricgraph_ini="x"',
    ],
)
def test_invalid_settings_give_actionable_validation_error(tmp_path, content):
    from ricgraph_topics.config import ConfigError, load_settings

    path = tmp_path / "settings.toml"
    path.write_text(content)
    with pytest.raises(ConfigError):
        load_settings(path)


def test_classification_config_resolves_catalog_and_keeps_old_dry_run_valid(tmp_path):
    from ricgraph_topics.config import load_settings

    path = tmp_path / "settings.toml"
    path.write_text(
        '[paths]\ncache_path="cache.db"\nricgraph_ini="graph.ini"\n[classification]\ncatalog_path="topics.jsonl"\nmodel="qwen3.8:latest"\n'
    )
    settings = load_settings(path)
    assert settings.catalog_path == tmp_path / "topics.jsonl"
    assert settings.model == "qwen3.8:latest" and settings.method == "original-fusion"


@pytest.mark.parametrize(
    "destination",
    ["settings.toml", "graph.ini", "topics.jsonl", "cache.db", "cache.db.lock"],
)
def test_output_paths_cannot_overwrite_inputs_or_other_outputs(tmp_path, destination):
    from ricgraph_topics.config import load_settings, ConfigError

    path = tmp_path / "settings.toml"
    path.write_text(
        '[paths]\ncache_path="cache.db"\nricgraph_ini="graph.ini"\n[classification]\ncatalog_path="topics.jsonl"\nembeddings_path="'
        + destination
        + '"\n'
    )
    with pytest.raises(ConfigError, match="overlap"):
        load_settings(path)


def test_direct_settings_and_hardlink_collision_are_rejected(tmp_path):
    import os
    from ricgraph_topics.config import Settings, validate_settings, ConfigError

    ini = tmp_path / "graph.ini"
    ini.write_text("private")
    alias = tmp_path / "alias.json"
    os.link(ini, alias)
    settings = Settings(tmp_path / "cache.db", ini, embeddings_path=alias)
    with pytest.raises(ConfigError, match="overlap"):
        validate_settings(settings)
    assert ini.read_text() == "private"
