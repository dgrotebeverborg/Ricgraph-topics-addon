import importlib.util
from pathlib import Path
import pytest


def test_install_is_version_guarded_reversible_and_idempotent(tmp_path):
    path = Path(__file__).resolve().parents[1] / "scripts/install_explorer_addon.py"
    spec = importlib.util.spec_from_file_location("installer", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / "ricgraph_explorer").mkdir()
    target = tmp_path / "ricgraph_explorer/ricgraph_explorer.py"
    target.write_text(module.ORIGINAL + "\n")
    (tmp_path / "pyproject.toml").write_text('[project]\nversion="3.1"\n')
    with pytest.raises(ValueError):
        module.install(tmp_path)
    assert target.read_text() == module.ORIGINAL + "\n"
    (tmp_path / "pyproject.toml").write_text('[project]\nversion="3.5"\n')
    assert module.install(tmp_path)
    assert not module.install(tmp_path)
    compile(target.read_text(), str(target), "exec")
    assert (
        target.with_suffix(".py.before-topics-addon").read_text()
        == module.ORIGINAL + "\n"
    )
