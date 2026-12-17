"""Opt-in real model and isolated Neo4j test; see docs/development.md."""

import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

from flask import Flask
import pytest

from ricgraph_topics.explorer.queries import GraphQueries
from ricgraph_topics.explorer.views import create_topics_blueprint
from ricgraph_topics.graph import GraphStore


@pytest.fixture
def isolated_neo4j(tmp_path):
    installation = os.environ.get("RICGRAPH_TEST_NEO4J_HOME")
    if not installation:
        pytest.skip("Set RICGRAPH_TEST_NEO4J_HOME to run the real MiniLM chain")
    home = Path(installation).resolve()
    conf = tmp_path / "conf"
    conf.mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    settings = [
        f"server.directories.{key}={tmp_path / key}"
        for key in ("data", "logs", "run", "plugins", "import")
    ]
    settings.extend(
        [
            f"server.directories.lib={home / 'lib'}",
            "server.default_listen_address=127.0.0.1",
            f"server.bolt.listen_address=127.0.0.1:{port}",
            f"server.bolt.advertised_address=127.0.0.1:{port}",
            "server.http.enabled=false",
            "server.https.enabled=false",
            "server.memory.heap.initial_size=256m",
            "server.memory.heap.max_size=512m",
            "server.memory.pagecache.size=128m",
            "dbms.security.auth_enabled=true",
        ]
    )
    (conf / "neo4j.conf").write_text("\n".join(settings) + "\n")
    env = {**os.environ, "NEO4J_CONF": str(conf)}
    password = secrets.token_urlsafe(24)
    subprocess.run(
        [home / "bin/neo4j-admin", "dbms", "set-initial-password", password],
        env=env,
        check=True,
    )
    ini = tmp_path / "ricgraph.ini"
    ini.write_text(
        f"[GraphDB]\ngraphdb_scheme=bolt\ngraphdb_hostname=127.0.0.1\ngraphdb_port={port}\ngraphdb_user=neo4j\ngraphdb_password={password}\ngraphdb_databasename=neo4j\n"
    )
    with (tmp_path / "neo4j-console.log").open("w") as log:
        proc = subprocess.Popen(
            [home / "bin/neo4j", "console"], env=env, stdout=log, stderr=log
        )
        graph = GraphStore.from_ini(ini)
        try:
            from neo4j.exceptions import ServiceUnavailable

            for _ in range(120):
                if proc.poll() is not None:
                    pytest.fail("Disposable Neo4j exited during startup")
                try:
                    graph.driver.verify_connectivity()
                    break
                except ServiceUnavailable:
                    time.sleep(0.5)
            else:
                pytest.fail("Disposable Neo4j failed to start")
            yield ini, graph
        finally:
            graph.close()
            proc.terminate()
            proc.wait(timeout=60)


def test_real_csv_to_explorer(isolated_neo4j, tmp_path):
    ini, graph = isolated_neo4j
    title = "Synthetic groundwater publication"
    doi = "10.1234/river-flow"
    graph.query(
        "CREATE (:RicgraphNode {_key:$key,name:'DOI',value:$doi,category:'journal article',comment:$title})",
        key=doi + "|doi",
        doi=doi,
        title=title,
    )
    csv_path = Path(__file__).resolve().parents[2] / "examples/minilm-abstracts.csv"
    harvest = tmp_path / "harvest.csv"
    example = csv_path.read_text()
    stable = example.splitlines()[1].replace(doi, "10.1234/unchanged")
    harvest.write_text(example.rstrip() + "\n" + stable + "\n")
    output = tmp_path / "output"
    classify = [
        sys.executable,
        "-m",
        "ricgraph_topics.minilm_file_run",
        "--offline",
        "--pure",
        harvest,
        "--output",
        output,
    ]
    subprocess.run(classify, check=True)
    result = output / "results.jsonl"
    row = json.loads(result.read_text().splitlines()[0])
    topics = row["topics"]
    assert row["record"]["value"] == doi and len(topics) == 4

    def execute(*extra):
        command = [
            sys.executable,
            "-m",
            "ricgraph_topics.cli",
            "import",
            "--input",
            result,
            "--ricgraph-ini",
            ini,
            *extra,
        ]
        return json.loads(subprocess.check_output(command, text=True))

    assert execute("--dry-run")["would_write"] == 1
    assert graph.get_state(doi) is None
    assert execute()["written"] == 1
    assert execute()["unchanged"] == 1
    links = graph.query(
        "MATCH (d:RicgraphNode {_key:$key})-[r:LINKS_TO]-(:RicgraphTopicsTopic) RETURN count(r) AS n",
        key=doi + "|doi",
    )
    assert links == [{"n": 8}]
    app = Flask(__name__)
    app.register_blueprint(
        create_topics_blueprint(lambda: GraphQueries(graph), hide_when_empty=True)
    )
    client = app.test_client()
    for params, expected in [
        ({"q": topics[0]["name"]}, topics[0]["name"]),
        ({"topic": topics[0]["id"]}, title),
        ({"doi": doi}, topics[0]["name"]),
    ]:
        response = client.get("/topicspage/", query_string=params)
        assert response.status_code == 200 and expected in response.get_data(
            as_text=True
        )

    # Keep an independently assigned link to an old topic while its model links change.
    graph.query(
        "MATCH (d:RicgraphNode {_key:$key}), (t:RicgraphTopicsTopic {_rt_topic_id:$id}) "
        "CREATE (d)-[:LINKS_TO {manual:true}]->(t)",
        key=doi + "|doi",
        id=topics[0]["id"],
    )
    header = example.splitlines()[0]
    changed = f"DOI,{doi},journal article,Quantum entanglement and Bell inequalities in photonic quantum computing."
    added = stable.replace("10.1234/unchanged", "10.1234/new")
    harvest.write_text("\n".join([header, stable, changed, added]) + "\n")
    subprocess.run(classify, check=True)
    progress = json.loads((output / "progress.json").read_text())
    assert progress["completed"] == 3 and progress["this_process_records"] == 2
    rows = {
        r["record"]["value"]: r
        for r in map(json.loads, result.read_text().splitlines())
    }
    assert rows["10.1234/unchanged"]["origin"]["row"] == 2
    new_ids = {t["id"] for t in rows[doi]["topics"]}
    assert new_ids != {t["id"] for t in topics}
    assert execute("--dry-run")["would_write"] == 1
    assert execute()["written"] == 1
    state = graph.get_state(doi)
    assert state.materialized and set(state.topic_ids) == new_ids
    assert execute()["unchanged"] == 1
    assert graph.query(
        "MATCH (:RicgraphNode {_key:$key})-[r:LINKS_TO {manual:true}]->() RETURN count(r) AS n",
        key=doi + "|doi",
    ) == [{"n": 1}]
