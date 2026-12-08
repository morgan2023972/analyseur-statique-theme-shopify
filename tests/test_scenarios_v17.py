"""Critères d'acceptation V1.7, partie W : scénarios cachés (testés contre un faux dépôt dans tests/fixtures/w_scenarios/).

Le faux dépôt ne contient que des scénarios inventés pour ces tests. Les vrais scénarios vivent dans un dépôt privé
qui n'est jamais lu ici.
"""
import base64
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.scenarios

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
FAUX = FIXTURES / "w_scenarios"
SCRIPT = ROOT / "scripts" / "scenarios.py"
WORKFLOW = ROOT / ".github" / "workflows" / "scenarios.yml"
URL_DEPOT = "https://github.com/morgan2023972/analyseur-scenarios-caches-.git"


def lancer(*args, env_extra=None, retirer=()):
    """Lance scripts/scenarios.py ; stdout/stderr lus en octets, décodés en UTF-8."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    for k in retirer:
        env.pop(k, None)
    env.update(env_extra or {})
    proc = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                          capture_output=True, env=env, cwd=str(ROOT))
    assert b"\r" not in proc.stdout + proc.stderr, "fins de ligne CRLF"
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")


# --- W1 --------------------------------------------------------------------------------------

def test_W1_scenarios_conformes_ok_et_code_0():
    code, out, err = lancer(FAUX / "ok")
    assert code == 0, (out, err)
    assert out.split("\n") == ["alpha OK", "beta OK", "gamma OK", ""]  # ordre trié, un seul message par scénario
    assert err == ""


# --- W2 --------------------------------------------------------------------------------------

def test_W2_echec_affiche_le_nom_seul_et_code_1():
    code, out, err = lancer(FAUX / "echec")
    assert code == 1, (out, err)
    assert out.split("\n") == ["deux ÉCHEC", "trois ÉCHEC", "un OK", ""]
    # ni valeur attendue, ni valeur obtenue, nulle part
    for interdit in ("Hotjar", "Meta Pixel", "non_conditionne", "layout", "fbq", "code_sortie", "attendu", "obtenu"):
        assert interdit not in out + err, interdit


# --- W3 --------------------------------------------------------------------------------------

@pytest.mark.parametrize("cas, message", [
    ("vide", "aucun scénario"),
    ("sans_attendu", "s1 : attendu.json manquant"),
    ("attendu_invalide", "s1 : attendu.json invalide"),
    ("attendu_schema_invalide", "s1 : attendu.json invalide"),
    ("attendu_cle_inconnue", "s1 : attendu.json invalide"),
    ("priorite_2", "b : attendu.json invalide"),
])
def test_W3_cas_en_erreur_code_2_et_message(cas, message):
    code, out, err = lancer(FAUX / cas)
    assert code == 2, (out, err)
    assert message in out + err
    assert " OK" not in (out + err).replace("b : attendu", "")  # jamais vert : aucune ligne « OK » trompeuse sur le fautif
    for interdit in ("Hotjar", "non_conditionne", "fbq"):
        assert interdit not in out + err


def test_W3_depot_sans_dossier_scenarios(tmp_path):
    code, out, err = lancer(tmp_path)
    assert code == 2, (out, err)
    assert "aucun scénario" in out + err


def test_W3_depot_inaccessible(tmp_path):
    code, out, err = lancer(tmp_path / "absent")
    assert code == 2, (out, err)
    assert "dépôt de scénarios inaccessible" in out + err


def test_W3_secret_absent_pour_le_clonage(tmp_path):
    code, out, err = lancer("--cloner", URL_DEPOT, tmp_path / "sc", retirer=("SCENARIOS_TOKEN",))
    assert code == 2, (out, err)
    assert "secret SCENARIOS_TOKEN absent" in out + err
    code, out, err = lancer("--cloner", URL_DEPOT, tmp_path / "sc", env_extra={"SCENARIOS_TOKEN": ""})
    assert code == 2 and "secret SCENARIOS_TOKEN absent" in out + err, (out, err)


@pytest.mark.lent
def test_W3_clonage_impossible_depot_inaccessible(tmp_path):
    url = (tmp_path / "n-existe-pas").as_uri()
    code, out, err = lancer("--cloner", url, tmp_path / "sc", env_extra={"SCENARIOS_TOKEN": "sekret-123"})
    assert code == 2, (out, err)
    assert "dépôt de scénarios inaccessible" in out + err
    assert "sekret-123" not in out + err
    assert base64.b64encode(b"x-access-token:sekret-123").decode() not in out + err


@pytest.mark.lent
def test_W3_clonage_puis_analyse_d_un_faux_depot(tmp_path):
    depot = tmp_path / "depot"
    subprocess.run(["git", "init", "-q", str(depot)], check=True)
    for src in (FAUX / "ok").rglob("*"):
        if src.is_file():
            dst = depot / src.relative_to(FAUX / "ok")
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
    git = ["git", "-C", str(depot), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "faux dépôt"], check=True)
    dest = tmp_path / "sc"
    code, out, err = lancer("--cloner", depot.as_uri(), dest, env_extra={"SCENARIOS_TOKEN": "sekret-123"})
    assert code == 0, (out, err)
    assert "sekret-123" not in out + err
    code, out, err = lancer(dest)
    assert code == 0, (out, err)
    assert out.split("\n") == ["alpha OK", "beta OK", "gamma OK", ""]


def _module_scenarios():
    spec = importlib.util.spec_from_file_location("scenarios_v17", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_R1_clonage_sans_invite_et_jeton_hors_ligne_de_commande(monkeypatch, tmp_path):
    appels = []

    def faux_run(args, *a, **kw):
        appels.append((list(args), kw.get("env") or {}))
        return subprocess.CompletedProcess(args, 0, b"", b"")

    mod = _module_scenarios()
    monkeypatch.setenv("SCENARIOS_TOKEN", "sekret-123")
    monkeypatch.setattr(mod.subprocess, "run", faux_run)
    assert mod.main(["--cloner", URL_DEPOT, str(tmp_path / "sc")]) == 0
    assert len(appels) == 1, appels
    args, env = appels[0]
    assert "clone" in args and URL_DEPOT in args
    assert not any("sekret-123" in a for a in args)  # jamais dans la ligne de commande
    attendu = "Authorization: Basic " + base64.b64encode(b"x-access-token:sekret-123").decode()
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert env["GIT_CONFIG_COUNT"] == "1"
    assert env["GIT_CONFIG_KEY_0"] == "http.extraHeader"
    assert env["GIT_CONFIG_VALUE_0"] == attendu


# --- workflow -------------------------------------------------------------------------------

def _workflow():
    assert WORKFLOW.is_file(), "workflow .github/workflows/scenarios.yml absent"
    return WORKFLOW.read_bytes().decode("utf-8")


def test_W1_workflow_job_scenarios_caches():
    t = _workflow()
    assert re.search(r"^  scenarios-caches\s*:", t, re.M)
    assert "ubuntu-latest" in t
    assert re.search(r"^\s*push\s*:", t, re.M) and re.search(r"^\s*pull_request\s*:", t, re.M)
    assert re.search(r"python-version:\s*[\"']?3\.11[\"']?\s*$", t, re.M)
    assert "pip install ." in t
    assert "SCENARIOS_TOKEN: ${{ secrets.SCENARIOS_TOKEN }}" in t
    assert URL_DEPOT in t
    assert "scripts/scenarios.py --cloner" in t
    assert len(re.findall(r"scripts/scenarios\.py", t)) == 2  # clonage puis exécution


def test_W2_workflow_obligatoire_jamais_vert_par_complaisance():
    t = _workflow()
    for interdit in ("continue-on-error", "|| true", "if: always()", "|| exit 0"):
        assert interdit not in t, interdit


# --- W4 ---------------------------------------------------------------------------------------

DENY_ATTENDUS = (
    "Bash(git clone *analyseur-scenarios-caches*)",
    "Bash(gh repo clone *analyseur-scenarios-caches*)",
    "Bash(gh api *analyseur-scenarios-caches*)",
    "Bash(gh repo view *analyseur-scenarios-caches*)",
    "Bash(*analyseur-scenarios-caches*)",
    "WebFetch(*analyseur-scenarios-caches*)",
    "Read(**/analyseur-scenarios-caches*/**)",
    "Grep(*analyseur-scenarios-caches*)",
    "Glob(*analyseur-scenarios-caches*)",
)


def test_W4_settings_interdit_de_cloner_ou_lire_le_depot_cache():
    s = json.loads((ROOT / ".claude" / "settings.json").read_bytes().decode("utf-8"))
    deny = s["permissions"]["deny"]
    for regle in DENY_ATTENDUS:
        assert regle in deny, regle
    # les règles V1 sont conservées
    assert "Bash(git commit --no-verify:*)" in deny and "Bash(git commit -n:*)" in deny
    assert s["model"] == "opusplan"


def test_W4_aucun_contenu_de_scenario_dans_le_depot():
    assert SCRIPT.is_file(), "scripts/scenarios.py absent"
    interdits = []
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith((".git/", "tests/fixtures/", ".venv/", "node_modules/")) or rel == ".git":
            continue
        if "__pycache__" in rel or ".pytest_cache" in rel or ".egg-info" in rel:
            continue
        if (p.is_dir() and p.name == "scenarios") or p.name == "attendu.json":
            interdits.append(rel)
    assert interdits == []
    # seul le faux dépôt de test existe, sous tests/fixtures/w_scenarios/
    for p in FIXTURES.rglob("attendu.json"):
        assert p.relative_to(FIXTURES).parts[0] == "w_scenarios", p


def test_W4_script_recoit_le_chemin_en_argument():
    t = SCRIPT.read_bytes().decode("utf-8")
    assert "analyseur-scenarios-caches" not in t  # aucun chemin ni nom de dépôt en dur


def _section(titre):
    t = (ROOT / "README.md").read_bytes().decode("utf-8")
    assert f"\n## {titre}\n" in t, f"section « {titre} » absente du README"
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def test_W4_readme_documente_la_limite_interdiction_pas_barriere():
    s = _section("Scénarios cachés")
    assert "interdiction" in s
    assert "pas une barrière technique" in s
    assert ".claude/settings.json" in s


def test_B2_readme_documente_le_format_d_attendu_json():
    s = _section("Scénarios cachés")
    assert "attendu.json" in s
    assert "code_sortie" in s and "trouvailles" in s
    assert "chemin relatif à la racine du thème" in s
    assert "`/`" in s  # séparateur
    assert "`conditionne`" in s and "`non_conditionne`" in s  # liste fermée des statuts
    assert "multi-ensemble" in s
    assert "--json" in s  # les trouvailles conditionnées y figurent
    assert "SCENARIOS_TOKEN" in s
    assert "scenarios-caches" in s
