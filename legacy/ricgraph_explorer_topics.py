# ########################################################################
#
# Ricgraph - Research in context graph
#
# ########################################################################
#
# MIT License
#
# Copyright (c) 2025 Rik D.T. Janssen
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# ########################################################################
#
# Ricgraph Explorer Topics functions.
#
# For more information about Ricgraph and Ricgraph Explorer,
# go to https://www.ricgraph.eu and https://docs.ricgraph.eu.
#
# ########################################################################
#
# Original version Rik D.T. Janssen, November 2025.
#
# ########################################################################


from typing import List

from flask import Blueprint, request
from neo4j.graph import Node

from ricgraph import (ricgraph_database, ricgraph_databasename, ricgraph_nr_nodes,
                      read_all_nodes, get_all_neighbor_nodes, get_all_personroot_nodes)
from ricgraph_explorer_constants import TABLE_RESEARCH_OUTPUT_COLUMNS, TABLE_DETAIL_COLUMNS, MAX_ITEMS_TO_RETURN
from ricgraph_explorer_constants import html_body_start, html_body_end
from ricgraph_explorer_init import get_ricgraph_explorer_global
from ricgraph_explorer_html import (get_html_for_cardstart, get_html_for_cardend,
                                    get_page_title, get_message, get_you_searched_for_card,
                                    get_page_footer)
from ricgraph_explorer_utils import get_url_parameter_list, get_url_page_params, get_url_query_params
from ricgraph_explorer_table import get_regular_table


_topicspage_bp = Blueprint(name='topicspage', import_name=__name__)

MAX_TOPICS = 10


def _get_all_topics(max_nr_items: int = 0) -> list:
    """Read all values of TOPIC nodes from Ricgraph.

    Adapted from read_all_values_of_property() in ricgraph/ricgraph_cypher.py.
    Changes made:
    - Renamed to _get_all_topics()
    - Removed generic parameter filters and hardcoded the Cypher query specifically for TOPIC nodes
    - Added None guard in sorted() to prevent AttributeError on empty db
    Original function location: ricgraph/ricgraph_cypher.py
    """
    graph = get_ricgraph_explorer_global('graph')
    if graph is None:
        print('\n_get_all_topics(): Error: graph has not been initialized or opened.\n\n')
        return []

    if ricgraph_nr_nodes() == 0:
        print('\n_get_all_topics(): Warning: graph is empty.')
        return []

    cypher_query = 'MATCH (node:RicgraphNode) '
    cypher_query += 'WHERE node.name="TOPIC" AND node.category="topic" '
    cypher_query += 'RETURN DISTINCT node.value AS entry '

    if max_nr_items > 0:
        cypher_query += 'LIMIT $max_nr_items '

    result, _, _ = graph.execute_query(query_=cypher_query,
                                       max_nr_items=int(max_nr_items),
                                       database_=ricgraph_databasename())
    if len(result) == 0:
        return []

    result_list = [record['entry'] for record in result]
    result_list_sorted = sorted(
        (x for x in result_list if x is not None),
        key=lambda x: x.lower()
    )
    return result_list_sorted

def _get_selected_topics_from_request() -> List[str]:
    """Parse topic selections from request arguments.

    The UI uses repeated GET parameters:
        ?topic=Topic+1&topic=Topic+2...

    :return: list of selected topic strings (max MAX_TOPICS)
    """
    selected = get_url_parameter_list('topic', use_escape=False)
    cleaned = []
    for t in selected:
        if t is None:
            continue
        t = str(t).strip()
        if t == '':
            continue
        if t not in cleaned:
            cleaned.append(t)

    return cleaned[:MAX_TOPICS]


def _find_doi_nodes_for_topics(selected_topics: List[str],
                               max_nr_items: int = MAX_ITEMS_TO_RETURN) -> List[Node]:
    """Find DOI nodes that match ALL selected topics (AND relation).

    Refactored to use get_all_neighbor_nodes() instead of a custom Cypher query.
    Trade-off: N queries (one per topic) instead of one batched query.
    AND-logic is enforced by intersecting element_id sets in Python.
    """
    if len(selected_topics) == 0:
        return []

    doi_dicts: list[dict] = []
    for topic_value in selected_topics:
        topic_nodes = read_all_nodes(name='TOPIC', category='topic', value=topic_value)
        if len(topic_nodes) == 0:
            # This topic has no node in the graph → AND result is always empty.
            return []
        doi_neighbors = get_all_neighbor_nodes(node=topic_nodes[0], name_want=['DOI'])
        # Key by element_id: Node.__hash__ is not patched, so plain set() is unreliable.
        doi_dicts.append({n.element_id: n for n in doi_neighbors})

    # Intersect across all topics (AND logic).
    shared_ids: set = set(doi_dicts[0].keys())
    for d in doi_dicts[1:]:
        shared_ids &= set(d.keys())

    result = [doi_dicts[0][eid] for eid in shared_ids]
    result.sort(key=lambda n: (n['value'] or '').lower())

    if max_nr_items > 0:
        result = result[:max_nr_items]

    return result



def _find_personroots_for_doi_nodes(doi_nodes: List[Node],
                                    max_nr_items: int = MAX_ITEMS_TO_RETURN) -> List[Node]:
    """Find all person-root nodes connected to a list of DOI nodes.

    Refactored to use get_all_personroot_nodes() instead of a custom Cypher query.
    Trade-off: one query per DOI node instead of one batched query.
    """
    if len(doi_nodes) == 0:
        return []

    seen_ids: set = set()
    persons: List[Node] = []

    for doi_node in doi_nodes:
        if doi_node is None:
            continue
        for personroot in get_all_personroot_nodes(node=doi_node):
            if personroot.element_id not in seen_ids:
                seen_ids.add(personroot.element_id)
                persons.append(personroot)

    persons.sort(key=lambda n: (n['value'] or '').lower())

    if max_nr_items > 0:
        persons = persons[:max_nr_items]

    return persons

def _get_topic_selector_html(all_topics: List[str],
                             selected_topics: List[str]) -> str:
    """Create HTML for a topic selection form with search and checkboxes.
    Selected topics are pinned to the top for easy unselecting.
    :param all_topics: list of all topic values
    :param selected_topics: currently selected topic values
    :return: html string
    """
    html = ''
    if len(all_topics) == 0:
        html += get_message(message='No topics were found in Ricgraph.', please_try_again=False)
        html += get_html_for_cardend()
        return html

    html = get_html_for_cardstart()
    html += '<h2>Select up to ' + str(MAX_TOPICS) + ' topics</h2>'
    html += 'This page allows you to select topics harvested into Ricgraph. '
    html += 'Ricgraph Explorer will show all DOI research results that match <em>all</em> selected topics.'

    html += '<form method="get" action="/topicspage/" id="topicForm">'

    # Section for pinned (selected) topics
    # Displayed at the top so users can easily unselect them.
    if len(selected_topics) > 0:
        html += '<div id="selectedTopicsSection" class="w3-panel w3-light-grey w3-leftbar w3-border-yellow" style="padding: 10px; margin-bottom: 20px;">'
        html += '<strong>Currently selected (click to unselect):</strong>'
        html += '<div style="margin-top: 5px;">'
        for t in selected_topics:
            val_escaped = str(t).replace('"', '&quot;')
            html += '<div class="topic-item-selected" style="display: inline-block; margin-right: 15px;">'
            # These are on by default
            html += '<input class="w3-check" type="checkbox" name="topic" value="' + val_escaped + '" checked>'
            html += '<label> ' + str(t) + '</label>'
            html += '</div>'
        html += '</div>'
        html += '<div style="margin-top: 10px;">'
        html += '<a href="/topicspage/" class="w3-small w3-text-red" style="text-decoration: none;">[Clear all selections]</a>'
        html += '</div>'
        html += '</div>'

    # Searchbar
    html += '<p>Type to search for more topics in the list below:</p>'
    html += '<input class="w3-input w3-border w3-padding" type="text" '
    html += 'placeholder="Search for topics..." id="topicSearchInput" onkeyup="filterTopics()">'

    # Scrollable list with remaining topics
    html += '<div id="topicList" class="w3-border" style="height: 250px; overflow-y: scroll; margin-top: 10px; padding: 10px;">'

    for t in all_topics:
        if t in selected_topics:
            continue

        val_escaped = str(t).replace('"', '&quot;')
        html += '<div class="topic-item" style="padding-bottom: 2px;">'
        html += '<input class="w3-check" type="checkbox" name="topic" value="' + val_escaped + '">'
        html += '<label> ' + str(t) + '</label>'
        html += '</div>'

    html += '</div>'

    # Javascript for filtering while using searchbar
    html += '''
    <script>
    function filterTopics() {
        var input, filter, div, items, label, i, txtValue;
        input = document.getElementById("topicSearchInput");
        filter = input.value.toUpperCase();
        div = document.getElementById("topicList");
        items = div.getElementsByClassName("topic-item");
        for (i = 0; i < items.length; i++) {
            label = items[i].getElementsByTagName("label")[0];
            if (label) {
                txtValue = label.textContent || label.innerText;
                if (txtValue.toUpperCase().indexOf(filter) > -1) {
                    items[i].style.display = "";
                } else {
                    items[i].style.display = "none";
                }
            }
        }
    }
    </script>
    '''

    html += '<br/>'
    html += '<input class="w3-button uu-yellow" type="submit" value="Search"/>'
    html += '</form>'
    html += get_html_for_cardend()
    return html


@_topicspage_bp.route(rule='/topicspage/', methods=['GET'])
def topicspage() -> str:
    """Ricgraph Explorer Topics page.

    Page behavior:
      - If no topics are selected: show topic selector.
      - If topics are selected:
          1) show the selection
          2) find DOI nodes that match ALL topics (AND)
          3) show DOI nodes
          4) show person-root nodes connected to those DOI nodes

    :return: html to be rendered.
    """
    page_footer = get_page_footer()
    page_params = get_url_page_params()
    query_params = get_url_query_params()

    discoverer_mode = request.args.get('discoverer_mode', default='')
    max_nr_items = request.args.get('max_nr_items', default=str(MAX_ITEMS_TO_RETURN))

    try:
        max_nr_items_int = int(max_nr_items)
    except ValueError:
        max_nr_items_int = MAX_ITEMS_TO_RETURN

    if discoverer_mode == 'details_view':
        table_columns = TABLE_DETAIL_COLUMNS
    else:
        table_columns = TABLE_RESEARCH_OUTPUT_COLUMNS

    selected_topics = _get_selected_topics_from_request()

    html = html_body_start

    html += get_page_title(title='Topics')

    # Always show selector (with preselection).
    all_topics = _get_all_topics()
    html += _get_topic_selector_html(all_topics=all_topics,
                                     selected_topics=selected_topics)

    # If nothing selected, stop here.
    if len(selected_topics) == 0:
        html += page_footer + html_body_end
        return html

    # Hard limit check.
    if len(selected_topics) > MAX_TOPICS:
        html += get_message(message='You selected too many topics. Maximum is '
                                   + str(MAX_TOPICS) + '.')
        html += page_footer + html_body_end
        return html

    # Find DOI nodes.
    doi_nodes = _find_doi_nodes_for_topics(selected_topics=selected_topics,
                                          max_nr_items=max_nr_items_int)

    if len(doi_nodes) == 0:
        html += get_message(message='Ricgraph Explorer could not find any DOI nodes '
                                   + 'that match all selected topics.')
        html += page_footer + html_body_end
        return html

    # Show DOI nodes.
    page_params['max_nr_table_rows'] = 0
    query_params['max_nr_items'] = 0
    html += get_regular_table(nodes_list=doi_nodes,
                              page_params=page_params,
                              query_params=query_params,
                              table_header='DOI research results matching all selected topics:',
                              table_columns=table_columns)

    # Find and show person-root nodes.
    persons = _find_personroots_for_doi_nodes(doi_nodes=doi_nodes,
                                             max_nr_items=max_nr_items_int)

    if len(persons) == 0:
        html += get_message(message='Ricgraph Explorer could not find any person-root nodes '
                                   + 'connected to these DOI nodes.',
                            please_try_again=False)
        html += page_footer + html_body_end
        return html

    html += get_regular_table(nodes_list=persons,
                              page_params=page_params,
                              query_params=query_params,
                              table_header='Person-root nodes connected to these DOI research results:',
                              table_columns=table_columns)

    html += get_you_searched_for_card(
        page_params=page_params,
        query_params=query_params,
    )

    html += page_footer + html_body_end
    return html