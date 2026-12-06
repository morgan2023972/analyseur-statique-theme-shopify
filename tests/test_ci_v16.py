"""Critères V1.6 : S (workflow CI, partie locale), U1 (pyproject), V1 (.claude/settings.json)."""
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "verifier.yml"


def _workflow():
    assert WORKFLOW.is_file(), "workflow .github/workflows/verifier.yml absent"
    return WORKFLOW.read_text(encoding="utf-8")


def test_S_workflow_appelle_le_verificateur():
    t = _workflow()
    assert "python scripts/verifier.py" in t
    assert "ubuntu-latest" in t


def test_S_workflow_checkout_historique_complet():
    assert re.search(r"fetch-depth:\s*0\b", _workflow())


def test_S_workflow_python_3_11():
    assert re.search(r"python-version:\s*[\"']?3\.11[\"']?\s*$", _workflow(), re.M)


def test_S_workflow_installe_pytest_et_xdist():
    t = _workflow()
    assert re.search(r"pip install[^\n]*\bpytest\b", t)
    assert "pytest-xdist" in t


def test_S_workflow_declencheurs_push_et_pull_request():
    t = _workflow()
    assert re.search(r"^\s*push\s*:", t, re.M)
    assert re.search(r"^\s*pull_request\s*:", t, re.M)


def test_S_workflow_lance_tout_sans_exclusion():
    t = _workflow()
    assert "--rapide" not in t and "--sans-reseau" not in t


def test_U1_xdist_en_dependance_de_dev_uniquement():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["dependencies"] == []  # l'outil reste en bibliothèque standard
    dev = data["project"]["optional-dependencies"]["dev"]
    assert any(d.startswith("pytest-xdist") for d in dev)
    assert any(d.split("=")[0].split(">")[0].strip() == "pytest" for d in dev)


def test_V1_settings_modele_et_permissions():
    s = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert s["model"] == "opusplan"
    allow = s["permissions"]["allow"]
    assert "WebSearch" in allow and "WebFetch" in allow
    deny = s["permissions"]["deny"]
    assert "Bash(git commit --no-verify:*)" in deny
    assert "Bash(git commit -n:*)" in deny
