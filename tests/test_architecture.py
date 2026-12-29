"""Checks the allowed import directions by reading the source files with ast."""
import ast
from pathlib import Path

CONTEXTS = Path(__file__).resolve().parents[1] / "osm_berlin"


def imported_names(path):
    """Every dotted name a file imports, e.g. 'a.b' and 'a.b.c' for 'from a.b import c'."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            yield module
            yield from (f"{module}.{alias.name}" for alias in node.names)


def violations(layer, forbidden):
    files = list(CONTEXTS.glob(f"*/{layer}/**/*.py"))
    assert files, f"no files found for layer {layer}"
    return [
        f"{path.relative_to(CONTEXTS)} imports {name}"
        for path in files
        for name in imported_names(path)
        if forbidden & set(name.split("."))
    ]


def test_domain_imports_no_frameworks_or_config():
    assert violations("domain", {"streamlit", "geopandas", "folium", "config"}) == []


def test_application_imports_nothing_from_infrastructure():
    assert violations("application", {"infrastructure"}) == []
