"""Transactional add-on ownership on shared Ricgraph publication/topic nodes."""

import configparser
from dataclasses import dataclass
from datetime import datetime, timezone
import uuid
from .identity import ricgraph_key, topic_value

OWNER = "ricgraph-topics-addon/v1"


class GraphError(RuntimeError):
    pass


class MissingPublication(GraphError):
    pass


class StaleState(GraphError):
    pass


@dataclass(frozen=True)
class ProcessingState:
    fingerprint: str
    topic_ids: tuple[str, ...]
    revision: str
    materialized: bool = True
    source: str = ""


class GraphStore:
    owner = OWNER

    def __init__(self, driver, topics=(), database="neo4j"):
        self.driver = driver
        self.database = database
        self.topics = {t.id: t for t in topics}

    @classmethod
    def from_ini(cls, path, topics=()):
        from neo4j import GraphDatabase

        config = configparser.ConfigParser(interpolation=None)
        if not config.read(path):
            raise GraphError("Cannot read Ricgraph ini")
        try:
            graph = config["GraphDB"]
            if graph.get("graphdb", "neo4j").lower() != "neo4j":
                raise GraphError("Only Neo4j is supported")
            uri = f"{graph['graphdb_scheme']}://{graph['graphdb_hostname']}:{graph['graphdb_port']}"
            driver = GraphDatabase.driver(
                uri, auth=(graph["graphdb_user"], graph["graphdb_password"])
            )
            return cls(driver, topics, graph["graphdb_databasename"])
        except KeyError as exc:
            raise GraphError("Incomplete GraphDB configuration") from exc

    def close(self):
        self.driver.close()

    def query(self, query, **parameters):
        return [
            dict(r)
            for r in self.driver.execute_query(
                query, parameters_=parameters, database_=self.database
            )[0]
        ]

    def ensure_schema(self):
        self.query(
            "CREATE CONSTRAINT ricgraph_topics_control IF NOT EXISTS FOR (n:RicgraphTopicsControl) REQUIRE n.id IS UNIQUE"
        )
        self.query(
            "CREATE CONSTRAINT ricgraph_topics_topic IF NOT EXISTS FOR (n:RicgraphTopicsTopic) REQUIRE n._rt_topic_id IS UNIQUE"
        )

    def _publication(self, tx, doi):
        rows = list(
            tx.run(
                "MATCH(d:RicgraphNode {_key:$key,name:'DOI'}) RETURN d",
                key=ricgraph_key("DOI", doi),
            )
        )
        if not rows:
            raise MissingPublication("DOI is not present in Ricgraph")
        if len(rows) != 1:
            raise GraphError("Ambiguous DOI key")
        return dict(rows[0]["d"])

    def get_state(self, doi):
        def read(tx):
            props = self._publication(tx, doi)
            if not props.get("_rt_fingerprint"):
                return None
            ids = tuple(sorted(props.get("_rt_topic_ids", [])))
            sets = []
            for direction in ["forward", "reverse"]:
                pattern = (
                    "(d)-[r:LINKS_TO]->(t)"
                    if direction == "forward"
                    else "(d)<-[r:LINKS_TO]-(t)"
                )
                rows = list(
                    tx.run(
                        "MATCH(d:RicgraphNode {_key:$key}) MATCH "
                        + pattern
                        + " WHERE r._rt_owner=$owner RETURN t._rt_topic_id AS id",
                        key=ricgraph_key("DOI", doi),
                        owner=OWNER,
                    )
                )
                sets.append([r["id"] for r in rows])
            valid = all(len(s) == len(ids) and set(s) == set(ids) for s in sets)
            return ProcessingState(
                props["_rt_fingerprint"],
                ids,
                props.get("_rt_revision", ""),
                valid,
                props.get("_rt_abstract_source", ""),
            )

        with self.driver.session(database=self.database) as session:
            return session.execute_read(read)

    def replace_topics(self, record, result, expected_state):
        if record.source not in {"pure", "openalex"}:
            raise GraphError("Unknown abstract source")
        ids = tuple(sorted(result.topic_ids))
        if len(ids) != len(set(ids)) or any(t not in self.topics for t in ids):
            raise GraphError("Unknown or duplicate topic IDs")

        def write(tx):
            # All add-on writers share this short transaction lock; unrelated writers are unaffected.
            tx.run(
                "MERGE(c:RicgraphTopicsControl {id:'writer'}) SET c.revision=coalesce(c.revision,0)+1"
            ).consume()
            props = self._publication(tx, record.doi)
            actual = (props.get("_rt_fingerprint"), props.get("_rt_revision"))
            expected = (
                (None, None)
                if expected_state is None
                else (expected_state.fingerprint, expected_state.revision)
            )
            if actual != expected:
                raise StaleState("Publication was processed by a newer run")
            if (
                props.get("_rt_abstract_source") == "pure"
                and record.source == "openalex"
            ):
                raise GraphError("Cannot replace higher-priority abstract source")
            key = ricgraph_key("DOI", record.doi)
            tx.run(
                "MATCH(d:RicgraphNode {_key:$key})-[r:LINKS_TO]-() WHERE r._rt_owner=$owner DELETE r",
                key=key,
                owner=OWNER,
            ).consume()
            for ident in ids:
                topic = self.topics[ident]
                value = topic_value(ident)
                topic_key = ricgraph_key("OPENALEX_TOPIC", value)
                matches = list(
                    tx.run("MATCH(t:RicgraphNode {_key:$key}) RETURN t", key=topic_key)
                )
                if len(matches) > 1:
                    raise GraphError("Ambiguous topic key")
                if not matches:
                    tx.run(
                        "CREATE(t:RicgraphNode) SET t=$props",
                        props={
                            "_key": topic_key,
                            "name": "OPENALEX_TOPIC",
                            "value": value,
                            "category": "topic",
                            "comment": topic.name,
                            "year": "unknown",
                            "license": "unknown",
                            "access": "unknown",
                            "source_event": "unknown",
                            "history_event": "unknown",
                            "url_main": [ident],
                            "url_other": [],
                            "url_asset": [],
                            "_source": [OWNER],
                            "_history": [],
                        },
                    ).consume()
                tx.run(
                    "MATCH(t:RicgraphNode {_key:$key}) SET t:RicgraphTopicsTopic, t._rt_topic_id=$id,t._rt_name=$name,t._rt_name_lower=$lower",
                    key=topic_key,
                    id=ident,
                    name=topic.name,
                    lower=topic.name.lower(),
                ).consume()
                tx.run(
                    "MATCH(d:RicgraphNode {_key:$key}),(t:RicgraphTopicsTopic {_rt_topic_id:$id}) CREATE(d)-[:LINKS_TO {_rt_owner:$owner}]->(t), (t)-[:LINKS_TO {_rt_owner:$owner}]->(d)",
                    key=key,
                    id=ident,
                    owner=OWNER,
                ).consume()
            saved = tx.run(
                "MATCH(d:RicgraphNode {_key:$key}) SET d._rt_fingerprint=$fp,d._rt_topic_ids=$ids,d._rt_revision=$revision,d._rt_method=$method,d._rt_model_digest=$digest,d._rt_processed_at=$time,d._rt_abstract_source=$source RETURN count(d) AS saved",
                key=key,
                fp=result.fingerprint,
                source=record.source,
                ids=list(ids),
                revision=uuid.uuid4().hex,
                method=result.method,
                digest=result.model_digest,
                time=datetime.now(timezone.utc).isoformat(),
            ).single()["saved"]
            if saved == 0:
                raise MissingPublication("DOI disappeared during transaction")
            if saved != 1:
                raise GraphError("DOI became ambiguous during transaction")

        with self.driver.session(database=self.database) as session:
            session.execute_write(write)
