"""A window with no console (pythonw.exe) gives every console program it starts one of its own: the user sees a
console flash for each background `git` call. `hostenv.NO_WINDOW` is what stops it, and every spawn must pass it."""

import ast
import subprocess
from pathlib import Path

import pytest

from decompnet import hostenv
from decompnet.app import repository_sync

SOURCE = Path(__file__).resolve().parents[1] / 'src'
CALLS = {'run', 'Popen', 'check_output', 'check_call', 'call'}


def _git_names(scope):
    """The local names holding git's path in one function or module (`git = shutil.which('git')`)."""
    names = set()
    for node in ast.walk(scope):
        if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)):
            continue
        func = node.value.func
        if not (isinstance(func, ast.Attribute) and func.attr == 'which' and node.value.args):
            continue
        first = node.value.args[0]
        if isinstance(first, ast.Constant) and first.value == 'git':
            names.update(target.id for target in node.targets if isinstance(target, ast.Name))
    return names


def _command_names(node):
    """Every name the call's command line mentions, through `limits.capped([...])` too."""
    seen = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            seen.add(child.id)
    return seen


def _git_spawns(path):
    """Each subprocess call in the file whose command line runs git, and whether it hides its console."""
    text = path.read_text(encoding='utf-8')
    tree = ast.parse(text)
    names = _git_names(tree)
    found = []
    for scope in ast.walk(tree):
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names |= _git_names(scope)
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in CALLS
                and isinstance(node.func.value, ast.Name) and node.func.value.id == 'subprocess'):
            continue
        runs_git = 'git' in ast.unparse(node.args[0]) if node.args else False
        runs_git = runs_git or bool(_command_names(node) & names)
        if not runs_git:
            continue
        hides = 'creationflags' in ast.unparse(node)
        found.append((node.lineno, hides))
    return found


@pytest.mark.parametrize('path', sorted(SOURCE.rglob('*.py')), ids=lambda path: str(path.relative_to(SOURCE)))
def test_every_background_git_call_hides_its_console(path):
    bare = [line for line, hides in _git_spawns(path) if not hides]
    assert not bare, f'{path.relative_to(SOURCE)} starts git without creationflags at line(s) {bare}'


def test_sync_git_passes_no_window(monkeypatch):
    seen = {}
    monkeypatch.setattr(repository_sync.shutil, 'which', lambda name: 'git')

    def run(argv, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(argv, 0, b'', b'')

    monkeypatch.setattr(repository_sync.subprocess, 'run', run)
    repository_sync.git(Path('.'), 'status', '--short')
    assert seen['creationflags'] == hostenv.NO_WINDOW
