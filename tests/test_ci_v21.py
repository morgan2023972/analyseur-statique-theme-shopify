"""Critères V2.1 : CA1-CA4 (étape finale « bilan » de factory.yml : workflow statique + script du workflow exécuté),
CB4 (outil de lecture, skill et prompt), CC1 (trace de l'agent en artefact, secrets masqués), CE1 (versions des actions),
R1 (test de la vraie page hors du check requis), README et CLAUDE.md."""
import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
SKILL = ROOT / ".claude" / "skills" / "ajouter-traceur" / "SKILL.md"
LIRE = "Bash(python scripts/lire_page.py:*)"


def lire(chemin):
    f = chemin if isinstance(chemin, Path) else WF / chemin
    assert f.is_file(), f"{f.relative_to(ROOT)} absent"
    return f.read_bytes().decode("utf-8")


def section(texte, titre):
    assert f"\n## {titre}\n" in texte, f"section « {titre} » absente"
    return texte.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def etapes():
    return re.split(r"\n(?=      - )", lire("factory.yml"))[1:]


def etape_nommee(debut):
    trouvees = [e for e in etapes() if e.startswith(f"      - name: {debut}")]
    assert len(trouvees) == 1, (debut, len(trouvees))
    return trouvees[0]


def index_etape(morceau):
    trouvees = [i for i, e in enumerate(etapes()) if morceau in e]
    assert len(trouvees) == 1, (morceau, len(trouvees))
    return trouvees[0]


def prompt_factory():
    return lire("factory.yml").split("prompt: |", 1)[1].split("claude_args:", 1)[0]


def script_de(etape):
    assert etape.count("<<'PY'") == 1
    lignes = etape.split("<<'PY'\n", 1)[1].split("\n")
    corps = []
    for l in lignes:
        if l.strip() == "PY":
            break
        corps.append(l)
    else:
        raise AssertionError("fin du heredoc PY absente")
    return textwrap.dedent("\n".join(corps) + "\n")


# ---------- CA1-CA4 : l'étape finale, partie statique ----------

def test_CA_horodatage_du_run_pris_avant_l_agent():
    e = etape_nommee("Début du run")
    assert "DEBUT_RUN=" in e and '"$GITHUB_ENV"' in e and "date -u" in e
    assert index_etape("Début du run") < index_etape("anthropics/claude-code-action")


def test_CA_bilan_est_la_derniere_etape_et_toujours_execute():
    dernier = etapes()[-1]
    assert dernier.startswith("      - name: Bilan")
    assert re.search(r"^        if: always\(\)\s*$", dernier, re.M)


def test_CA_bilan_lit_ses_valeurs_dans_l_environnement():
    e = etape_nommee("Bilan")
    for attendu in ("GH_TOKEN: ${{ github.token }}", "REPO: ${{ github.repository }}",
                    "OWNER: ${{ github.repository_owner }}", "ISSUE: ${{ github.event.issue.number }}",
                    "RUN_URL: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}"):
        assert attendu in e, attendu
    run = e.split("        run:", 1)[1]
    assert "${{" not in run  # rien d'interpolé dans le script shell
    assert "secrets." not in e


def test_CA_bilan_lit_evenements_commentaires_et_prs_par_l_api():
    run = etape_nommee("Bilan").split("        run:", 1)[1]
    assert run.count("gh api --paginate") == 3
    assert 'repos/$REPO/issues/$ISSUE/events' in run
    assert 'repos/$REPO/issues/$ISSUE/comments' in run
    assert 'repos/$REPO/pulls?state=all&head=$OWNER:factory/issue-$ISSUE' in run
    assert re.search(r"python3 -I - .*<<'PY'", run)


def test_CA3_bilan_commente_pose_bloque_et_met_le_job_en_rouge():
    run = etape_nommee("Bilan").split("        run:", 1)[1]
    assert "fin sans résultat" in run and "$RUN_URL" in run
    i_comment = run.index("gh issue comment")
    i_label = run.index("--add-label bloqué")
    i_exit = run.rindex("exit 1")
    assert i_comment < i_label < i_exit
    assert "gh pr merge" not in run


# ---------- CA1-CA4 : le script du bilan est exécuté ----------

AVANT = "2026-12-09T09:00:00Z"
AVANT2 = "2026-12-09T09:30:00Z"
T_LABEL = "2026-12-10T10:00:00Z"
DEBUT = "2026-12-10T10:00:40Z"
APRES = "2026-12-10T10:05:00Z"
APRES2 = "2026-12-10T10:06:00Z"
APRES3 = "2026-12-10T10:07:00Z"
F = ("labeled", "factory", T_LABEL)
CLAUDE = "claude[bot]"
PR_OK = ("factory/issue-6", "o/r", APRES, "12")


def bilan(tmp_path, evenements, commentaires, prs, debut=DEBUT, issue="6", repo="o/r"):
    chemins = []
    for nom, lignes in (("evenements", evenements), ("commentaires", commentaires), ("prs", prs)):
        f = tmp_path / f"{nom}.tsv"
        f.write_bytes("".join("\t".join(l) + "\n" for l in lignes).encode("utf-8"))
        chemins.append(str(f))
    env = {k: v for k, v in os.environ.items() if k not in ("ISSUE", "REPO", "DEBUT_RUN")}
    env.update(ISSUE=issue, REPO=repo)
    if debut is not None:
        env["DEBUT_RUN"] = debut
    r = subprocess.run([sys.executable, "-I", "-", *chemins], input=script_de(etape_nommee("Bilan")).encode("utf-8"),
                       env=env, capture_output=True, timeout=60)
    return r.returncode, r.stdout.decode("utf-8").replace("\r\n", "\n"), r.stderr.decode("utf-8", "replace")


VERTS = {
    "CA1_pr_du_run": ([F], [], [PR_OK]),
    "CA1_depot_en_casse_differente": ([F], [], [("factory/issue-6", "O/R", APRES, "12")]),
    "CA1_ancienne_pr_et_pr_du_run": ([F], [], [("factory/issue-6", "o/r", AVANT, "3"), PR_OK]),
    "CA1_autres_labels_ignores": ([("labeled", "bug", AVANT), F, ("labeled", "enhancement", APRES)], [], [PR_OK]),
    "CA1_label_repose": ([("labeled", "factory", AVANT), ("labeled", "bloqué", AVANT2), F], [(CLAUDE, AVANT2)], [PR_OK]),
    "CA2_bloque_et_commentaire": ([F, ("labeled", "bloqué", APRES)], [(CLAUDE, APRES2)], []),
    "CA2_commentaire_puis_bloque": ([F, ("labeled", "bloqué", APRES2)], [(CLAUDE, APRES)], []),
    "CA2_autres_commentaires_ignores": ([F, ("labeled", "bloqué", APRES)],
                                        [("morgan2023972", APRES), (CLAUDE, APRES2)], []),
    "CA2_bloque_retire_puis_repose": ([F, ("labeled", "bloqué", APRES), ("unlabeled", "bloqué", APRES2),
                                       ("labeled", "bloqué", APRES3)], [(CLAUDE, APRES)], []),
}


@pytest.mark.parametrize("cas", list(VERTS))
def test_CA1_CA2_run_avec_resultat_est_vert(tmp_path, cas):
    code, out, err = bilan(tmp_path, *VERTS[cas])
    assert code == 0, (out, err)


RESULTAT_ABSENT = {
    "CA3_rien": ([F], [], []),
    "CA4_bloque_et_commentaire_anterieurs": ([("labeled", "bloqué", AVANT), F], [(CLAUDE, AVANT2)], []),
    "CA4_bloque_ancien_commentaire_recent": ([("labeled", "bloqué", AVANT), F], [(CLAUDE, APRES)], []),
    "CA4_bloque_recent_commentaire_ancien": ([F, ("labeled", "bloqué", APRES)], [(CLAUDE, AVANT)], []),
    "CA4_bloque_sans_commentaire": ([F, ("labeled", "bloqué", APRES)], [], []),
    "CA4_commentaire_sans_bloque": ([F], [(CLAUDE, APRES)], []),
    "CA4_commentaire_d_un_autre_auteur": ([F, ("labeled", "bloqué", APRES)],
                                          [("morgan2023972", APRES2), ("github-actions[bot]", APRES2)], []),
    "CA4_bloque_retire": ([F, ("labeled", "bloqué", APRES), ("unlabeled", "bloqué", APRES2)], [(CLAUDE, APRES)], []),
    "CA4_run_precedent": ([("labeled", "factory", AVANT), ("labeled", "bloqué", AVANT2), F], [(CLAUDE, AVANT2)], []),
    "CA4_pr_d_une_autre_branche": ([F], [], [("factory/issue-7", "o/r", APRES, "12")]),
    "CA4_pr_d_un_prefixe_de_numero": ([F], [], [("factory/issue-66", "o/r", APRES, "12")]),
    "CA4_pr_d_un_fork": ([F], [], [("factory/issue-6", "autre/r", APRES, "12")]),
    "CA4_pr_sans_depot": ([F], [], [("factory/issue-6", "", APRES, "12")]),
    "CA4_pr_anterieure_au_label": ([F], [], [("factory/issue-6", "o/r", AVANT, "3")]),
}


@pytest.mark.parametrize("cas", list(RESULTAT_ABSENT))
def test_CA3_CA4_run_sans_resultat_sort_en_code_3_avec_la_raison(tmp_path, cas):
    code, out, err = bilan(tmp_path, *RESULTAT_ABSENT[cas])
    assert code == 3, (out, err)
    assert out.strip()  # la raison, reprise dans le commentaire de l'issue


def test_CA_donnees_inexploitables_ne_donnent_jamais_vert(tmp_path):
    assert bilan(tmp_path, [F], [], [PR_OK], debut=None)[0] not in (0, 3)
    assert bilan(tmp_path, [], [], [PR_OK])[0] != 0  # aucun label factory
    assert bilan(tmp_path, [("labeled", "factory", "2026-12-10T11:00:00Z")], [], [PR_OK])[0] != 0  # label postérieur au run
    assert bilan(tmp_path, [F], [], [PR_OK], debut="pas une date")[0] != 0
    f = tmp_path / "e.tsv"
    f.write_bytes(b"labeled\tfactory\n")  # colonne manquante
    r = subprocess.run([sys.executable, "-I", "-", str(f), str(f), str(f)],
                       input=script_de(etape_nommee("Bilan")).encode("utf-8"),
                       env={**os.environ, "ISSUE": "6", "REPO": "o/r", "DEBUT_RUN": DEBUT}, capture_output=True, timeout=60)
    assert r.returncode != 0


# ---------- CC1 : trace de l'agent ----------

def test_CC1_l_etape_de_l_agent_a_un_identifiant():
    e = etapes()[index_etape("anthropics/claude-code-action")]
    assert re.search(r"^        id: claude\s*$", e, re.M)


def test_CC1_trace_masquee_puis_artefact_de_7_jours_puis_bilan():
    trace = etape_nommee("Trace de l'agent")
    assert re.search(r"^        if: always\(\)\s*$", trace, re.M)
    assert "steps.claude.outputs.execution_file" in trace and "claude-execution-output.json" in trace
    assert "CLAUDE_CODE_OAUTH_TOKEN: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}" in trace  # pour masquer sa valeur
    up = etapes()[index_etape("actions/upload-artifact")]
    assert re.search(r"uses:\s*actions/upload-artifact@v\d+", up)
    assert re.search(r"^        if: always\(\)\s*$", up, re.M)
    assert re.search(r"retention-days:\s*7\s*$", up, re.M)
    assert "trace" in up.split("path:", 1)[1].splitlines()[0]
    assert index_etape("anthropics/claude-code-action") < index_etape("Trace de l'agent") \
        < index_etape("actions/upload-artifact") < index_etape("Bilan") == len(etapes()) - 1


def test_CC1_le_secret_n_est_donne_a_aucune_autre_etape():
    t = lire("factory.yml")
    assert t.count("secrets.CLAUDE_CODE_OAUTH_TOKEN") == 2  # l'agent, puis le masquage de la trace
    assert "secrets." not in etape_nommee("Bilan")


SECRETS = [
    "ghp_" + "a1B2c3D4e5F6g7H8i9J0" * 2,
    "ghs_" + "Z9y8X7w6V5u4T3s2R1q0" * 2,
    "github_pat_11ABCDEFG0" + "x" * 40,
    "sk-ant-oat01-" + "Ab1-_" * 12,
    "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2lnbmF0dXJlc2lnbmF0dXJl",
    "Bearer abcDEF0123456789abcDEF0123456789",
    "valeur-secrete-sans-motif-connu-42",
]


def masquer(tmp_path, contenu, env_secret="valeur-secrete-sans-motif-connu-42", source=True):
    src = tmp_path / "entree.json"
    dst = tmp_path / "trace" / "trace-agent.json"
    dst.parent.mkdir()
    if source:
        src.write_bytes(contenu.encode("utf-8"))
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_OAUTH_TOKEN", "GH_TOKEN")}
    env.update(CLAUDE_CODE_OAUTH_TOKEN=env_secret, GH_TOKEN="ghs_" + "Q" * 36)
    r = subprocess.run([sys.executable, "-I", "-", str(src), str(dst)],
                       input=script_de(etape_nommee("Trace de l'agent")).encode("utf-8"),
                       env=env, capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    return dst.read_bytes().decode("utf-8")


@pytest.mark.parametrize("secret", SECRETS)
def test_CC1_les_secrets_sont_masques_dans_la_trace(tmp_path, secret):
    brut = '{"type":"result","note":"texte normal éè"}\n{"cmd":"gh api -H \\"Authorization: %s\\""}\n' % secret
    sortie = masquer(tmp_path, brut)
    assert secret not in sortie
    assert secret.split(" ")[-1] not in sortie
    assert '{"type":"result","note":"texte normal éè"}' in sortie  # le reste est intact
    assert "***" in sortie


def test_CC1_valeur_vide_du_secret_ne_masque_rien(tmp_path):
    brut = '{"type":"result","note":"texte normal"}\n'
    assert masquer(tmp_path, brut, env_secret="") == brut


def test_CC1_la_valeur_exacte_du_jeton_est_masquee_aussi_en_milieu_de_mot(tmp_path):
    sortie = masquer(tmp_path, "avantvaleur-secrete-sans-motif-connu-42apres\n")
    assert "valeur-secrete" not in sortie


def test_CC1_trace_absente_est_signalee(tmp_path):
    assert "trace absente" in masquer(tmp_path, "", source=False)


# ---------- CE1 : versions des actions ----------

def test_CE1_checkout_v5_et_setup_python_v6_partout():
    versions = {"checkout": "v5", "setup-python": "v6"}
    for f in sorted(WF.glob("*.yml")):
        for m in re.finditer(r"uses:\s*actions/(checkout|setup-python)@(\S+)", lire(f)):
            assert m.group(2) == versions[m.group(1)], (f.name, m.group(0))
    for nom in ("factory.yml", "verifier.yml", "scenarios.yml"):
        t = lire(nom)
        assert "actions/checkout@v5" in t and "actions/setup-python@v6" in t, nom


# ---------- CB4 : l'agent lit avec lire_page.py ----------

REGLES_DE_LECTURE = ("python scripts/lire_page.py", "WebFetch ne sert qu'à chercher", "--chaine-json", "décode",
                     "telle quelle", "page essayée", "code 2")


def test_CB4_outil_autorise_a_l_agent_et_dans_les_reglages():
    t = lire("factory.yml")
    allowed = t.split("--allowedTools", 1)[1].split("--disallowedTools", 1)[0]
    assert allowed.count(LIRE) == 1
    assert set(re.findall(r"Bash\(python[^)]*\)", allowed)) == {"Bash(python -m pytest:*)", LIRE}
    assert "WebFetch" in allowed
    s = json.loads(lire(ROOT / ".claude" / "settings.json"))
    assert LIRE in s["permissions"]["allow"]
    assert "Edit(scripts/**)" in t.split("--disallowedTools", 1)[1]  # l'agent ne modifie pas l'outil


def test_CB4_le_prompt_impose_la_lecture_par_l_outil():
    p = prompt_factory()
    for attendu in REGLES_DE_LECTURE:
        assert attendu in p, attendu
    assert "en silence" in p


def test_CB4_le_skill_impose_la_lecture_par_l_outil():
    s = lire(SKILL)
    etape1 = s.split("## 1.", 1)[1].split("## 2.", 1)[0]
    for attendu in REGLES_DE_LECTURE:
        assert attendu in etape1, attendu
    assert "Lire la page avec WebFetch" not in s


# ---------- R1 : le test de la vraie page n'est pas dans le check requis ----------

def test_R1_workflow_reseau_externe_separe_et_non_requis():
    t = lire("reseau-externe.yml")
    assert re.search(r"^name: reseau-externe\s*$", t, re.M)
    assert re.search(r"^  push:\n    branches: \[master\]\s*$", t, re.M)
    assert "workflow_dispatch:" in t and "schedule:" in t and "cron:" in t
    assert not re.search(r"^  pull_request", t, re.M)
    assert re.search(r"^permissions:\n  contents: read\s*$", t, re.M)
    assert 'RESEAU_EXTERNE: "1"' in t and "-m reseau_externe" in t
    assert "secrets." not in t
    assert re.search(r"^  reseau-externe:\s*$", t, re.M)


def test_R1_verifier_ne_lance_pas_la_vraie_page():
    for nom in ("verifier.yml", "scenarios.yml"):
        t = lire(nom)
        assert "RESEAU_EXTERNE" not in t and "reseau_externe" not in t, nom


# ---------- README et CLAUDE.md ----------

def test_V21_readme_usine_bilan_trace_et_lecture():
    s = section(lire(ROOT / "README.md"), "Usine (issue → PR)")
    for attendu in ("étape finale", "fin sans résultat", "bloqué", "lire_page.py", "--chaine-json",
                    "7 jours", "publique", "masqués"):
        assert attendu in s, attendu


def test_V21_readme_limites_connues():
    s = section(lire(ROOT / "README.md"), "Limites connues")
    for attendu in ("lire_page", "JavaScript", "masquage", "claude[bot]"):
        assert attendu in s, attendu


def test_V21_readme_ci_reseau_externe_non_requis():
    s = section(lire(ROOT / "README.md"), "Tests")
    assert "reseau-externe" in s and "RESEAU_EXTERNE" in s and "non requis" in s


def test_V21_claude_md_agent_lit_avec_lire_page():
    s = lire(ROOT / "CLAUDE.md").split("## Agent dans la CI (usine)", 1)[1]
    for attendu in ("scripts/lire_page.py", "WebFetch", "fin sans résultat", "page essayée"):
        assert attendu in s, attendu
