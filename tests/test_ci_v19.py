"""Critères V1.9 (partie statique) : AC1 (déclencheurs), AC2 (CI de PR), AC3 (agent restreint),
AB1/AB2 (déclenchement de l'usine), ajouts de validation : branche factory/issue-<n>, secret scénarios isolé."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
PR_MASTER = re.compile(r"^  pull_request:\n    branches: \[master\]\s*$", re.M)
PUSH_MASTER = re.compile(r"^  push:\n    branches: \[master\]\s*$", re.M)


def lire(nom):
    f = WF / nom
    assert f.is_file(), f".github/workflows/{nom} absent"
    return f.read_bytes().decode("utf-8")


def etapes(t):
    """Les étapes d'un job (entrées « - » à 6 espaces)."""
    return re.split(r"\n(?=      - )", t)


def etape(t, morceau):
    trouvees = [e for e in etapes(t) if morceau in e]
    assert len(trouvees) == 1, (morceau, len(trouvees))
    return trouvees[0]


# ---------- AC1 : déclencheurs ----------

def test_AC1_verifier_et_scenarios_sur_pull_request_vers_master():
    for nom in ("verifier.yml", "scenarios.yml"):
        t = lire(nom)
        assert PR_MASTER.search(t), nom
        assert PUSH_MASTER.search(t), nom  # pas de double exécution push + PR sur les branches factory/


def test_AC1_jetons_en_lecture_seule_par_defaut():
    for nom in ("verifier.yml", "scenarios.yml"):
        assert re.search(r"^permissions:\n  contents: read\s*$", lire(nom), re.M), nom


# ---------- AC2 : verifier.py réutilisé, contrôleur pris sur la base ----------

def test_AC2_verifier_yml_checkout_du_head_de_la_pr_historique_complet():
    t = lire("verifier.yml")
    assert "ref: ${{ github.event.pull_request.head.sha || github.sha }}" in t
    assert re.search(r"fetch-depth:\s*0\b", t)


def test_AC2_verifier_yml_la_pr_ne_choisit_pas_son_controleur():
    t = lire("verifier.yml")
    e = etape(t, "--pr")
    assert "github.event_name == 'pull_request'" in e
    assert re.search(r"git show \S*scripts/verifier\.py", e)  # verifier.py lu dans la base
    assert "github.event.pull_request.base.sha" in e
    assert "python scripts/verifier.py" not in e  # jamais le verifier.py de la PR
    assert "--rapide" not in t and "--sans-reseau" not in t


def test_AC2_verifier_yml_le_push_garde_le_verifier_complet():
    t = lire("verifier.yml")
    e = etape(t, "python scripts/verifier.py")
    assert "github.event_name != 'pull_request'" in e
    assert "--pr" not in e


# ---------- ajout 2 : le secret des scénarios ne sert qu'à cloner ----------

def test_scenarios_yml_secret_seulement_pour_le_clonage():
    t = lire("scenarios.yml")
    assert t.count("secrets.") == 1
    assert t.count("env:") == 1  # ni env de workflow, ni env de job, ni env d'une autre étape
    clone = etape(t, "--cloner")
    assert "SCENARIOS_TOKEN: ${{ secrets.SCENARIOS_TOKEN }}" in clone
    for e in etapes(t):
        if e is not clone:
            assert "SCENARIOS_TOKEN" not in e and "secrets." not in e


def test_scenarios_yml_checkout_sans_identifiants_persistants():
    t = lire("scenarios.yml")
    assert re.search(r"persist-credentials:\s*false\b", etape(t, "actions/checkout"))
    assert re.search(r"fetch-depth:\s*0\b", etape(t, "actions/checkout"))


def test_scenarios_yml_aucun_code_de_la_pr_avant_le_clonage():
    t = lire("scenarios.yml")
    assert t.index("--cloner") < t.index("pip install .")  # pip install exécute du code de la PR
    # le script qui reçoit le secret vient de la base, pas de la PR
    iso = etape(t, "git checkout ${{ github.event.pull_request.base.sha }} -- scripts")
    assert "github.event_name == 'pull_request'" in iso
    assert "rm -rf scripts" in iso
    assert t.index("rm -rf scripts") < t.index("--cloner")


def test_scenarios_yml_l_etape_qui_execute_le_code_de_la_pr_n_a_aucun_secret():
    t = lire("scenarios.yml")
    run = etape(t, 'scripts/scenarios.py "$RUNNER_TEMP/sc"')
    assert "--cloner" not in run
    assert "env:" not in run and "secrets." not in run and "SCENARIOS_TOKEN" not in run


# ---------- usine : AB1 / AB2 (déclenchement) ----------

def test_AB_factory_declenchee_par_le_label_pose_sur_une_issue():
    t = lire("factory.yml")
    assert re.search(r"^on:\n  issues:\n    types: \[labeled\]\s*$", t, re.M)
    assert "pull_request_target" not in t and "issue_comment" not in t


def test_AB2_factory_exige_le_label_factory_et_l_auteur():
    t = lire("factory.yml")
    m = re.search(r"^    if:(.*?)^    \S", t, re.M | re.S)
    assert m, "condition « if: » du job absente"
    cond = m.group(1)
    assert "github.event.label.name == 'factory'" in cond
    assert "github.event.issue.user.login == 'morgan2023972'" in cond
    assert "github.event.issue.state == 'open'" in cond
    assert " && " in cond and " || " not in cond


def test_AB1_factory_utilise_l_action_et_le_secret():
    t = lire("factory.yml")
    assert re.search(r"uses:\s*anthropics/claude-code-action@v1\b", t)
    assert "claude_code_oauth_token: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}" in t
    assert "label_trigger: factory" in t
    assert re.search(r"concurrency:", t) and re.search(r"timeout-minutes:\s*\d+", t)
    assert re.search(r"python scripts/installer_hook\.py", t)  # le hook tourne aussi dans la CI de l'usine


def test_AB1_factory_prompt_pr_closes_et_regles_du_depot():
    t = lire("factory.yml")
    for attendu in ("Closes #${{ github.event.issue.number }}", "CLAUDE.md", "ajouter-traceur", "gh pr create",
                    "tests:", "feat:"):
        assert attendu in t, attendu


def test_AB3_factory_prompt_echec_commentaire_label_bloque_sans_pr():
    t = lire("factory.yml")
    assert "gh issue comment" in t and "gh issue edit" in t
    assert "bloqué" in t
    assert "aucune PR" in t


# ---------- ajout 1 : branche factory/issue-<n>, jamais master ----------

BRANCHE = "factory/issue-${{ github.event.issue.number }}"


def test_branche_factory_dans_le_prompt():
    t = lire("factory.yml")
    assert BRANCHE in t
    assert "jamais sur master" in t


def test_branche_factory_seul_push_autorise_est_exact():
    t = lire("factory.yml")
    assert f"Bash(git push origin {BRANCHE})" in t  # commande exacte : pas de refspec supplémentaire possible
    assert "Bash(git push:*)" not in t and "Bash(git push *" not in t
    allowed = t.split("--allowedTools", 1)[1].split("--disallowedTools", 1)[0]
    assert allowed.count("git push") == 1
    assert "master" not in allowed and "main" not in allowed


def test_branche_factory_refuse_force_et_master():
    t = lire("factory.yml")
    refuse = t.split("--disallowedTools", 1)[1]
    assert "Bash(git push --force:*)" in refuse and "Bash(git push -f:*)" in refuse
    assert "Bash(git push origin master:*)" in refuse and "Bash(git push origin HEAD:master:*)" in refuse


# ---------- AC3 : l'agent ne peut pas modifier .github/workflows/ ----------

def test_AC3_permissions_minimales_sans_workflows():
    t = lire("factory.yml")
    bloc = re.search(r"^    permissions:\n((?:      .*\n)+)", t, re.M)
    assert bloc, "bloc permissions du job absent"
    perms = dict(l.strip().split(": ") for l in bloc.group(1).splitlines())
    assert perms == {"contents": "write", "issues": "write", "pull-requests": "write", "id-token": "write"}
    assert not re.search(r"^\s*workflows\s*:", t, re.M)
    assert "additional_permissions" not in t and "actions: write" not in t
    assert "github_token:" not in t  # jeton de l'app Claude (OIDC), pas un jeton fourni


def test_AC3_outils_restreints_dans_le_workflow():
    t = lire("factory.yml")
    assert "--permission-mode default" in t  # liste d'outils stricte
    assert "--allowedTools" in t and "--disallowedTools" in t
    refuse = t.split("--disallowedTools", 1)[1]
    for chemin in (".github/**", "scripts/**", ".claude/**"):
        assert f"Edit({chemin})" in refuse and f"Write({chemin})" in refuse, chemin
    assert "Bash(git commit --no-verify:*)" in refuse and "Bash(git commit -n:*)" in refuse
    allowed = t.split("--allowedTools", 1)[1].split("--disallowedTools", 1)[0]
    assert "Bash(*)" not in allowed and "Bash(:*)" not in allowed
    for interdit in ("Bash(rm", "Bash(sed", "Bash(cp", "Bash(mv", "Bash(python:*)", "Bash(bash", "Bash(sh"):
        assert interdit not in allowed, interdit
