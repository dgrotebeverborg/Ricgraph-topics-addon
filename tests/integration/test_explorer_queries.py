def result(ids=("https://openalex.org/T999999991",), fp="first"):
    from ricgraph_topics.classifier import Classification

    return Classification(ids, "model", fp, "original-fusion-v1")


def record(doi):
    from ricgraph_topics.models import AbstractRecord

    return AbstractRecord(doi, "journal article", "private abstract")


def test_explorer_queries_and_intersection_pagination(store):
    from ricgraph_topics.explorer.queries import GraphQueries

    graph, doi = store
    other = doi + "-other"
    graph.driver.execute_query(
        "CREATE(:RicgraphNode {_key:$key,name:'DOI',value:$doi,comment:'Other'})",
        key=other + "|doi",
        doi=other,
        database_="neo4j",
    )
    try:
        graph.replace_topics(
            record(doi),
            result(
                ("https://openalex.org/T999999991", "https://openalex.org/T999999992")
            ),
            None,
        )
        graph.replace_topics(record(other), result(), None)
        queries = GraphQueries(graph)
        both, _ = queries.publications(
            ["https://openalex.org/T999999991", "https://openalex.org/T999999992"]
        )
        assert [r["doi"] for r in both] == [doi]
        page, cursor = queries.publications(
            ["https://openalex.org/T999999991"], limit=1
        )
        following, last = queries.publications(
            ["https://openalex.org/T999999991"], after=cursor, limit=1
        )
        assert {r["doi"] for r in page + following} == {doi, other} and last is None
        assert len(queries.publication(doi)["topics"]) == 2
        assert (
            queries.search_topics("first")[0]["id"] == "https://openalex.org/T999999991"
        )
    finally:
        graph.driver.execute_query(
            "MATCH(n:RicgraphNode {_key:$key}) DETACH DELETE n",
            key=other + "|doi",
            database_="neo4j",
        )
