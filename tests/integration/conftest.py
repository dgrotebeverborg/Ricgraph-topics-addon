import json
from pathlib import Path
import uuid
import pytest


@pytest.fixture
def store():
    import os

    if os.environ.get("RICGRAPH_TEST_MIGRATION_DB") != "1":
        pytest.skip("Disposable database opt-in required")
    from neo4j import GraphDatabase
    from ricgraph_topics.graph import GraphStore
    from ricgraph_topics.catalog import Topic

    root = Path(__file__).resolve().parents[2]
    conf = json.loads((root / ".runtime/test-db.json").read_text())
    assert conf["uri"] == "bolt://127.0.0.1:7695"
    with GraphDatabase.driver(
        conf["uri"], auth=(conf["user"], conf["password"])
    ) as driver:
        actual = driver.execute_query("CALL db.info()", database_="neo4j")[0][0]["id"]
        source = json.loads((root / ".runtime/backup-31/manifest.json").read_text())[
            "database"
        ][0]["id"]
        assert actual != source
        token = uuid.uuid4().hex
        topics = [
            Topic("https://openalex.org/T999999991", "First <topic>", "test"),
            Topic("https://openalex.org/T999999992", "Second", "test"),
        ]
        graph = GraphStore(driver, topics)
        graph.ensure_schema()
        doi = "10.9999/test-" + token
        driver.execute_query(
            "CREATE(n:RicgraphNode {_key:$key,name:'DOI',value:$doi,category:'journal article',comment:'Test publication'})",
            key=doi + "|doi",
            doi=doi,
            database_="neo4j",
        )
        yield graph, doi
        driver.execute_query(
            "MATCH(n:RicgraphNode) WHERE n._key IN $keys DETACH DELETE n",
            keys=[
                doi + "|doi",
                "t999999991|openalex_topic",
                "t999999992|openalex_topic",
            ],
            database_="neo4j",
        )
