"""FR-DI-10 (requirements.txt)."""

from pathlib import Path

from gitv.domain.dependencies.models import Scope
from gitv.domain.dependencies.requirements import parse_requirements

TEXT = """\
# comment
requests==2.25.1
Flask_SQLAlchemy[async] == 3.0.2 ; python_version >= "3.8"
urllib3==1.26.5 \\
    --hash=sha256:abc \\
    --hash=sha256:def
idna==2.10  # trailing comment
-r other.txt
-e .
django>=4.2
numpy
pkg @ https://example.test/pkg.whl
"""


def test_fr_di_10_pinned_lines_are_direct_prod_without_path() -> None:
    result = parse_requirements(TEXT, "requirements.txt")
    got = {(o.component.name, o.component.version) for o in result.occurrences}
    assert got == {
        ("requests", "2.25.1"),
        ("flask-sqlalchemy", "3.0.2"),
        ("urllib3", "1.26.5"),
        ("idna", "2.10"),
    }
    assert all(o.direct and o.scope is Scope.PROD and o.path == () for o in result.occurrences)


def test_fr_di_10_counts_not_evaluated_lines() -> None:
    notices = parse_requirements(TEXT, "requirements.txt").notices
    assert [(n.code, n.detail) for n in notices] == [("not_evaluated", "5 lines")]


def test_fr_di_10_real_django_docs_requirements_unpinned() -> None:
    path = Path(__file__).parents[1] / "fixtures/lockfiles/real/django-docs_requirements.txt"
    result = parse_requirements(path.read_text(encoding="utf-8"), "docs/requirements.txt")
    assert result.occurrences == []
    assert result.notices[0].detail == "7 lines"


def test_fr_di_10_empty_file() -> None:
    result = parse_requirements("", "requirements.txt")
    assert result.occurrences == [] and result.notices == []
