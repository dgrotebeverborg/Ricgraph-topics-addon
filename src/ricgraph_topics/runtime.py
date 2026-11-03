"""Assemble the standalone batch runner only when explicitly invoked."""

from .cache import ClassificationCache
from .catalog import load_catalog
from .classifier import Classifier
from .candidate_classifier import CandidateClassifier
from .embeddings import CandidateIndex
from .graph import GraphStore
from .locking import WriterLock
from .ollama import OllamaModel, OllamaEmbedder
from .pipeline import run_pipeline
from .config import validate_settings


def execute(records, settings, reprocess=False, protected_paths=()):
    validate_settings(settings, protected_paths)
    with WriterLock(str(settings.cache_path) + ".lock"):
        topics = load_catalog(settings.catalog_path)
        embedder = OllamaEmbedder(
            OllamaModel(settings.embedding_model, base_url=settings.base_url)
        )
        index = CandidateIndex(topics, embedder, settings.embeddings_path, lazy=True)
        model = OllamaModel(settings.model, base_url=settings.base_url)
        classifier = (
            Classifier if settings.method == "original-fusion" else CandidateClassifier
        )(index, model)
        store = GraphStore.from_ini(settings.ricgraph_ini, topics)
        try:
            store.ensure_schema()
            with ClassificationCache(settings.cache_path) as cache:
                return run_pipeline(records, classifier, store, cache, reprocess)
        finally:
            store.close()
