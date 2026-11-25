import hashlib
import sys
import types


class Queries:
    available = False

    def __init__(self, store):
        pass

    def has_topics(self):
        return self.available

    def search_topics(self, q, limit=50):
        return [{'id': 'https://openalex.org/T1', 'name': 'Water studies'}]

    def topic_names(self, ids):
        return []


def test_launcher_preserves_sources_and_topics_appear_without_restart(tmp_path, monkeypatch):
    from ricgraph_topics.explorer import integration, launch
    root = tmp_path / 'ricgraph'
    appdir = root / 'ricgraph_explorer'
    appdir.mkdir(parents=True)
    (root / 'pyproject.toml').write_text('[project]\nversion="3.5"\n')
    (appdir / 'ricgraph_explorer_topics.py').write_text("from flask import Blueprint\n_topicspage_bp=Blueprint('topicspage',__name__)\n@_topicspage_bp.get('/topicspage/')\ndef topicspage():return 'original example'\n")
    (appdir / 'ricgraph_explorer.py').write_text("from flask import Flask\nfrom ricgraph_explorer_topics import _topicspage_bp\ndef create_ricgraph_explorer_app():\n app=Flask(__name__)\n app.register_blueprint(_topicspage_bp)\n return app\n")
    files = [root / 'pyproject.toml', *appdir.glob('*.py')]
    before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setattr(sys, 'dont_write_bytecode', sys.dont_write_bytecode)
    for name in ['ricgraph_explorer', 'ricgraph_explorer_topics']:
        monkeypatch.delitem(sys.modules, name, raising=False)
    rcg = types.ModuleType('ricgraph')
    rcg.open_ricgraph = lambda: object()
    rcg.ricgraph_databasename = lambda: 'neo4j'
    monkeypatch.setitem(sys.modules, 'ricgraph', rcg)
    constants = types.ModuleType('ricgraph_explorer_constants')
    constants.html_body_start = '<html><body>'
    constants.html_body_end = '</body></html>'
    monkeypatch.setitem(sys.modules, constants.__name__, constants)
    html = types.ModuleType('ricgraph_explorer_html')
    html.get_page_title = lambda title: '<h1>' + title + '</h1>'
    html.get_page_footer = lambda: '<footer>Ricgraph</footer>'
    monkeypatch.setitem(sys.modules, html.__name__, html)
    monkeypatch.setattr(integration, 'GraphQueries', Queries)
    Queries.available = False
    try:
        app = launch.create_app(root)
        client = app.test_client()
        response = client.get('/topicspage/')
        assert response.status_code == 200 and b'Topics' in response.data
        assert b'<form' not in response.data and b'original example' not in response.data
        Queries.available = True
        assert b'Water studies' in client.get('/topicspage/').data
        Queries.available = False
        assert b'<form' not in client.get('/topicspage/').data
        assert before == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
        assert not list(root.rglob('__pycache__'))
    finally:
        for name in ['ricgraph_explorer', 'ricgraph_explorer_topics']:
            sys.modules.pop(name, None)
