"""Local, verified OpenAlex v2 inference; heavyweight dependencies load on demand.

Input formatting and last-token pooling adapted from OurResearch's
openalex-topic-classification v2/student/model.py (v2.0.0).

MIT License, Copyright (c) 2024 OurResearch
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

MODEL_ASSETS_SHA256 = '4863ed46b0352b7ab095a22743d69e86f00bedf61fab053d2a2e8bc464cc3068'
TAXONOMY_SHA256 = '9d98f950bb26b0b6c4ae3458b83536db049668ee32492bcb9c8dbed1a1972c3c'
MAX_TOKENS = 384


def _sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class OpenAlexClassifier:
    """Verify the pinned release before loading a local model, once per instance."""

    def __init__(self, model_dir, manifest_path, taxonomy_path, device='cuda'):
        self.model_dir = Path(model_dir).resolve()
        self.device = device
        self._backend = None
        manifest_bytes = Path(manifest_path).read_bytes()
        manifest = json.loads(manifest_bytes)
        assets = {k: v for k, v in manifest['assets'].items() if v['group'] == 'model'}
        assets_hash = hashlib.sha256(json.dumps(assets, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        if manifest.get('release') != 'v2.0.0' or assets_hash != MODEL_ASSETS_SHA256:
            raise ValueError('Unrecognized OpenAlex model manifest/release')
        taxonomy_bytes = Path(taxonomy_path).read_bytes()
        taxonomy_hash = hashlib.sha256(taxonomy_bytes).hexdigest()
        if taxonomy_hash != TAXONOMY_SHA256:
            raise ValueError('OpenAlex taxonomy checksum/order does not match v2.0.0')
        self._topics = json.loads(taxonomy_bytes)
        for asset, expected in assets.items():
            prefix = 'topic-classifier-v2__'
            filename = asset.removeprefix(prefix)
            if not asset.startswith(prefix) or '/' in filename or '\\' in filename or filename in {'', '.', '..'}:
                raise ValueError('Unsafe model manifest path')
            path = (self.model_dir / filename).resolve()
            if path.parent != self.model_dir:
                raise ValueError('Model asset escapes model directory')
            if not path.is_file() or path.stat().st_size != expected['bytes'] or _sha256(path) != expected['sha256']:
                raise ValueError(f'Model checksum mismatch: {filename}')
        self.metadata = {
            'method': 'openalex-v2', 'release': 'v2.0.0',
            'model_digest': assets_hash,
            'manifest_sha256': hashlib.sha256(manifest_bytes).hexdigest(),
            'taxonomy_sha256': taxonomy_hash,
            'preprocessing': {'version': 'openalex-v2-work-text-v1',
                              'abstract_max_characters': 4000, 'max_tokens': MAX_TOKENS,
                              'truncation_side': 'right', 'pooling': 'last-token',
                              'dtype': 'bfloat16', 'batch_size': 1},
        }

    def predict(self, title, abstract, venue=''):
        title, abstract, venue = title or '', abstract or '', venue or ''
        if not title.strip() and not abstract.strip():
            return {'status': 'not_classifiable', 'candidates': [], 'truncated': False}
        parts = [f"Title: {title or '(none)'}"]
        if abstract:
            parts.append(f'Abstract: {abstract[:4000]}')
        parts.append(f"Venue: {venue or '(unknown)'}")
        if self._backend is None:
            self._backend = _load_backend(self.model_dir, self.device)
        scores, token_truncated = self._backend.predict('\n'.join(parts))
        if (len(scores) != len(self._topics) + 1
                or any(not math.isfinite(score) or not 0 <= score <= 1 for score in scores)
                or not math.isclose(sum(scores), 1.0, abs_tol=1e-5)):
            raise ValueError('Invalid model probabilities')
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        truncated = len(abstract) > 4000 or bool(token_truncated)
        if order[0] == len(self._topics):
            return {'status': 'not_classifiable', 'candidates': [], 'truncated': truncated}
        candidates = []
        for index in order:
            if index == len(self._topics):
                continue
            topic = self._topics[index]
            candidates.append({'id': 'https://openalex.org/' + topic['id'],
                               'name': topic['display_name'], 'description': topic['description'],
                               'score': float(scores[index])})
            if len(candidates) == 4:
                break
        return {'status': 'classified', 'candidates': candidates, 'truncated': truncated}


def _load_backend(model_dir, device):
    return _TorchBackend(model_dir, device)


class _TorchBackend:
    def __init__(self, model_dir, device):
        import torch
        from safetensors.torch import load_file
        from transformers import AutoModel, AutoTokenizer

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False)
        self.tokenizer.padding_side = 'right'
        self.tokenizer.truncation_side = 'right'
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.encoder = AutoModel.from_pretrained(model_dir, torch_dtype=torch.bfloat16,
                                                local_files_only=True, trust_remote_code=False).to(device).eval()
        state = load_file(str(model_dir / 'head.safetensors'))
        self.head = torch.nn.Linear(state['weight'].shape[1], state['weight'].shape[0]).to(device)
        self.head.load_state_dict(state)
        self.head.eval()

    def predict(self, text):
        torch = self.torch
        truncated = len(self.tokenizer(text, truncation=False)['input_ids']) > MAX_TOKENS
        tokens = self.tokenizer([text], truncation=True, max_length=MAX_TOKENS,
                                padding='longest', return_tensors='pt')
        ids = tokens['input_ids'].to(self.encoder.device)
        mask = tokens['attention_mask'].to(self.encoder.device)
        with torch.no_grad():
            hidden = self.encoder(input_ids=ids, attention_mask=mask).last_hidden_state
            last = hidden[torch.arange(hidden.shape[0], device=hidden.device), mask.sum(1) - 1].float()
            scores = torch.softmax(self.head(last), 1)[0].tolist()
        return scores, truncated
