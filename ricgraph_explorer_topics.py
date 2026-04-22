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

from ricgraph import ricgraph_database, ricgraph_databasename
from ricgraph_explorer_constants import RESEARCH_OUTPUT_COLUMNS, DETAIL_COLUMNS, MAX_ITEMS
from ricgraph_explorer_constants import html_body_start, html_body_end
from ricgraph_explorer_init import get_ricgraph_explorer_global
from ricgraph_explorer_utils import (get_html_for_cardstart, get_html_for_cardend,
                                     get_page_title, get_message, get_url_parameter_list,
                                     get_you_searched_for_card)
from ricgraph_explorer_table import get_regular_table


_topicspage_bp = Blueprint(name='topicspage', import_name=__name__)

MAX_TOPICS = 10


def _get_all_topics(max_nr_items: int = 0) -> List[str]:
    """Retrieve all topic values from Ricgraph.

    Topic nodes are defined as:
        name="TOPIC" AND category="topic"

    :param max_nr_items: maximum number of topics to return, 0 = no limit
    :return: list of topic strings (node.value)
    """
    graph = get_ricgraph_explorer_global('graph')
    if graph is None:
        print('\n_get_all_topics(): Error: graph has not been initialized or opened.\n\n')
        return []

    cypher_query = 'MATCH (t:RicgraphNode) '
    cypher_query += 'WHERE t.name="TOPIC" AND t.category="topic" '
    cypher_query += 'RETURN DISTINCT t.value AS topic_value '
    cypher_query += 'ORDER BY toLower(topic_value) '
    if max_nr_items > 0:
        cypher_query += 'LIMIT $max_nr_items '

    cypher_result, _, _ = graph.execute_query(cypher_query,
                                              max_nr_items=int(max_nr_items),
                                              database_=ricgraph_databasename())

    topics = []
    for rec in cypher_result:
        topic_value = rec.get('topic_value')
        if topic_value is not None:
            topics.append(str(topic_value))
    return topics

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
                              max_nr_items: int = MAX_ITEMS) -> List[Node]:
    """Find DOI nodes that match ALL selected topics (AND relation)."""

    if len(selected_topics) == 0:
        return []

    graph = get_ricgraph_explorer_global('graph')
    if graph is None:
        print('\n_find_doi_nodes_for_topics(): Error: graph has not been initialized or opened.\n\n')
        return []

    cypher_query = '''
    MATCH (doi:RicgraphNode)-[]-(t:RicgraphNode)
    WHERE doi.name = "DOI"
      AND t.name = "TOPIC"
      AND t.category = "topic"
      AND t.value IN $selected_topics
    WITH doi, COUNT(DISTINCT t.value) AS cnt
    WHERE cnt = $nr_topics
    RETURN DISTINCT doi AS doi_node
    ORDER BY doi.value
    '''

    if int(max_nr_items) > 0:
        cypher_query += 'LIMIT $max_nr_items'

    cypher_result, _, _ = graph.execute_query(
        cypher_query,
        selected_topics=selected_topics,
        nr_topics=len(selected_topics),
        max_nr_items=int(max_nr_items),
        database_=ricgraph_databasename()
    )

    doi_nodes = []
    for rec in cypher_result:
        doi_node = rec.get('doi_node')
        if doi_node is not None:
            doi_nodes.append(doi_node)

    return doi_nodes



def _find_personroots_for_doi_nodes(doi_nodes: List[Node],
                                   max_nr_items: int = MAX_ITEMS) -> List[Node]:
    """Find all person-root nodes connected to a list of DOI nodes."""

    if len(doi_nodes) == 0:
        return []

    graph = get_ricgraph_explorer_global('graph')
    if graph is None:
        print('\n_find_personroots_for_doi_nodes(): Error: graph has not been initialized or opened.\n\n')
        return []

    doi_values = []
    for d in doi_nodes:
        if d is None:
            continue
        if 'value' in d and d['value'] is not None:
            doi_values.append(str(d['value']))

    if len(doi_values) == 0:
        return []

    cypher_query = '''
    MATCH (p:RicgraphNode)-[]-(doi:RicgraphNode)
    WHERE p.name = "person-root"
      AND doi.name = "DOI"
      AND doi.value IN $doi_values
    RETURN DISTINCT p AS personroot
    ORDER BY p.value
    '''

    if int(max_nr_items) > 0:
        cypher_query += 'LIMIT $max_nr_items'

    cypher_result, _, _ = graph.execute_query(
        cypher_query,
        doi_values=doi_values,
        max_nr_items=int(max_nr_items),
        database_=ricgraph_databasename()
    )

    persons = []
    for rec in cypher_result:
        p = rec.get('personroot')
        if p is not None:
            persons.append(p)

    return persons


def _get_topic_selector_html(all_topics: List[str],
                             selected_topics: List[str]) -> str:
    """Create HTML for a topic selection form with search and checkboxes.
    Selected topics are pinned to the top for easy unselecting.
    :param all_topics: list of all topic values
    :param selected_topics: currently selected topic values
    :return: html string
    """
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
    page_footer = get_ricgraph_explorer_global('page_footer')

    discoverer_mode = request.args.get('discoverer_mode', default='')
    max_nr_items = request.args.get('max_nr_items', default=str(MAX_ITEMS))

    try:
        max_nr_items_int = int(max_nr_items)
    except ValueError:
        max_nr_items_int = MAX_ITEMS

    if discoverer_mode == 'details_view':
        table_columns = DETAIL_COLUMNS
    else:
        table_columns = RESEARCH_OUTPUT_COLUMNS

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
    html += get_regular_table(nodes_list=doi_nodes,
                              table_header='DOI research results matching all selected topics:',
                              table_columns=table_columns,
                              discoverer_mode=discoverer_mode,
                              extra_url_parameters={'max_nr_items': str(max_nr_items_int),
                                                    'max_nr_table_rows': '0'})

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
                              table_header='Person-root nodes connected to these DOI research results:',
                              table_columns=table_columns,
                              discoverer_mode=discoverer_mode,
                              extra_url_parameters={'max_nr_items': str(max_nr_items_int),
                                                    'max_nr_table_rows': '0'})

    html += get_you_searched_for_card(
        value=', '.join(selected_topics),
        category='topic',
        extra_url_parameters={'max_nr_items': str(max_nr_items_int)}
    )

    html += page_footer + html_body_end
    return html
