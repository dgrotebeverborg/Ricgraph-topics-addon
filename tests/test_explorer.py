from flask import Flask
import pytest


class Queries:
    def search_topics(self, q, limit=50):
        return [{"id": "https://openalex.org/T1", "name": "<script>alert(1)</script>"}]

    def topic_names(self, ids):
        return [{"id": i, "name": "Chosen"} for i in ids]

    def publications(self, ids, after="", limit=20):
        return (
            [
                {
                    "doi": "10.1234/a",
                    "key": "10.1234/a|doi",
                    "title": "<img src=x onerror=alert(1)>",
                    "topics": [{"id": "https://openalex.org/T1", "name": "Water"}],
                }
            ],
            "10.1234/a|doi",
        )

    def publication(self, doi):
        return {
            "doi": doi,
            "key": doi + "|doi",
            "title": "Example",
            "topics": [{"id": "https://openalex.org/T1", "name": "Water"}],
        }


@pytest.fixture
def client():
    from ricgraph_topics.explorer import create_topics_blueprint

    app = Flask(__name__)
    app.register_blueprint(create_topics_blueprint(lambda: Queries()))
    return app.test_client()


def test_empty_selection_search_and_html_escaping(client):
    response = client.get("/topicspage/?q=water")
    assert response.status_code == 200
    assert b"&lt;script&gt;" in response.data and b"<script>alert" not in response.data
    assert b"10.1234/a" not in response.data


def test_selected_topics_show_results_details_and_next_page(client):
    response = client.get(
        "/topicspage/", query_string={"topic": "https://openalex.org/T1"}
    )
    assert response.status_code == 200 and b"10.1234/a" in response.data
    assert b"&lt;img" in response.data and b"<img src=x" not in response.data
    assert b"cursor=" in response.data and b"/optionspage/" in response.data
    detail = client.get("/topicspage/", query_string={"doi": "10.1234/a"})
    assert detail.status_code == 200 and b"Water" in detail.data


@pytest.mark.parametrize(
    "query",
    [
        {"topic": "invalid"},
        {"cursor": "bad"},
        {"q": "a" * 201},
        [("topic", f"https://openalex.org/T{i}") for i in range(11)],
    ],
)
def test_invalid_filters_rejected(client, query):
    assert client.get("/topicspage/", query_string=query).status_code == 400


def test_cursor_bound_to_selection(client):
    from ricgraph_topics.explorer.views import encode_cursor

    cursor = encode_cursor("10.1234/a|doi", ["https://openalex.org/T1"])
    assert (
        client.get(
            "/topicspage/",
            query_string={"topic": "https://openalex.org/T2", "cursor": cursor},
        ).status_code
        == 400
    )
