import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "kalmetra"


def imports_of(folder: Path) -> set[str]:
    found: set[str] = set()
    paths = list(folder.rglob("*.py"))
    assert paths, folder
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                found.add(node.module)
                found.update(f"{node.module}.{alias.name}" for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                raise AssertionError(f"relative import in {path}: keep imports absolute so this rule can see them")
    return found


def test_the_core_never_imports_care():
    for folder in ("domain", "application", "adapters", "i18n"):
        assert not [name for name in imports_of(ROOT / folder) if name.startswith("kalmetra.care")], folder


def test_care_never_imports_a_game_or_the_adapters_of_the_core():
    forbidden = ("kalmetra.games", "kalmetra.adapters", "kalmetra.main")
    assert not [name for name in imports_of(ROOT / "care") if name.startswith(forbidden)]


def test_inside_care_the_domain_depends_on_nothing_and_application_never_on_adapters():
    assert not [name for name in imports_of(ROOT / "care" / "domain") if name.startswith("kalmetra")]
    assert not [name for name in imports_of(ROOT / "care" / "application") if name.startswith("kalmetra.care.adapters")]
