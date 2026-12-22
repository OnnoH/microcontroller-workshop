"""The Renovate configuration of this repository, as tests.

ONN-25 wrote renovate.json but could not wire its checks into CI: the only
test entrypoint is `pytest .github/tests`, and that directory was the board's
alone. Since AgenticOS Plan 22 §12 QA merges .github/ too, so the checks live
here now, where the workflow already finds them, and ci/renovate_contract.py
is gone.

  ONN-25  AC-1  renovate.json sits at the repository root and holds the
                configuration the board agreed on.
  ONN-25  AC-2  renovate-config-validator accepts it (ONN-627 AC-6: the same
                command in all seven OnnoH repositories).
  ONN-627 AC-1  a package rule puts every GitHub Actions update in one pull
                request, majors included.
  ONN-627 AC-2  Renovate opens pull requests on a weekly schedule, read in
                Europe/Amsterdam; a security update does not wait for it.
  ONN-627 AC-3  the Dependency Dashboard is off, so Renovate files no issue.
  ONN-627 AC-4  automerge appears nowhere: the ruleset on main wants QA's
                approval, so Renovate could never merge anything itself.

The AC-2 tests come in a pair: one validates the configuration in the tree,
one a configuration with a planted mistake, so a validator that passes
everything cannot make the criterion look satisfied. Without npx they skip
rather than pass.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

# The configuration ONN-25 asks for as ONN-627 rewrote it, as the issues write
# it. The duplication is the point: the expected value lives in the test.
EXPECTED = {
    "$schema": "https://docs.renovatebot.com/renovate-schema.json",
    "extends": ["config:recommended"],
    "timezone": "Europe/Amsterdam",
    "schedule": ["before 6am on monday"],
    "dependencyDashboard": False,
    "vulnerabilityAlerts": {
        "description": "A security update does not wait for the weekly window.",
        "schedule": ["at any time"],
    },
    "packageRules": [
        {
            "description": (
                "Every GitHub Actions update in one pull request, majors included."
            ),
            "matchManagers": ["github-actions"],
            "groupName": "github-actions",
            "separateMajorMinor": False,
        }
    ],
}

# The first call fetches the renovate package from the registry.
VALIDATOR_TIMEOUT = 900


@pytest.fixture(scope="module")
def config(root: Path) -> dict:
    return json.loads((root / "renovate.json").read_text(encoding="utf-8"))


def run_validator(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["npx", "--yes", "--package", "renovate", "renovate-config-validator", *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd,
        timeout=VALIDATOR_TIMEOUT,
    )


# --------------------------------------------------------------------------
# ONN-25 AC-1: renovate.json at the root, as specified
# --------------------------------------------------------------------------


def test_ac1_config_is_at_the_repository_root(root: Path):
    assert (root / "renovate.json").is_file(), (
        "ONN-25 AC-1: no renovate.json at the root of the repository"
    )


def test_ac1_config_matches_the_specified_config(config: dict):
    assert config == EXPECTED


# --------------------------------------------------------------------------
# ONN-627 AC-1: every GitHub Actions update in one pull request
# --------------------------------------------------------------------------


def actions_group_rules(config: dict) -> list[dict]:
    return [
        rule
        for rule in config.get("packageRules", [])
        if rule.get("matchManagers") == ["github-actions"]
    ]


def test_ac1_one_rule_groups_the_github_actions_updates(config: dict):
    rules = actions_group_rules(config)
    assert len(rules) == 1, (
        "ONN-627 AC-1: expected exactly one rule for the github-actions manager"
    )
    assert rules[0].get("groupName"), (
        "ONN-627 AC-1: the rule needs a groupName, or every update gets its own PR"
    )


def test_ac1_majors_are_in_the_same_pull_request(config: dict):
    rule = actions_group_rules(config)[0]
    assert rule.get("separateMajorMinor") is False, (
        "ONN-627 AC-1: without separateMajorMinor false a major splits off "
        "into a pull request of its own"
    )


# --------------------------------------------------------------------------
# ONN-627 AC-2: once a week, security updates at any time
# --------------------------------------------------------------------------


def test_ac2_renovate_opens_pull_requests_on_a_schedule(config: dict):
    assert config.get("schedule"), "ONN-627 AC-2: no schedule, so PRs come at any time"
    assert config.get("timezone") == "Europe/Amsterdam", (
        "ONN-627 AC-2: the window is read in the board's timezone"
    )


def test_ac2_security_updates_do_not_wait_for_the_window(config: dict):
    assert config.get("vulnerabilityAlerts", {}).get("schedule") == ["at any time"], (
        "ONN-627 AC-2: a vulnerability fix may not wait for monday"
    )


# --------------------------------------------------------------------------
# ONN-627 AC-3 and AC-4: no dashboard issue, no automerge
# --------------------------------------------------------------------------


def test_ac3_the_dependency_dashboard_is_off(config: dict):
    assert config.get("dependencyDashboard") is False, (
        "ONN-627 AC-3: Renovate would keep a Dependency Dashboard issue open"
    )


def test_ac4_nothing_automerges(root: Path):
    # Read as text: the rule is gone, not set to false, so even the word may
    # not be in the file.
    text = (root / "renovate.json").read_text(encoding="utf-8")
    assert "automerge" not in text.lower(), (
        "ONN-627 AC-4: the ruleset on main wants QA's approval, so automerge "
        "never worked; the rule is removed, not disabled"
    )


# --------------------------------------------------------------------------
# ONN-25 AC-2 / ONN-627 AC-6: the config validator exits 0
# --------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("npx") is None, reason="no npx")
def test_ac2_validator_accepts_the_config(root: Path):
    result = run_validator("renovate.json", cwd=root)
    assert result.returncode == 0, (
        "ONN-25 AC-2: the validator rejected renovate.json:\n"
        f"{result.stdout}{result.stderr}"
    )


@pytest.mark.skipif(shutil.which("npx") is None, reason="no npx")
def test_ac2_validator_rejects_a_config_with_a_mistake(tmp_path: Path):
    """A validator that passes anything would make AC-2 meaningless."""
    broken = {"extends": ["config:recommended"], "packageRules": [{"grupName": "x"}]}
    (tmp_path / "renovate.json").write_text(json.dumps(broken), encoding="utf-8")
    result = run_validator("renovate.json", cwd=tmp_path)
    assert result.returncode != 0, "ONN-25 AC-2: the validator passed a misspelled option"
