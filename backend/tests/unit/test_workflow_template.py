"""Workflow template gitv-remediate.yml (AP-6.3, SEC-06, 12 section on workflows).

Static checks instead of actionlint (not installed locally): pinned actions, minimal
permissions, inputs never pasted into shell code. The embedded pyproject edit is executed
against the demo project.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from gitv.adapters.github.app import run_title

TEMPLATE = Path(__file__).parents[3] / "workflows" / "gitv-remediate.yml"
TEXT = TEMPLATE.read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(TEXT)
STEPS = WORKFLOW["jobs"]["update"]["steps"]


def test_only_workflow_dispatch_with_the_inputs_gitv_sends() -> None:
    triggers = WORKFLOW[True]  # YAML 1.1 reads the key "on" as True
    assert list(triggers) == ["workflow_dispatch"]
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"ecosystem", "package", "version", "branch", "directory"}
    assert inputs["ecosystem"]["options"] == ["npm", "PyPI"]


def test_run_name_is_what_the_adapter_looks_for() -> None:
    assert WORKFLOW["run-name"].replace("${{ inputs.branch }}", "B") == run_title("B")


def test_permissions_are_minimal() -> None:
    assert WORKFLOW["permissions"] == {"contents": "write"}
    assert "permissions" not in WORKFLOW["jobs"]["update"]


def test_every_action_is_pinned_by_commit_sha() -> None:
    uses = [s["uses"] for s in STEPS if "uses" in s]
    assert uses
    for ref in uses:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", ref), ref


def test_inputs_never_appear_inside_shell_code() -> None:
    for step in STEPS:
        assert "${{" not in step.get("run", ""), step.get("name")


def test_inputs_are_checked_first() -> None:
    assert STEPS[0]["name"] == "Check inputs"


def _bash() -> str | None:
    """Bash as on the runner. On Windows only Git Bash: ``bash`` there may start WSL."""
    if sys.platform != "win32":
        return shutil.which("bash")
    git_bash = Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Git" / "bin" / "bash.exe"
    return str(git_bash) if git_bash.is_file() else None


def _check(env: dict[str, str]) -> int:
    bash = _bash()
    if bash is None:
        pytest.skip("bash not available")
    result = subprocess.run(  # noqa: S603 - fixed program, script from our own template
        [bash, "-c", STEPS[0]["run"]],
        env={**os.environ, **env},
        capture_output=True,
        check=False,
        timeout=30,
    )
    return result.returncode


GOOD = {
    "ECOSYSTEM": "npm",
    "PACKAGE": "lodash",
    "VERSION": "4.18.0",
    "BRANCH": "gitv/fix-12-a1b2c3",
    "DIRECTORY": ".",
}


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"PACKAGE": "@scope/pkg.js"},
        {"ECOSYSTEM": "PyPI", "PACKAGE": "Black_Formatter", "VERSION": "26.10.1"},
        {"DIRECTORY": "apps/web"},
    ],
)
def test_valid_inputs_pass(change: dict[str, str]) -> None:
    assert _check({**GOOD, **change}) == 0


@pytest.mark.parametrize(
    "change",
    [
        {"BRANCH": "main"},
        {"BRANCH": "gitv/fix-1-abc; rm -rf /"},
        {"VERSION": "1.0.0 && curl evil"},
        {"VERSION": "$(id)"},
        {"PACKAGE": "lodash`id`"},
        {"PACKAGE": "Lodash"},
        {"DIRECTORY": "../outside"},
        {"DIRECTORY": "/etc"},
        {"DIRECTORY": "a/../../b"},
        {"ECOSYSTEM": "maven"},
    ],
)
def test_bad_inputs_stop_the_workflow(change: dict[str, str]) -> None:
    assert _check({**GOOD, **change}) != 0


def _embedded_python(step_name: str) -> str:
    run = next(s["run"] for s in STEPS if s.get("name") == step_name)
    match = re.search(r"python3 - <<'PY'\n(.*?)\n\s*PY\n", run, re.DOTALL)
    assert match is not None
    return re.sub(r"(?m)^ {0,10}", "", match.group(1))


def test_exact_pin_in_pyproject_moves_to_the_new_version(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\ndependencies = ["requests==2.25.1", "black[d] == 22.3.0"]\n'
        '[dependency-groups]\ndev = ["pytest>=8.3"]\n',
        encoding="utf-8",
    )
    code = _embedded_python("Update with uv")
    subprocess.run(  # noqa: S603 - our interpreter, code from our own template
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env={**os.environ, "PACKAGE": "Black", "VERSION": "26.10.1"},
        check=True,
        timeout=30,
    )
    text = (tmp_path / "pyproject.toml").read_text(encoding="utf-8")
    assert '"black[d]==26.10.1"' in text
    assert '"requests==2.25.1"' in text
    assert '"pytest>=8.3"' in text
