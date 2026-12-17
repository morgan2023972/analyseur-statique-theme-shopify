"""Critères d'acceptation V1.1 (D, E, F3, G)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


# ---------- D : vraies signatures Hotjar et Clarity ----------

OFFICIELS = [
    ("a3_hj", "Hotjar", "static.hotjar.com"),
    ("a3_clarity", "Clarity", "clarity.ms/tag"),
]


@pytest.mark.parametrize("name,tracker,signature", OFFICIELS)
def test_D1_D2_snippet_officiel_une_trouvaille(run, fx, name, tracker, signature):
    res = run(fx(name), "--json")
    assert res.code == 1
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == tracker
    assert f[0]["url_ou_signature"] == signature
    assert f[0]["statut"] == "non_conditionne"


@pytest.mark.parametrize("name,tracker,signature", [
    ("d3_hotjar_consent", "Hotjar", "static.hotjar.com"),
    ("d3_clarity_consent", "Clarity", "clarity.ms/tag"),
])
def test_D3_consentement_avant_snippet(run, fx, name, tracker, signature):
    res = run(fx(name), "--json")
    assert res.code == 0, res.stdout
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == tracker
    assert f[0]["url_ou_signature"] == signature
    assert f[0]["statut"] == "conditionne"


def test_D4_domaine_dans_commentaire_html(run, fx):
    res = run(fx("d4_comment_domain"), "--json")
    assert res.code == 0
    assert res.json()["trouvailles"] == []


# ---------- E : bout en bout sur Dawn figé ----------

def test_E1_dawn_v16_2_0(run, fx):
    root = fx("e1_dawn")
    assert "v16.2.0" in (root / "SOURCE.txt").read_text(encoding="utf-8")
    res = run(root, "--json")
    d = res.json()
    # V2.10 : les 8 vidéos de Dawn (4 iframes, 4 filtres external_video_tag), toutes en « clic pour lire » ; V2.2 : apps_actives toujours présente ; V2.6 : apps_blocs toujours présente
    assert {k: v for k, v in d.items() if k != "trouvailles"} == {"non_analyses": [], "apps_actives": [], "apps_blocs": [], "code_sortie": 0}
    assert sorted((t["fichier"], t["ligne"], t["traceur"], t["statut"], t["condition"]) for t in d["trouvailles"]) == [
        ("sections/collage.liquid", 189, "YouTube", "conditionne", "clic_pour_lire"),
        ("sections/collage.liquid", 197, "Vimeo", "conditionne", "clic_pour_lire"),
        ("sections/video.liquid", 91, "YouTube", "conditionne", "clic_pour_lire"),
        ("sections/video.liquid", 99, "Vimeo", "conditionne", "clic_pour_lire"),
        ("snippets/product-media.liquid", 81, "Vidéo externe (YouTube ou Vimeo)", "conditionne", "clic_pour_lire"),
        ("snippets/product-media.liquid", 87, "Vidéo externe (YouTube ou Vimeo)", "conditionne", "clic_pour_lire"),
        ("snippets/product-thumbnail.liquid", 133, "Vidéo externe (YouTube ou Vimeo)", "conditionne", "clic_pour_lire"),
        ("snippets/product-thumbnail.liquid", 135, "Vidéo externe (YouTube ou Vimeo)", "conditionne", "clic_pour_lire"),
    ]
    assert res.code == 0
    res = run(root)
    assert res.code == 0
    assert res.out.count("[conditionné (clic pour lire)]") == 8
    assert "8 script(s) tiers, 0 non conditionné(s), 0 fichier(s) non analysé(s)" in res.out


# ---------- F3 : échec global en --json ----------

@pytest.mark.parametrize("case", ["c1", "c2", "c3"])
def test_F3_echec_global_json(run, fx, tmp_path, case):
    path = {"c1": tmp_path / "nope", "c2": fx("c2_no_theme_liquid"), "c3": fx("c3_no_liquid")}[case]
    res = run(path, "--json")
    assert res.code == 2
    data = json.loads(res.stdout)  # stdout seul doit être un JSON valide
    assert data["trouvailles"] == []
    assert isinstance(data["erreur"], str) and data["erreur"]
    assert data["code_sortie"] == 2


# ---------- G : installation ----------

@pytest.mark.reseau
def test_G1_pip_install_dans_venv_neuf(fx, tmp_path):
    import shutil
    src = tmp_path / "projet"
    src.mkdir()
    shutil.copy(ROOT / "pyproject.toml", src)
    shutil.copy(ROOT / "README.md", src)
    shutil.copytree(ROOT / "src", src / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    venv = tmp_path / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    bindir = venv / ("Scripts" if os.name == "nt" else "bin")
    pip = subprocess.run([str(bindir / "python"), "-m", "pip", "install", str(src)],
                         capture_output=True, text=True)
    assert pip.returncode == 0, pip.stdout + pip.stderr  # échec explicite, pas de skip
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONUTF8"] = "1"
    exe = bindir / ("shopify-consent.exe" if os.name == "nt" else "shopify-consent")
    res = subprocess.run([str(exe), str(fx("a1_gtag_src"))], capture_output=True, text=True,
                         encoding="utf-8", env=env, cwd=str(tmp_path))
    assert res.returncode == 1, res.stdout + res.stderr
    assert "GA4" in res.stdout
