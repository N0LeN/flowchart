"""Compatibility checks for the deduplicated legacy module and its entry points."""
import importlib
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_root_import_is_canonical_module(monkeypatch):
    compatibility = importlib.import_module('flowchart_studio')
    canonical = importlib.import_module('flowchart_studio2.legacy')
    assert compatibility is canonical
    assert compatibility._walk is canonical._walk
    assert compatibility._has_exit is canonical._has_exit
    # Function globals must see assignments made through the compatibility name.
    monkeypatch.setattr(compatibility, 'GAP', 47)
    assert canonical.GAP == 47
    assert canonical.box_lay.__globals__['GAP'] == 47


@pytest.mark.parametrize('operation', ['diagram', 'analysis'])
def test_existing_entrypoints_from_unrelated_directory(tmp_path, operation):
    directory = tmp_path / 'unrelated working directory'
    directory.mkdir()
    source = directory / 'input with spaces.py'
    source.write_text('def f(x):\n    if x > 0:\n        print(x)\n    else:\n        print(0)\n    return x\n', encoding='utf-8')
    environment = os.environ.copy()
    environment['PYTHONPATH'] = os.pathsep.join(filter(None, [str(ROOT), environment.get('PYTHONPATH')]))
    outputs = []
    for name, entrypoint in [('root', [str(ROOT / 'flowchart_studio.py')]),
                             ('package', ['-m', 'flowchart_studio2'])]:
        arguments = [str(source), '-l', 'python']
        if operation == 'diagram':
            output = directory / f'{name} output with spaces.svg'
            arguments.extend(['--yesno', '-o', str(output)])
        else:
            arguments.append('--check')
        result = subprocess.run([sys.executable, *entrypoint, *arguments], cwd=directory,
                                env=environment, text=True, capture_output=True)
        assert result.returncode == 0, result.stdout + result.stderr
        if operation == 'diagram':
            svg = output.read_text(encoding='utf-8')
            assert '<svg' in svg and 'Да' in svg and 'Нет' in svg
            outputs.append(svg)
        else:
            assert 'нигде не вызывается' in result.stdout
            outputs.append(result.stdout)
    assert outputs[0] == outputs[1]
