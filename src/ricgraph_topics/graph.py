"""Transactional add-on ownership on shared Ricgraph publication/topic nodes."""

import configparser
from dataclasses import dataclass
from datetime import datetime, timezone
import uuid
from .identity import ricgraph_key, topic_value, normalize_target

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
    artifact_created_at: str = ""
    artifact_digest: str = ""
    method: str = ""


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

    def _target(self, tx, name, value, category=None):
        value = normalize_target(name, value)
        rows = list(
            tx.run(
                "MATCH(d:RicgraphNode {_key:$key,name:$name}) RETURN d",
                key=ricgraph_key(name, value),
                name=name,
            )
        )
        if not rows:
            raise MissingPublication("Target is not present in Ricgraph")
        if len(rows) != 1:
            raise GraphError("Ambiguous target key")
        props = dict(rows[0]["d"])
        # Ricgraph keys are lossy (e.g. | becomes _); a matching key alone is
        # insufficient proof that this is the item requested by the artifact.
        try:
            same_value = normalize_target(name, props.get("value")) == value
        except ValueError:
            same_value = False
        if not same_value:
            raise GraphError("Target value does not match the requested identity")
        if category is not None and props.get("category") != category:
            raise GraphError("Target category does not match")
        return props

    def _publication(self, tx, doi):
        return self._target(tx, "DOI", doi)

    def validate_target(self, value, name="DOI", category=None):
        with self.driver.session(database=self.database) as session:
            return session.execute_read(lambda tx: self._target(tx, name, value, category))

    def get_state(self, value, name="DOI"):
        value = normalize_target(name, value)

        def read(tx):
            props = self._target(tx, name, value)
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
                        key=ricgraph_key(name, value),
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
                props.get("_rt_artifact_created_at", ""),
                props.get("_rt_artifact_digest", ""),
                props.get("_rt_method", ""),
            )

        with self.driver.session(database=self.database) as session:
            return session.execute_read(read)

    def replace_topics(self, record, result, expected_state):
        if record.source not in {"pure", "openalex"}:
            raise GraphError("Unknown abstract source")
        generic = hasattr(record, "name")
        name = record.name if generic else "DOI"
        value = normalize_target(name, record.value if generic else record.doi)
        artifact_date = getattr(result, "artifact_created_at", "")
        artifact_digest = getattr(result, "artifact_digest", "")
        ids = tuple(sorted(result.topic_ids))
        if len(ids) != len(set(ids)) or any(t not in self.topics for t in ids):
            raise GraphError("Unknown or duplicate topic IDs")

        def write(tx):
            # All add-on writers share this short transaction lock; unrelated writers are unaffected.
            tx.run(
                "MERGE(c:RicgraphTopicsControl {id:'writer'}) SET c.revision=coalesce(c.revision,0)+1"
            ).consume()
            props = (
                self._target(tx, name, value, record.category)
                if generic
                else self._publication(tx, value)
            )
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
            prior_date = props.get("_rt_artifact_created_at", "")
            if artifact_date and prior_date:
                incoming = datetime.fromisoformat(artifact_date.replace("Z", "+00:00"))
                previous = datetime.fromisoformat(prior_date.replace("Z", "+00:00"))
                if incoming < previous:
                    raise StaleState("Older artifact cannot replace a newer artifact")
            key = ricgraph_key(name, value)
            tx.run(
                "MATCH(d:RicgraphNode {_key:$key})-[r:LINKS_TO]-(t) WHERE r._rt_owner=$owner "
                "AND ($rebuild OR NOT coalesce(t._rt_topic_id IN $ids,false)) DELETE r",
                rebuild=expected_state is None or not expected_state.materialized,
                ids=list(ids),
                key=key,
                owner=OWNER,
            ).consume()
            for ident in ids:
                topic = self.topics[ident]
                topic_node_value = topic_value(ident)
                topic_key = ricgraph_key("OPENALEX_TOPIC", topic_node_value)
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
                            "value": topic_node_value,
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
                    "MATCH(d:RicgraphNode {_key:$key}),(t:RicgraphTopicsTopic {_rt_topic_id:$id}) MERGE(d)-[:LINKS_TO {_rt_owner:$owner}]->(t) MERGE(t)-[:LINKS_TO {_rt_owner:$owner}]->(d)",
                    key=key,
                    id=ident,
                    owner=OWNER,
                ).consume()
            saved = tx.run(
                "MATCH(d:RicgraphNode {_key:$key}) SET d._rt_fingerprint=$fp,d._rt_topic_ids=$ids,d._rt_revision=$revision,d._rt_method=$method,d._rt_model_digest=$digest,d._rt_processed_at=$time,d._rt_abstract_source=$source,d._rt_artifact_created_at=$artifact_date,d._rt_artifact_digest=$artifact_digest RETURN count(d) AS saved",
                key=key,
                fp=result.fingerprint,
                source=record.source,
                artifact_date=artifact_date or prior_date,
                artifact_digest=artifact_digest if artifact_date else props.get("_rt_artifact_digest", ""),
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
