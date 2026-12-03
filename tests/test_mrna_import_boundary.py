"""The guardrail from the plan's section 12, enforced rather than trusted.

domains/mrna_design and domains/protein_design must not import each other, in
either direction. That is what keeps a future product split possible without
the split happening now, and discipline alone does not hold a rule like this.
"""

from __future__ import annotations

import ast
from pathlib import Path

DOMAINS = Path(__file__).resolve().parents[1] / "src" / "cellertz" / "domains"


def _imports(package: Path) -> dict[Path, list[str]]:
    found: dict[Path, list[str]] = {}
    for source in sorted(package.rglob("*.py")):
        names: list[str] = []
        tree = ast.parse(source.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
        found[source] = names
    return found


def test_mrna_design_never_imports_protein_design() -> None:
    offenders = {
        str(source.relative_to(DOMAINS)): [name for name in names if "protein_design" in name]
        for source, names in _imports(DOMAINS / "mrna_design").items()
    }
    assert not {path: names for path, names in offenders.items() if names}


def test_protein_design_never_imports_mrna_design() -> None:
    offenders = {
        str(source.relative_to(DOMAINS)): [name for name in names if "mrna_design" in name]
        for source, names in _imports(DOMAINS / "protein_design").items()
    }
    assert not {path: names for path, names in offenders.items() if names}


def test_mrna_design_imports_no_framework() -> None:
    """A domain stays importable without Django, a web server or a database."""

    banned = ("django", "coscientist", "sqlite3", "http", "urllib", "requests")
    offenders: dict[str, list[str]] = {}
    for source, names in _imports(DOMAINS / "mrna_design").items():
        bad = [name for name in names if name.split(".")[0] in banned]
        if bad:
            offenders[str(source.relative_to(DOMAINS))] = bad
    assert not offenders
