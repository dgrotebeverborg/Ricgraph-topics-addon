"""Bounded read-only queries for add-on-owned topic assignments."""

from ..identity import ricgraph_key, normalize_target, SUPPORTED_TARGET_NAMES


class GraphQueries:
    def __init__(self, store):
        self.store = store

    def has_topics(self):
        return bool(self.store.query(
            'MATCH(t:RicgraphTopicsTopic) WHERE EXISTS { MATCH(d:RicgraphNode)-[:LINKS_TO {_rt_owner:$owner}]->(t) WHERE d.name IN $names } RETURN t._rt_topic_id AS id LIMIT 1',
            owner=self.store.owner,
            names=list(SUPPORTED_TARGET_NAMES),
        ))

    def search_topics(self, q, limit=50):
        return self.store.query(
            'MATCH(t:RicgraphTopicsTopic) WHERE t._rt_name_lower CONTAINS $q AND EXISTS { MATCH(d:RicgraphNode)-[:LINKS_TO {_rt_owner:$owner}]->(t) WHERE d.name IN $names } RETURN t._rt_topic_id AS id,t._rt_name AS name ORDER BY name,id LIMIT $limit',
            q=q.lower(),
            owner=self.store.owner,
            names=list(SUPPORTED_TARGET_NAMES),
            limit=limit,
        )

    def topic_names(self, ids):
        rows = self.store.query(
            "MATCH(t:RicgraphTopicsTopic) WHERE t._rt_topic_id IN $ids RETURN t._rt_topic_id AS id,t._rt_name AS name ORDER BY name",
            ids=ids,
        )
        known = {r["id"] for r in rows}
        return rows + [{"id": i, "name": i} for i in ids if i not in known]

    def _with_topics(self, rows):
        if not rows:
            return rows
        topics = self.store.query(
            "MATCH(d:RicgraphNode)-[:LINKS_TO {_rt_owner:$owner}]->(t:RicgraphTopicsTopic) WHERE d._key IN $keys RETURN DISTINCT d._key AS key,t._rt_topic_id AS id,t._rt_name AS name ORDER BY name,id",
            owner=self.store.owner,
            keys=[r["key"] for r in rows],
        )
        for row in rows:
            row["topics"] = [
                {"id": t["id"], "name": t["name"]}
                for t in topics
                if t["key"] == row["key"]
            ]
        return rows

    def publications(self, ids, after="", limit=20):
        if not ids:
            return [], None
        rows = self.store.query(
            'MATCH(d:RicgraphNode)-[:LINKS_TO {_rt_owner:$owner}]->(t:RicgraphTopicsTopic) WHERE d.name IN $names AND t._rt_topic_id IN $ids AND d._key > $after WITH d,count(DISTINCT t._rt_topic_id) AS matched WHERE matched=size($ids) RETURN d._key AS key,d.value AS doi,d.name AS name,d.value AS value,d.category AS category,d.comment AS title ORDER BY key LIMIT $limit',
            ids=list(ids),
            names=list(SUPPORTED_TARGET_NAMES),
            owner=self.store.owner,
            after=after,
            limit=limit + 1,
        )
        next_key = rows[limit - 1]["key"] if len(rows) > limit else None
        return self._with_topics(rows[:limit]), next_key

    def publication(self, doi):
        row = self.item("DOI", doi)
        if row is not None:
            row["doi"] = row["value"]
        return row

    def item(self, name, value):
        value = normalize_target(name, value)
        rows = self.store.query(
            "MATCH(d:RicgraphNode {_key:$key,name:$name}) RETURN d._key AS key,d.name AS name,d.value AS value,d.category AS category,d.comment AS title LIMIT 2",
            key=ricgraph_key(name, value), name=name,
        )
        if len(rows) != 1:
            return None
        try:
            if normalize_target(name, rows[0]["value"]) != value:
                return None
        except ValueError:
            return None
        return self._with_topics(rows)[0]
