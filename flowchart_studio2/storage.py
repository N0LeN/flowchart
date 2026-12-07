"""Atomic versioned project persistence and crash recovery."""
import json
import os
import tempfile
from pathlib import Path

VERSION = 2

def write_atomic(path, data):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + target.name + '-', dir=target.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def save(path, code, language, overrides=None):
    write_atomic(path, {'format_version': VERSION, 'code': code,
                        'language': language, 'overrides': overrides or {}})

def load(path):
    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError('Invalid project structure')
    if 'format_version' not in data and 'teams' in data:
        teams = data.get('teams', [])
        first = next((t for t in teams if isinstance(t, dict) and t.get('code')), {})
        lang = {'Python': 'python', 'C#': 'csharp', 'C++': 'cpp'}.get(first.get('lang'), 'auto')
        return {'format_version': VERSION, 'code': first.get('code', ''),
                'language': lang, 'overrides': {}, 'legacy_teams': teams}
    if data.get('format_version') != VERSION:
        raise ValueError('Unsupported project version')
    if not isinstance(data.get('code'), str) or not isinstance(data.get('overrides', {}), dict):
        raise ValueError('Invalid project fields')
    return data

def recovery_path(project_path):
    return str(Path(project_path).with_suffix(Path(project_path).suffix + '.autosave'))

def save_snapshot(path, code, language, overrides=None, keep=10):
    """Rotate independent recovery snapshots before writing a new recovery file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    for index in range(keep - 1, 0, -1):
        older = target.with_name(target.name + f'.{index}')
        newer = target if index == 1 else target.with_name(target.name + f'.{index-1}')
        if newer.exists():
            os.replace(newer, older)
    save(target, code, language, overrides)


def list_snapshots(path, keep=10):
    target = Path(path)
    candidates = [target] + [target.with_name(target.name + f'.{i}') for i in range(1, keep)]
    return [p for p in candidates if p.exists()]
