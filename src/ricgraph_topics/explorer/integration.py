"""Lazy connection to the running upstream Explorer's Ricgraph driver."""

from .views import create_topics_blueprint
from .queries import GraphQueries
from ..graph import GraphStore


def build_explorer_blueprint():
    def provider():
        import ricgraph as rcg

        driver = rcg.open_ricgraph()
        return GraphQueries(GraphStore(driver, database=rcg.ricgraph_databasename()))

    def chrome():
        from ricgraph_explorer_constants import html_body_start, html_body_end
        from ricgraph_explorer_html import get_page_title, get_page_footer

        return html_body_start + get_page_title(
            title="Topics"
        ), get_page_footer() + html_body_end

    return create_topics_blueprint(provider, chrome, hide_when_empty=True)
