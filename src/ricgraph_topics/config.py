"""Local settings; reading settings does not create files or open Ricgraph."""

from dataclasses import dataclass
from pathlib import Path
import tomllib


class ConfigError(ValueError):
    """Settings are missing, malformed or unsupported."""


@dataclass(frozen=True)
class Settings:
    cache_path: Path
    ricgraph_ini: Path
    catalog_path: Path | None = None
    embeddings_path: Path | None = None
    model: str = "qwen3.8:latest"
    embedding_model: str = "nomic-embed-text:latest"
    base_url: str = "http://127.0.0.1:11434"
    source_path: Path | None = None
    method: str = "original-fusion"


def load_settings(path: Path) -> Settings:
    path = Path(path).resolve()
    try:
        with path.open("rb") as stream:
            config = tomllib.load(stream)
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(
            f"{path}: cannot read TOML configuration ({type(exc).__name__})"
        ) from exc
    if (
        "paths" not in config
        or set(config) - {"paths", "classification"}
        or not isinstance(config["paths"], dict)
    ):
        raise ConfigError("configuration must contain a [paths] table")
    paths = config["paths"]
    if set(paths) != {"cache_path", "ricgraph_ini"}:
        raise ConfigError("[paths] requires exactly cache_path and ricgraph_ini")
    for key, value in paths.items():
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ConfigError(
                f"[paths].{key} must be a nonempty path string without NUL characters"
            )
    resolved = {key: (path.parent / value).resolve() for key, value in paths.items()}
    extra = config.get("classification", {})
    allowed = {
        "catalog_path",
        "embeddings_path",
        "model",
        "embedding_model",
        "base_url",
        "method",
    }
    if not isinstance(extra, dict) or set(extra) - allowed:
        raise ConfigError("Unknown classification settings")
    for key, value in extra.items():
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ConfigError(f"Invalid classification setting: {key}")
        resolved[key] = (
            (path.parent / value).resolve() if key.endswith("_path") else value
        )
    if resolved.get("method", "original-fusion") not in {
        "original-fusion",
        "candidate-llm",
    }:
        raise ConfigError("Unknown classification method")
    resolved.setdefault(
        "embeddings_path", resolved["cache_path"].parent / "topic-embeddings.json"
    )
    settings = Settings(**resolved, source_path=path)
    validate_settings(settings)
    return settings


def validate_settings(settings, additional_inputs=()):
    """Reject aliases before opening locks, caches, models or the graph."""
    inputs = [
        p
        for p in [
            settings.source_path,
            settings.ricgraph_ini,
            settings.catalog_path,
            *additional_inputs,
        ]
        if p is not None
    ]
    outputs = [settings.cache_path, Path(str(settings.cache_path) + ".lock")]
    if settings.embeddings_path is not None:
        outputs.append(settings.embeddings_path)
    inputs = [Path(p).resolve() for p in inputs]
    outputs = [Path(p).resolve() for p in outputs]

    def same(a, b):
        return a == b or (a.exists() and b.exists() and a.samefile(b))

    for i, path in enumerate(outputs):
        if any(same(path, other) for other in inputs + outputs[:i]):
            raise ConfigError("Input, output or lock paths overlap")
