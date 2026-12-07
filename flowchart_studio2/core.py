"""Headless, GUI-independent application facade over the original parser and layout."""
from dataclasses import dataclass
from . import legacy

@dataclass(frozen=True)
class NodeMapping:
    node_id: str
    line: int
    label: str
    kind: str

def walk_nodes(stmts, prefix=""):
    result = []
    for index, stmt in enumerate(stmts):
        key = f"{prefix}/{index}:{type(stmt).__name__}"
        line = getattr(stmt, "line", None)
        label = str(getattr(stmt, "text", getattr(stmt, "cond", getattr(stmt, "head", ""))))
        if isinstance(line, int) and line > 0:
            result.append(NodeMapping(key, line, label, type(stmt).__name__))
        for attr in ("then", "other", "body", "default"):
            children = getattr(stmt, attr, None)
            if isinstance(children, list):
                result.extend(walk_nodes(children, key + '/' + attr))
        for case_idx, case in enumerate(getattr(stmt, "cases", []) or []):
            if isinstance(case, tuple) and len(case) == 2:
                result.extend(walk_nodes(case[1], key + f'/case{case_idx}'))
    return result

def analyze_source(source, language='auto', options=None):
    program = legacy.parse_code(source, language)
    scene = legacy.build_scene(program, options or {})
    mapping = []
    for i, fn in enumerate(program.funcs):
        mapping.extend(walk_nodes(fn.body, f"func{i}:{fn.name}"))
    return program, scene, mapping
