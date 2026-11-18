import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


def digest(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def local_model(tmp_path, monkeypatch):
    module = importlib.import_module('ricgraph_topics.openalex_classifier')
    model = tmp_path / 'model'
    model.mkdir()
    (model / 'head.safetensors').write_bytes(b'weights')
    assets = {'topic-classifier-v2__head.safetensors': {
        'group': 'model', 'bytes': 7, 'sha256': digest(b'weights')}}
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({'release': 'v2.0.0', 'assets': assets}))
    taxonomy = tmp_path / 'topics.json'
    taxonomy.write_text(json.dumps([
        {'id': 'T1', 'display_name': 'First', 'description': 'One'},
        {'id': 'T2', 'display_name': 'Second', 'description': 'Two'},
        {'id': 'T3', 'display_name': 'Third', 'description': 'Three'},
        {'id': 'T4', 'display_name': 'Fourth', 'description': 'Four'},
    ]))
    monkeypatch.setattr(module, 'MODEL_ASSETS_SHA256', digest(json.dumps(assets, sort_keys=True, separators=(',', ':')).encode()))
    monkeypatch.setattr(module, 'TAXONOMY_SHA256', digest(taxonomy.read_bytes()))
    return module, model, manifest, taxonomy


def test_module_import_is_lightweight():
    result = subprocess.run([sys.executable, '-c',
        "import ricgraph_topics.openalex_classifier; import sys; assert not {'torch','transformers','safetensors'} & sys.modules.keys()"], capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[1] / 'src')})
    assert result.returncode == 0, result.stderr


def test_provenance_and_weight_verification(local_model):
    module, model, manifest, taxonomy = local_model
    classifier = module.OpenAlexClassifier(model, manifest, taxonomy)
    assert classifier.metadata['taxonomy_sha256'] == digest(taxonomy.read_bytes())
    assert classifier.metadata['manifest_sha256'] == digest(manifest.read_bytes())
    assert classifier.metadata['method'] == 'openalex-v2'
    assert classifier.metadata['model_digest']
    (model / 'head.safetensors').write_bytes(b'changed')
    with pytest.raises(ValueError, match='checksum'):
        module.OpenAlexClassifier(model, manifest, taxonomy)


def test_taxonomy_reordering_rejected(local_model):
    module, model, manifest, taxonomy = local_model
    taxonomy.write_text(json.dumps(list(reversed(json.loads(taxonomy.read_text())))))
    with pytest.raises(ValueError, match='taxonomy'):
        module.OpenAlexClassifier(model, manifest, taxonomy)


@pytest.mark.parametrize('change', ['empty', 'traversal', 'release'])
def test_unrecognized_manifest_rejected(local_model, change):
    module, model, manifest, taxonomy = local_model
    data = json.loads(manifest.read_text())
    if change == 'empty':
        data['assets'] = {}
    elif change == 'traversal':
        data['assets']['topic-classifier-v2__../secret'] = next(iter(data['assets'].values()))
    else:
        data['release'] = 'future'
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        module.OpenAlexClassifier(model, manifest, taxonomy)


def test_prediction_ranking_format_and_single_load(local_model, monkeypatch):
    module, model, manifest, taxonomy = local_model
    seen, loads = [], []
    class Backend:
        def predict(self, text):
            seen.append(text)
            return [0.05, 0.6, 0.1, 0.2, 0.05], False
    def load(*args):
        loads.append(args)
        return Backend()
    monkeypatch.setattr(module, '_load_backend', load)
    classifier = module.OpenAlexClassifier(model, manifest, taxonomy)
    result = classifier.predict('Title', 'x' * 4001, 'Venue')
    assert result['truncated'] is True
    assert result['status'] == 'classified'
    assert result['candidates'] == [
        {'id': 'https://openalex.org/T2', 'name': 'Second', 'description': 'Two', 'score': 0.6},
        {'id': 'https://openalex.org/T4', 'name': 'Fourth', 'description': 'Four', 'score': 0.2},
        {'id': 'https://openalex.org/T3', 'name': 'Third', 'description': 'Three', 'score': 0.1},
        {'id': 'https://openalex.org/T1', 'name': 'First', 'description': 'One', 'score': 0.05}]
    assert seen == ['Title: Title\nAbstract: ' + 'x' * 4000 + '\nVenue: Venue']
    classifier.predict('Only title', '')
    assert seen[1] == 'Title: Only title\nVenue: (unknown)'
    assert len(loads) == 1


@pytest.mark.parametrize('scores', [[0.1,0.1,0.1,0.1,0.6], [0.1,0.1,0.1,0.1,float('nan')], [0.1,0.1,0.1,0.1,float('inf')], [-0.1,0.3,0.3,0.3,0.2], [0.1]])
def test_sentinel_and_invalid_scores(local_model, monkeypatch, scores):
    module, model, manifest, taxonomy = local_model
    class Backend:
        def predict(self, text):
            return scores, True
    monkeypatch.setattr(module, '_load_backend', lambda *args: Backend())
    classifier = module.OpenAlexClassifier(model, manifest, taxonomy)
    if scores[-1] == 0.6:
        assert classifier.predict('Title', '') == {'status': 'not_classifiable', 'candidates': [], 'truncated': True}
    else:
        with pytest.raises(ValueError, match='probabilit'):
            classifier.predict('Title', '')


def test_empty_text_does_not_load_model(local_model, monkeypatch):
    module, model, manifest, taxonomy = local_model
    monkeypatch.setattr(module, '_load_backend', lambda *args: pytest.fail('empty input loaded model'))
    assert module.OpenAlexClassifier(model, manifest, taxonomy).predict(' ', '') == {
        'status': 'not_classifiable', 'candidates': [], 'truncated': False}


def test_sentinel_does_not_consume_topic_slot(local_model, monkeypatch):
    module, model, manifest, taxonomy = local_model

    class Backend:
        def predict(self, text):
            return [0.4, 0.25, 0.1, 0.05, 0.2], False

    monkeypatch.setattr(module, '_load_backend', lambda *args: Backend())
    result = module.OpenAlexClassifier(model, manifest, taxonomy).predict('Title', '')
    assert [c['id'] for c in result['candidates']] == [
        'https://openalex.org/T1', 'https://openalex.org/T2',
        'https://openalex.org/T3', 'https://openalex.org/T4']
