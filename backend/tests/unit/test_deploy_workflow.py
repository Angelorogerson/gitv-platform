"""Rules for the release and deploy workflows (AP-7.4, SEC-15, 12 Abschnitt CI)."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOWS = Path(__file__).parents[3] / ".github" / "workflows"
SHA = re.compile(r"^[\w.-]+/[\w.-]+(/[\w.-]+)*@[0-9a-f]{40}$")
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}")


def _load(name: str) -> dict[str, Any]:
    data: dict[Any, Any] = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    data["on"] = data.pop(True, data.get("on"))  # YAML 1.1 reads the key "on" as True
    return data


ALL = sorted(p.name for p in WORKFLOWS.glob("*.yml"))


@pytest.mark.parametrize("name", ALL)
def test_every_action_is_pinned_by_commit(name: str) -> None:
    for job in _load(name)["jobs"].values():
        for step in job.get("steps", []):
            if "uses" in step:
                assert SHA.match(step["uses"]), f"{name}: {step['uses']} is not pinned"


@pytest.mark.parametrize("name", ALL)
def test_no_expression_inside_shell_code(name: str) -> None:
    """Values reach the shell only through env (script injection, SEC-15)."""
    for job in _load(name)["jobs"].values():
        for step in job.get("steps", []):
            assert "${{" not in step.get("run", ""), f"{name}: expression in run: {step}"


def test_deploy_trigger_and_rights() -> None:
    deploy = _load("deploy.yml")
    assert deploy["on"] == {"push": {"tags": ["v*"]}}
    assert deploy["permissions"] == {}
    jobs = deploy["jobs"]
    assert jobs["image"]["permissions"] == {"contents": "read", "packages": "write"}
    assert jobs["release"]["permissions"] == {"contents": "write"}
    assert jobs["deploy"]["permissions"] == {"contents": "read"}
    assert jobs["deploy"]["environment"]["name"] == "production"  # approval before deploy
    assert DIGEST.search(deploy["env"]["TRIVY"])


def test_deploy_order_scan_before_push_and_rollback_on_failure() -> None:
    steps = [
        s.get("name", s.get("uses", "")) for s in _load("deploy.yml")["jobs"]["image"]["steps"]
    ]
    assert steps.index("Trivy (critical findings stop the release)") < steps.index("Push to GHCR")
    deploy = _load("deploy.yml")["jobs"]["deploy"]["steps"]
    names = [s.get("name") for s in deploy]
    assert names.index("Migrate (owner role; the app itself runs as gitv_app)") < names.index(
        "Deploy the scanned image"
    )
    assert names[-2:] == ["Smoke test", "Roll back to the previous release"]
    assert deploy[-1]["if"] == "failure()"
    trivy = next(
        s for s in _load("deploy.yml")["jobs"]["image"]["steps"] if "Trivy" in s.get("name", "")
    )
    assert "--exit-code 1" in trivy["run"] and "--severity CRITICAL" in trivy["run"]
