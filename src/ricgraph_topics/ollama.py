"""Bounded local Ollama requests with model identity checks around inference."""

from http.client import HTTPException
import json
import re
import math
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler


class OllamaError(RuntimeError):
    pass


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise OllamaError("Ollama redirects are not permitted")


class OllamaModel:
    def __init__(self, name, base_url="http://127.0.0.1:11434", timeout=120, retries=1):
        url = urlsplit(base_url)
        if (
            url.scheme != "http"
            or url.hostname not in {"localhost", "127.0.0.1", "::1"}
            or url.username
            or url.password
            or url.query
            or url.fragment
            or url.path not in {"", "/"}
        ):
            raise OllamaError("Ollama must use a local loopback HTTP endpoint")
        if (
            not math.isfinite(timeout)
            or timeout <= 0
            or type(retries) is not int
            or not 0 <= retries <= 3
        ):
            raise OllamaError("Invalid timeout or retry limit")
        if not isinstance(name, str) or not name.strip() or name.endswith(":cloud"):
            raise OllamaError("A local model name is required")
        self.chat_calls = 0
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self._opener = build_opener(ProxyHandler({}), NoRedirects())
        self.digest = self._digest()
        detail = self._request("/api/show", {"model": self.name})
        if detail.get("remote_host") or detail.get("remote_model"):
            raise OllamaError("Cloud-backed models are not permitted")
        self.capabilities = detail.get("capabilities", [])

    def _request(self, path, payload=None):
        data = (
            None if payload is None else json.dumps(payload, allow_nan=False).encode()
        )
        request = Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"},
        )
        for attempt in range(self.retries + 1):
            try:
                with self._opener.open(request, timeout=self.timeout) as response:
                    result = json.loads(response.read())
                if not isinstance(result, dict) or "error" in result:
                    raise OllamaError("Ollama returned an invalid response")
                return result
            except HTTPError as exc:
                exc.close()
                transient = exc.code == 429 or 500 <= exc.code < 600
                if not transient or attempt == self.retries:
                    raise OllamaError(f"Ollama HTTP {exc.code}") from exc
            except (TimeoutError, URLError, OSError, HTTPException) as exc:
                if attempt == self.retries:
                    raise OllamaError("Ollama unavailable or timed out") from exc
            except (ValueError, UnicodeError) as exc:
                raise OllamaError("Ollama response is not valid JSON") from exc
            time.sleep(0.2 * (attempt + 1))
        raise OllamaError("Ollama retry limit exceeded")

    def _digest(self):
        models = self._request("/api/tags").get("models", [])
        if not isinstance(models, list) or any(not isinstance(m, dict) for m in models):
            raise OllamaError("Malformed model listing")
        for model in models:
            if model.get("name") == self.name:
                digest = model.get("digest")
                if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest):
                    return digest
        raise OllamaError("Requested model is not installed with a usable digest")

    def verify(self):
        if self._digest() != self.digest:
            raise OllamaError("Model digest changed during this run")

    def chat(self, messages, schema, options):
        self.verify()
        self.chat_calls += 1
        response = self._request(
            "/api/chat",
            {
                "model": self.name,
                "messages": messages,
                "format": schema,
                "stream": False,
                "think": False,
                "options": options,
                "keep_alive": "5m",
            },
        )
        self.verify()
        message = response.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if (
            response.get("done") is not True
            or response.get("done_reason") not in (None, "stop")
            or not isinstance(content, str)
        ):
            raise OllamaError("Incomplete or malformed chat response")
        return content

    def embed(self, texts):
        self.verify()
        response = self._request(
            "/api/embed",
            {"model": self.name, "input": texts, "truncate": False, "keep_alive": "5m"},
        )
        self.verify()
        vectors = response.get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise OllamaError("Invalid embedding response")
        return vectors


class OllamaEmbedder:
    """Nomic retrieval prefixes are part of the cache/pipeline identity."""

    def __init__(
        self, model, document_prefix="search_document: ", query_prefix="search_query: "
    ):
        self.model = model
        self.document_prefix = document_prefix
        self.query_prefix = query_prefix
        self.identity = {
            "model": model.name,
            "digest": model.digest,
            "document_prefix": document_prefix,
            "query_prefix": query_prefix,
        }

    def verify(self):
        self.model.verify()

    def embed(self, texts):
        return self.model.embed(texts)
