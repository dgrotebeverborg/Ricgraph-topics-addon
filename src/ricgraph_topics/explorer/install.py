"""Install an external systemd-user override; never change the Ricgraph tree."""

import argparse
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from .launch import validate_root

MARKER = '# Managed by ricgraph-topics: Explorer integration\n'


def override_path(service):
    service = Path(service).absolute()
    return service.parent / (service.name + '.d') / '90-ricgraph-topics.conf'


def _upstream_command(text):
    starts = [line.partition('=')[2] for line in text.splitlines()
              if line.startswith('ExecStart=')]
    if len(starts) != 1:
        raise ValueError('Expected exactly one original ExecStart command')
    command = shlex.split(starts[0])
    target = 'ricgraph_explorer:create_ricgraph_explorer_app'
    if (len(command) < 4 or command[1:3] != ['-m', 'uvicorn']
            or command[3] != target or not Path(command[0]).name.startswith('python')):
        raise ValueError('Supported service: Python -m uvicorn with the Ricgraph factory')
    parser = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    parser.add_argument('--factory', action='store_true')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--log-level', default='info')
    try:
        options, unknown = parser.parse_known_args(command[4:])
    except (argparse.ArgumentError, SystemExit) as error:
        raise ValueError('Invalid original uvicorn options') from error
    if unknown or not 1 <= options.port <= 65535:
        raise ValueError('Unsupported uvicorn options; original service is unchanged')
    return command[0], options


def _owned(path):
    if path.is_symlink():
        raise ValueError('Refusing a symlinked topics override')
    if path.exists() and not path.read_text().startswith(MARKER):
        raise ValueError('Existing override is not owned by ricgraph-topics')


def install(root, service, dropins=()):
    root = validate_root(root)
    service = Path(service).absolute()
    override = override_path(service)
    if service.resolve().is_relative_to(root) or override.resolve().is_relative_to(root):
        raise ValueError('Service configuration must be outside the Ricgraph tree')
    fragments = set(override.parent.glob('*.conf')) | {Path(p) for p in dropins}
    for fragment in fragments:
        if fragment.resolve() == override.resolve():
            continue
        if re.search(r'^\s*ExecStart\s*=', fragment.read_text(), re.MULTILINE):
            raise ValueError('Existing ExecStart override would conflict: ' + str(fragment))
    python, options = _upstream_command(service.read_text())
    args = [python, '-m', 'ricgraph_topics.explorer.launch', '--ricgraph-root',
            str(root).replace('%', '%%'), '--host', options.host, '--port', str(options.port),
            '--log-level', options.log_level]
    if any(any(char in arg for char in '\0\r\n') for arg in args):
        raise ValueError('Control characters are not allowed in service arguments')
    # Preserve existing systemd specifiers; only the new root path is literal.
    content = MARKER + '[Service]\nExecStart=\nExecStart=' + shlex.join(args) + '\n'
    _owned(override)
    if override.exists() and override.read_text() == content:
        return False
    override.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=override.parent,
                                         prefix='.ricgraph-topics-', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        temporary.replace(override)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return True


def uninstall(service):
    override = override_path(service)
    _owned(override)
    if not override.exists():
        return False
    override.unlink()
    if not any(override.parent.iterdir()):
        override.parent.rmdir()
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ricgraph-root', type=Path)
    parser.add_argument('--service', required=True,
                        help='Name of an existing systemd-user Explorer service')
    parser.add_argument('--remove', action='store_true')
    parser.add_argument('--restart', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.@-]+\.service', args.service):
        parser.error('supply a systemd-user service name ending in .service')
    service = Path.home() / '.config/systemd/user' / args.service
    if args.remove:
        changed = uninstall(service)
    else:
        if args.ricgraph_root is None:
            parser.error('--ricgraph-root is required for installation')
        # Include vendor/inherited fragments, not just siblings of our file.
        subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
        effective = subprocess.run(
            ['systemctl', '--user', 'show', args.service, '--property=DropInPaths', '--value'],
            text=True, capture_output=True, check=True,
        )
        changed = install(args.ricgraph_root, service, dropins=shlex.split(effective.stdout))
    if args.restart:
        subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
        subprocess.run(['systemctl', '--user', 'restart', args.service], check=True)
    print(('Removed' if args.remove else 'Installed') + ' Explorer integration: '
          + str(override_path(service)) + (' (changed)' if changed else ' (unchanged)'))


if __name__ == '__main__':
    main()
