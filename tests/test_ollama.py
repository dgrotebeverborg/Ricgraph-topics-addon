import pytest


def test_chat_uses_schema_and_detects_model_replacement(server):
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    url, s = server
    m = OllamaModel("local:latest", base_url=url)
    assert (
        m.chat(
            [{"role": "user", "content": "test"}],
            {"type": "object"},
            {"temperature": 0},
        )
        == '{"topic_ids":[]}'
    )
    assert s["payload"]["stream"] is False and s["payload"]["format"] == {
        "type": "object"
    }
    s["digest"] = "b" * 64
    with pytest.raises(OllamaError, match="changed"):
        m.chat([], {}, {})
    assert s["calls"] == 1


@pytest.mark.parametrize("status,expected", [(500, 2), (429, 2), (400, 1)])
def test_http_errors_have_bounded_retries(server, status, expected):
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    url, s = server
    m = OllamaModel("local:latest", base_url=url, retries=1)
    s["status"] = status
    with pytest.raises(OllamaError):
        m.chat([], {}, {})
    assert s["calls"] == expected


def test_timeout_is_an_error_not_an_empty_selection(server):
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    url, s = server
    m = OllamaModel("local:latest", base_url=url, timeout=0.05, retries=0)
    s["delay"] = 0.2
    with pytest.raises(OllamaError):
        m.chat([], {}, {})


def test_cloud_backed_models_are_rejected(server):
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    url, s = server
    s["remote"] = True
    with pytest.raises(OllamaError):
        OllamaModel("local:latest", base_url=url)


@pytest.mark.parametrize(
    "response",
    [
        {"done": True, "message": None},
        {"done": True, "message": {}, "done_reason": []},
        {"done": False, "message": {"content": "{}"}},
        {"done": True, "done_reason": "length", "message": {"content": "{}"}},
    ],
)
def test_malformed_or_incomplete_chat_response_is_controlled_error(server, response):
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    url, state = server
    model = OllamaModel("local:latest", base_url=url)
    state["chat_response"] = response
    with pytest.raises(OllamaError):
        model.chat([], {}, {})


@pytest.mark.parametrize(
    "response", [{"models": None}, {"models": [None]}, {"models": {}}]
)
def test_malformed_model_listing_is_controlled_error(server, response):
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    url, state = server
    state["tags_response"] = response
    with pytest.raises(OllamaError):
        OllamaModel("local:latest", base_url=url)


def test_local_endpoint_does_not_use_environment_proxy(server, monkeypatch):
    import socket
    import urllib.request
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    proxy, state = server
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    monkeypatch.setenv("http_proxy", proxy)
    monkeypatch.setenv("HTTP_PROXY", proxy)
    monkeypatch.setenv("no_proxy", "")
    monkeypatch.setenv("NO_PROXY", "")
    urllib.request.install_opener(None)
    try:
        with pytest.raises(OllamaError):
            OllamaModel("local:latest", base_url=f"http://127.0.0.1:{port}", retries=0)
        assert state.get("get_calls", 0) == 0
    finally:
        urllib.request.install_opener(None)


def test_endpoint_redirect_is_rejected(server):
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    url, state = server
    state["redirect"] = True
    with pytest.raises(OllamaError):
        OllamaModel("local:latest", base_url=url)


def test_truncated_http_response_is_retried_then_reported(server):
    from ricgraph_topics.ollama import OllamaModel, OllamaError

    url, state = server
    model = OllamaModel("local:latest", base_url=url, retries=1)
    state["truncated"] = True
    with pytest.raises(OllamaError):
        model.chat([], {}, {})
    assert state["calls"] == 2
