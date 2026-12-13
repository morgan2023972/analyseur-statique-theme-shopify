"""Critères V2.3.1 : fin fiable de l'agent d'usine.

FA (branche créée par le workflow), FB (consignes de commande), FC (refus visibles dans le log).
Les blocs run: des étapes sont extraits de factory.yml et exécutés sous le shell de GitHub
(bash --noprofile --norc -eo pipefail) avec de faux git, gh et python3 en tête du PATH, qui notent leurs appels.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FACTORY = ROOT / ".github" / "workflows" / "factory.yml"
SKILL = ROOT / ".claude" / "skills" / "ajouter-traceur" / "SKILL.md"
NOM_BRANCHE = "Créer la branche de l'usine"
BRANCHE = "factory/issue-${{ github.event.issue.number }}"
PUSH = f"Bash(git push origin {BRANCHE})"
MERGE = f"Bash(gh pr merge --auto --rebase {BRANCHE})"
RUN_URL = "https://github.com/o/r/actions/runs/42"

FAUX_GIT = r'''
import json
import os
import sys

args = sys.argv[1:]
with open(os.environ["FAUX_JOURNAL"], "ab") as f:
    f.write((json.dumps({"outil": "git", "argv": args}, ensure_ascii=False) + "\n").encode("utf-8"))
if args[:1] == ["ls-remote"]:
    etat = os.environ.get("FAUX_LS_REMOTE", "absente")
    if etat == "existe":
        sys.stdout.write("0123456789abcdef0123456789abcdef01234567\trefs/heads/factory/issue-6\n")
        sys.exit(0)
    sys.exit(2 if etat == "absente" else 128)
sys.exit(0)
'''

FAUX_GH = r'''
import json
import os
import sys

args = sys.argv[1:]
entree = {"outil": "gh", "argv": args}
if "--body-file" in args:
    with open(args[args.index("--body-file") + 1], "rb") as f:
        entree["corps"] = f.read().decode("utf-8")
elif "--body" in args:
    entree["corps"] = args[args.index("--body") + 1]
with open(os.environ["FAUX_JOURNAL"], "ab") as f:
    f.write((json.dumps(entree, ensure_ascii=False) + "\n").encode("utf-8"))
sys.exit(0)
'''


# ---------- outils de test ----------

def lire(chemin):
    return Path(chemin).read_bytes().decode("utf-8")


def etapes():
    return re.split(r"\n(?=      - )", lire(FACTORY))[1:]


def etape_nommee(debut):
    trouvees = [e for e in etapes() if e.startswith(f"      - name: {debut}")]
    assert len(trouvees) == 1, (debut, len(trouvees))
    return trouvees[0]


def index_etape(morceau):
    trouvees = [i for i, e in enumerate(etapes()) if morceau in e]
    assert len(trouvees) == 1, (morceau, len(trouvees))
    return trouvees[0]


def bloc_run(etape):
    assert etape.count("        run: |\n") == 1
    return textwrap.dedent(etape.split("        run: |\n", 1)[1])


def autorises():
    return lire(FACTORY).split("--allowedTools", 1)[1].split("--disallowedTools", 1)[0]


def refuses():
    return lire(FACTORY).split("--disallowedTools", 1)[1]


def prompt_factory():
    return lire(FACTORY).split("prompt: |", 1)[1].split("claude_args:", 1)[0]


def section_usine_claude_md():
    t = lire(ROOT / "CLAUDE.md")
    assert "## Agent dans la CI (usine)" in t
    return t.split("## Agent dans la CI (usine)", 1)[1].split("\n## ", 1)[0]


def section(t, titre):
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def trouver_bash():
    if os.name == "nt":
        r = subprocess.run(["git", "--exec-path"], capture_output=True, text=True)
        # <Git>/mingw64/libexec/git-core -> <Git>/usr/bin/bash.exe (pas le bash de WSL de System32)
        racine = Path(r.stdout.strip()).parents[2]
        bash = racine / "usr" / "bin" / "bash.exe"
        if not bash.is_file():
            pytest.fail(f"bash de Git introuvable : {bash}")
        return str(bash), str(bash.parent)
    bash = shutil.which("bash")
    if bash is None:
        pytest.fail("bash introuvable")
    return bash, None


def executer_bloc(tmp_path, run, env_sup):
    """Exécute un bloc run: sous le shell de GitHub ; renvoie (code, sortie, appels, contenu de GITHUB_ENV)."""
    temp = tmp_path / "runner_temp"
    binaires = tmp_path / "bin"
    for d in (temp, binaires):
        d.mkdir()
    (binaires / "faux_git.py").write_bytes(FAUX_GIT.encode("utf-8"))
    (binaires / "faux_gh.py").write_bytes(FAUX_GH.encode("utf-8"))
    py = Path(sys.executable).as_posix()
    for nom, cible in (("git", f'"{py}" "{(binaires / "faux_git.py").as_posix()}" "$@"'),
                       ("gh", f'"{py}" "{(binaires / "faux_gh.py").as_posix()}" "$@"'),
                       ("python3", f'"{py}" "$@"')):
        f = binaires / nom
        f.write_bytes(f"#!/bin/sh\nexec {cible}\n".encode("utf-8"))
        f.chmod(0o755)
    script = tmp_path / "etape.sh"
    script.write_bytes(run.encode("utf-8"))
    journal = tmp_path / "journal.jsonl"
    github_env = tmp_path / "github_env"
    github_env.write_bytes(b"")

    bash, outils = trouver_bash()
    chemins = [str(binaires)] + ([outils] if outils else []) + [os.environ.get("PATH", "")]
    retirer = ("FAUX_LS_REMOTE", "USINE_DEJA_SIGNALE", "DEBUT_RUN", "EXECUTION_FILE", "CLAUDE_CODE_OAUTH_TOKEN",
               "GH_TOKEN", "GITHUB_ENV")
    env = {k: v for k, v in os.environ.items() if k not in retirer}
    env.update(PATH=os.pathsep.join(chemins), RUNNER_TEMP=temp.as_posix(), GITHUB_ENV=github_env.as_posix(),
               GH_TOKEN="jeton-factice", REPO="o/r", OWNER="o", ISSUE="6", RUN_URL=RUN_URL,
               FAUX_JOURNAL=journal.as_posix())
    env.update(env_sup)
    r = subprocess.run([bash, "--noprofile", "--norc", "-eo", "pipefail", script.as_posix()],
                       env=env, cwd=str(tmp_path), capture_output=True, timeout=120)
    sortie = (r.stdout + r.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
    appels = []
    if journal.is_file():
        appels = [json.loads(l) for l in journal.read_bytes().decode("utf-8").splitlines() if l.strip()]
    return r.returncode, sortie, appels, github_env.read_bytes().decode("utf-8")


def appels_de(appels, outil):
    return [a for a in appels if a["outil"] == outil]


def creations(appels):
    return [a["argv"] for a in appels_de(appels, "git")
            if a["argv"][:1] in (["checkout"], ["switch"]) and "factory/issue-6" in a["argv"]]


def executer_branche(tmp_path, ls_remote):
    return executer_bloc(tmp_path, bloc_run(etape_nommee(NOM_BRANCHE)), {"FAUX_LS_REMOTE": ls_remote})


# ---------- FA1 : la branche est créée par le workflow ----------

def test_FA1_creation_de_la_branche_depuis_master_a_jour(tmp_path):
    code, sortie, appels, github_env = executer_branche(tmp_path, "absente")
    assert code == 0, sortie
    git = [a["argv"] for a in appels_de(appels, "git")]
    cree = creations(appels)
    assert len(cree) == 1, git
    assert "origin/master" in cree[0], cree  # depuis master, jamais depuis une branche distante restante
    fetch = [i for i, a in enumerate(git) if a[:1] == ["fetch"] and "origin" in a and "master" in a]
    assert fetch and fetch[0] < git.index(cree[0]), git  # master récupéré à jour avant la création
    assert appels_de(appels, "gh") == []
    assert "USINE_DEJA_SIGNALE" not in github_env


def test_FA1_etape_avant_l_agent_sans_shell_ni_interpolation_ni_secret():
    e = etape_nommee(NOM_BRANCHE)
    assert index_etape(NOM_BRANCHE) < index_etape("anthropics/claude-code-action")
    assert "shell:" not in e
    assert "${{" not in bloc_run(e)
    assert "secrets." not in e


def test_FA1_allowlist_sans_checkout_ni_switch_push_et_fusion_exacts_inchanges():
    allowed = autorises()
    assert "git checkout" not in allowed and "git switch" not in allowed
    assert PUSH in allowed and allowed.count("git push") == 1
    assert MERGE in allowed and allowed.count("gh pr merge") == 1


# ---------- FA2 : checkout et switch refusés à l'agent ----------

def test_FA2_checkout_et_switch_refuses():
    refuse = refuses()
    assert "Bash(git checkout:*)" in refuse and "Bash(git switch:*)" in refuse


# ---------- FA3 : branche déjà présente sur origin ----------

def test_FA3_branche_existante_commente_bloque_et_rouge(tmp_path):
    code, sortie, appels, github_env = executer_branche(tmp_path, "existe")
    assert code != 0, sortie
    assert creations(appels) == []
    gh = appels_de(appels, "gh")
    commentaires = [a for a in gh if a["argv"][:3] == ["issue", "comment", "6"]]
    editions = [a for a in gh if a["argv"][:3] == ["issue", "edit", "6"]]
    assert len(commentaires) == 1 and len(editions) == 1, gh
    c, e = commentaires[0], editions[0]
    assert c["argv"][c["argv"].index("--repo") + 1] == "o/r"
    assert "branche déjà existante" in c["corps"]
    assert e["argv"][e["argv"].index("--repo") + 1] == "o/r"
    assert e["argv"][e["argv"].index("--add-label") + 1] == "bloqué"
    assert re.search(r"^USINE_DEJA_SIGNALE=1$", github_env, re.M), github_env


def test_FA3_ls_remote_en_erreur_rouge_sans_creation_ni_commentaire(tmp_path):
    code, sortie, appels, _ = executer_branche(tmp_path, "erreur")
    assert code != 0, sortie
    assert creations(appels) == []
    assert appels_de(appels, "gh") == []  # le Bilan commentera seul


def test_FA3_le_bilan_ne_commente_pas_une_seconde_fois(tmp_path):
    env = {"USINE_DEJA_SIGNALE": "1", "DEBUT_RUN": "2026-12-10T10:00:40Z"}
    code, sortie, appels, _ = executer_bloc(tmp_path, bloc_run(etape_nommee("Bilan")), env)
    assert code != 0, sortie
    noms = [" ".join(a["argv"][:2]) for a in appels_de(appels, "gh")]
    assert "issue comment" not in noms and "issue edit" not in noms, noms


# ---------- FB : consignes de l'agent ----------

def consignes():
    return {"prompt": prompt_factory(), "skill": lire(SKILL), "CLAUDE.md": section_usine_claude_md()}


FB1 = ("une seule commande par appel Bash", "`|`", "`;`", "`&&`", "boucle", "variable", "en entier", "grep", "head")
FB2 = ("Write", "heredoc", "générateur")
FB3 = ("commande refusée", "bloqué", "simple texte")


@pytest.mark.parametrize("ou", ["prompt", "skill", "CLAUDE.md"])
@pytest.mark.parametrize("critere,attendus", [("FB1", FB1), ("FB2", FB2), ("FB3", FB3)])
def test_FB_consignes_presentes(ou, critere, attendus):
    t = consignes()[ou]
    manquants = [a for a in attendus if a not in t]
    assert not manquants, (critere, ou, manquants)


@pytest.mark.parametrize("ou", ["prompt", "skill", "CLAUDE.md"])
def test_FB3_branche_creee_par_le_workflow(ou):
    t = consignes()[ou]
    assert "créée par le workflow" in t
    assert "crée `factory/issue-" not in t
    assert "git checkout" not in t and "git switch" not in t


# ---------- FC : refus visibles dans le log ----------

SECRET_ENV = "valeur-secrete-sans-motif-connu-42"
SECRET_GH = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" * 2


def executer_trace(tmp_path, contenu):
    """contenu : objet Python (écrit en JSON), bytes bruts, ou None (fichier absent)."""
    src = tmp_path / "execution.json"
    if contenu is not None:
        src.write_bytes(contenu if isinstance(contenu, bytes) else json.dumps(contenu, ensure_ascii=False).encode("utf-8"))
    env = {"EXECUTION_FILE": src.as_posix(), "CLAUDE_CODE_OAUTH_TOKEN": SECRET_ENV}
    return executer_bloc(tmp_path, bloc_run(etape_nommee("Trace de l'agent")), env)


def execution(refus, resultat="fin"):
    return [
        {"type": "system", "subtype": "init"},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "travail"}]}},
        {"type": "result", "subtype": "success", "permission_denials": refus, "result": resultat},
    ]


def refus_bash(commande, n):
    return {"tool_name": "Bash", "tool_use_id": f"toolu_{n}", "tool_input": {"command": commande}}


CMD1 = "for u in a b; do python scripts/lire_page.py $u; done"
CMD2 = "git checkout -q -b factory/issue-6"


def test_FC1_deux_refus_et_le_dernier_message_tronque(tmp_path):
    code, sortie, _, _ = executer_trace(tmp_path, execution([refus_bash(CMD1, 1), refus_bash(CMD2, 2)],
                                                            "a" * 1500 + "AU-DELA"))
    assert code == 0, sortie
    assert "refus : 2" in sortie
    assert CMD1 in sortie and CMD2 in sortie
    assert "a" * 1500 in sortie
    assert "AU-DELA" not in sortie


def test_FC1_secrets_masques_dans_le_log(tmp_path):
    contenu = execution([refus_bash(f"gh api -H 'Authorization: token {SECRET_GH}' x", 1)],
                        f"debut-du-message {SECRET_ENV} fin-du-message")
    code, sortie, _, _ = executer_trace(tmp_path, contenu)
    assert code == 0, sortie
    assert "refus : 1" in sortie
    assert SECRET_GH not in sortie and SECRET_ENV not in sortie
    assert "debut-du-message" in sortie and "gh api" in sortie


def lignes_neutralisees(sortie, marque):
    lignes = sortie.split("\n")
    debuts = [i for i, l in enumerate(lignes) if l.startswith("::stop-commands::")]
    assert len(debuts) == 1, sortie
    i = debuts[0]
    jeton = lignes[i][len("::stop-commands::"):]
    assert len(jeton) >= 16, jeton
    assert lignes.count(f"::{jeton}::") == 1, sortie
    j = lignes.index(f"::{jeton}::")
    porteuses = [k for k, l in enumerate(lignes) if marque in l]
    assert porteuses, sortie
    assert all(i < k < j for k in porteuses), (i, j, porteuses)
    return lignes, porteuses


def test_FC1_commande_de_workflow_dans_un_refus_neutralisee(tmp_path):
    code, sortie, _, _ = executer_trace(tmp_path, execution([refus_bash("::error::injection-commande", 1)]))
    assert code == 0, sortie
    lignes_neutralisees(sortie, "::error::injection-commande")


def test_FC1_commande_de_workflow_dans_le_dernier_message_neutralisee(tmp_path):
    resultat = "Je suis bloqué.\n::error::injection-resultat\nfin"
    code, sortie, _, _ = executer_trace(tmp_path, execution([], resultat))
    assert code == 0, sortie
    lignes, porteuses = lignes_neutralisees(sortie, "::error::injection-resultat")
    assert any(lignes[k].startswith("::error::injection-resultat") for k in porteuses)  # la ligne telle quelle


def test_FC2_aucun_refus(tmp_path):
    code, sortie, _, _ = executer_trace(tmp_path, execution([], "PR ouverte"))
    assert code == 0, sortie
    assert "refus : 0" in sortie
    assert "PR ouverte" in sortie


@pytest.mark.parametrize("contenu", [None, b"{pas du json", b""], ids=["absent", "illisible", "vide"])
def test_FC3_trace_absente_etape_verte_et_bilan_execute(tmp_path, contenu):
    code, sortie, _, _ = executer_trace(tmp_path, contenu)
    assert code == 0, sortie
    assert "trace absente" in sortie
    for nom in ("Trace de l'agent", "Bilan"):
        assert re.search(r"^        if: always\(\)\s*$", etape_nommee(nom), re.M), nom
    assert "continue-on-error" not in lire(FACTORY)
    assert index_etape("Trace de l'agent") < index_etape("Bilan")


# ---------- README et CLAUDE.md (verts au commit feat) ----------

def test_V231_readme_usine():
    usine = section(lire(ROOT / "README.md"), "Usine (issue → PR)")
    for attendu in ("créée par le workflow", "branche déjà existante", "refus", "une seule commande"):
        assert attendu in usine, attendu


def test_V231_readme_limites_connues():
    limites = section(lire(ROOT / "README.md"), "Limites connues")
    for attendu in ("une seule commande", "1 500", "stop-commands"):
        assert attendu in limites, attendu


def test_V231_claude_md_usine():
    s = section_usine_claude_md()
    for attendu in ("créée par le workflow", "Write", "commande refusée", "une seule commande"):
        assert attendu in s, attendu
