from pathlib import Path
import pytest


def installer():
    from ricgraph_topics.explorer import install
    return install


def project(tmp_path, version='3.5'):
    root = tmp_path / 'Ricgraph repo'
    root.mkdir()
    (root / 'pyproject.toml').write_text('[project]\nversion="' + version + '"\n')
    (root / 'ricgraph_explorer').mkdir()
    original = root / 'ricgraph_explorer/ricgraph_explorer.py'
    original.write_text('original Explorer source\n')
    (root / 'ricgraph_explorer/ricgraph_explorer_topics.py').write_text('original topics source\n')
    service = tmp_path / 'units/ricgraph.service'
    service.parent.mkdir()
    service.write_text('[Service]\nExecStart=/env/bin/python -m uvicorn ricgraph_explorer:create_ricgraph_explorer_app --factory --host 127.0.0.1 --port 3031 --log-level warning\nRestart=on-failure\n')
    return root, original, service


def test_install_preserves_repo_and_original_service(tmp_path):
    module = installer()
    root, original, service = project(tmp_path)
    source, unit = original.read_bytes(), service.read_bytes()
    assert module.install(root, service)
    assert not module.install(root, service)
    assert original.read_bytes() == source and service.read_bytes() == unit
    override = module.override_path(service)
    assert not override.is_relative_to(root)
    text = override.read_text()
    assert 'ExecStart=\n' in text and 'ricgraph_topics.explorer.launch' in text
    assert '--port 3031' in text and '--host 127.0.0.1' in text
    assert module.uninstall(service) and not override.exists()
    assert service.read_bytes() == unit and original.read_bytes() == source


def test_unsupported_version_and_command_do_not_write_override(tmp_path):
    module = installer()
    root, original, service = project(tmp_path, '3.1')
    with pytest.raises(ValueError):
        module.install(root, service)
    assert not module.override_path(service).exists()
    (root / 'pyproject.toml').write_text('[project]\nversion="3.5"\n')
    service.write_text('[Service]\nExecStart=/other/server --port 3031\n')
    with pytest.raises(ValueError):
        module.install(root, service)
    assert not module.override_path(service).exists()


def test_uninstall_preserves_unowned_override(tmp_path):
    module = installer()
    _, _, service = project(tmp_path)
    override = module.override_path(service)
    override.parent.mkdir()
    override.write_text('[Service]\nEnvironment=CUSTOM=yes\n')
    with pytest.raises(ValueError):
        module.uninstall(service)
    assert override.exists()


def test_linked_service_keeps_override_in_user_configuration(tmp_path):
    module = installer()
    root, _, service = project(tmp_path)
    vendor = tmp_path / 'vendor/original.service'
    vendor.parent.mkdir()
    vendor.write_bytes(service.read_bytes())
    service.unlink()
    service.symlink_to(vendor)
    module.install(root, service)
    expected = service.parent / (service.name + '.d') / '90-ricgraph-topics.conf'
    assert expected.is_file()
    assert not (vendor.parent / (vendor.name + '.d')).exists()


def test_existing_systemd_home_specifier_is_preserved(tmp_path):
    module = installer()
    root, _, service = project(tmp_path)
    service.write_text(service.read_text().replace('/env/bin/python', '%h/env/bin/python'))
    module.install(root, service)
    content = module.override_path(service).read_text()
    assert 'ExecStart=%h/env/bin/python ' in content
    assert '%%h/env/bin/python' not in content


def test_temporary_symlink_cannot_overwrite_ricgraph_source(tmp_path):
    module = installer()
    root, original, service = project(tmp_path)
    before = original.read_bytes()
    override = module.override_path(service)
    override.parent.mkdir()
    override.with_suffix('.tmp').symlink_to(original)
    module.install(root, service)
    assert original.read_bytes() == before


def test_existing_start_override_is_not_displaced(tmp_path):
    module = installer()
    root, _, service = project(tmp_path)
    override = module.override_path(service)
    override.parent.mkdir()
    foreign = override.parent / '99-custom.conf'
    foreign.write_text('[Service]\nExecStart=\nExecStart=/other/python -m uvicorn app:app --port 8888\n')
    with pytest.raises(ValueError, match='ExecStart'):
        module.install(root, service)
    assert not override.exists()
