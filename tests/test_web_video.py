"""Vidéo du rapport client : données video-v1 tirées du même calcul que la version client (VA2), lancement de
`scanner-boutique video` en arrière-plan, rangement à côté des exports, échecs dits et sans trace (VC).

Aucun test ne fabrique de vraie vidéo : le scanner est remplacé par un petit programme qui note ce qu'il reçoit.
"""
import hashlib
import json
import sys
import time

import pytest

from test_web_rapport_client import requete, rive_claire, service, visite
from test_web_v27 import DEBUT, FIXTURES, ROOT, get, req, txt  # noqa: F401
from test_web_v28 import annoter, base, page_technique, post_form, trouvaille
from test_web_v40 import demarrer, octets, scan
from test_web_v41 import META, prospect, refus_respecte, rien_avant, sans_bandeau, theme_seul

CONTRAT = FIXTURES / "contrat-video-v1"
EMPREINTES = {
    "CONTRAT.md": "ce37ccd1a06baa1405bd1004ea89ad13b8510b89d42c48ce9b3d2ac019af2279",
    "encore-contactes.json": "b546a0cbf1745e16bbf0ce05538f01d5a624209fb1a07f18f71059d0c9659186",
    "nominal.json": "8a7f6d674e4ced9f8e62763bf76c7ee04e7026f9acbddba19d20309c1b8b3046",
    "page-absente.json": "fe3390142557e0725bfd08d585e0f13d641cfecead39ca9fdb36491b1b819bd7",
    "rien-trouve.json": "795c09dfbfea4b1baf5f8082dd12ad4d10b2633c44fe7e969be8a0735fba6b2e",
    "theme-seul.json": "7d06b0b2c998c6bc02d71c3f26bed5de748b7ab75b00e82566522bc8d5d32492",
}
NOM_VIDEO = f"video-{DEBUT.strftime('%Y-%m-%d_%H%M%S')}.mp4"

FAUX = r'''
import json, os, sys, time
from pathlib import Path
ici = Path(__file__).resolve().parent
ordre = json.loads((ici / "ordre.json").read_text(encoding="utf-8"))
argv = sys.argv[1:]
donnees = json.loads(Path(argv[1]).read_bytes().decode("utf-8"))
with open(ici / "appels.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": argv, "donnees": donnees, "mdp": os.environ.get("SCANNER_MOT_DE_PASSE")}) + "\n")
fin = time.monotonic() + 30
while ordre.get("attendre") and not (ici / "feu-vert").exists() and time.monotonic() < fin:
    time.sleep(0.02)
sys.stderr.buffer.write(ordre.get("stderr", "").encode("utf-8"))
if ordre.get("ecrire", True):
    Path(argv[2]).write_bytes(b"FAUSSE VIDEO")
sys.exit(ordre.get("code", 0))
'''


class Faux:
    def __init__(self, dossier):
        self.dossier = dossier
        dossier.mkdir()
        (dossier / "faux.py").write_text(FAUX, encoding="utf-8")
        self.commande = [sys.executable, str(dossier / "faux.py")]
        self.ordonner()

    def ordonner(self, **ordre):
        (self.dossier / "ordre.json").write_text(json.dumps(ordre), encoding="utf-8")

    def feu_vert(self):
        (self.dossier / "feu-vert").write_text("", encoding="utf-8")

    @property
    def appels(self):
        f = self.dossier / "appels.jsonl"
        return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []


@pytest.fixture
def faux(tmp_path):
    f = Faux(tmp_path / "faux")
    yield f
    f.feu_vert()


@pytest.fixture
def s(tmp_path, faux):
    serveur, fil = demarrer(tmp_path, faux.commande)
    yield serveur
    faux.feu_vert()
    serveur.srv.shutdown()
    serveur.srv.server_close()
    fil.join(10)


def fin(s, d):
    """Page de la vidéo une fois la fabrication terminée."""
    limite = time.monotonic() + 40
    while time.monotonic() < limite:
        r = get(s, base(d) + "/video")
        if "Vidéo en cours" not in r.lisible:
            return r
        time.sleep(0.02)
    raise AssertionError("la fabrication ne se termine pas")


def creer(s, d):
    r = post_form(s, d, "video")
    assert r.status == 303, r.lisible
    return fin(s, d)


def donnees(s, d, faux):
    creer(s, d)
    return faux.appels[-1]["donnees"]


def travaux(s):
    return [p.name for p in s.donnees.iterdir() if p.name.startswith(".")]


# ---------- contrat et données (VA2) ----------

def test_contrat_empreintes_identiques_dans_les_deux_depots():
    assert {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in CONTRAT.iterdir()} == EMPREINTES


def test_VA2_boutique_de_la_maquette_donnees_du_contrat(s, faux):
    attendu = json.loads((CONTRAT / "nominal.json").read_bytes())
    recu = donnees(s, rive_claire(s), faux)
    assert set(recu) == set(attendu)
    assert [o["nom"] for o in recu["avant"]] == ["Pixel Meta", "Pixel TikTok", "Google Analytics 4", "Klaviyo"]
    assert all(set(o) == {"nom", "description"} and o["description"] for o in recu["avant"])
    assert recu["apres_refus"] == {"reviennent": ["Pixel Meta", "Google Analytics 4"], "contactes": 0, "services": 1}
    for cle in ("schema", "verifications", "pages", "autres_a_corriger", "a_confirmer", "bandeau_a_confirmer",
                "a_identifier"):
        assert recu[cle] == attendu[cle], cle
    assert recu["fictif"] is False and recu["boutique"] == "exemple.fr"
    assert recu["date"].endswith(" 2026") and "décembre" in recu["date"]


def test_VA2_les_plus_prioritaires_d_abord_faux_positifs_et_exemptes_absents(s, faux):
    d = rive_claire(s)
    annoter(s, d, "Meta Pixel", priorite="basse", note_interne="NOTE SECRÈTE")
    annoter(s, d, "TikTok", verdict="faux_positif")
    annoter(s, d, "Klaviyo", verdict="exempte")
    recu = donnees(s, d, faux)
    assert [o["nom"] for o in recu["avant"]] == ["Google Analytics 4", "Pixel Meta"]
    assert recu["apres_refus"]["reviennent"] == ["Google Analytics 4", "Pixel Meta"]
    texte = json.dumps(recu, ensure_ascii=False)
    assert "NOTE" not in texte and "TikTok" not in texte and "Klaviyo" not in texte


def test_encore_contacte_sans_cookie(s, faux):
    recu = donnees(s, prospect(s, refus_respecte(["bat.bing.com"])), faux)
    assert recu["apres_refus"] == {"reviennent": [], "contactes": 1, "services": 0}
    assert recu["verifications"] == {"theme": "non_fait", "avant": "fait", "refus": "fait"}


def test_page_absente_nommee(s, faux):
    d = rien_avant()
    for p in d["pages_visitees"]:
        if p["role"] == "collection":
            p.update(statut="sans_objet", adresse=None, raison="aucun lien trouvé")
    recu = donnees(s, prospect(s, d), faux)
    assert recu["pages"] == {"visitees": 3, "non_visitees": ["collection"]}
    assert recu["avant"] == [] and recu["a_confirmer"] == 0


def test_sans_bandeau_refus_non_fait_et_point_a_corriger(s, faux):
    recu = donnees(s, prospect(s, sans_bandeau()), faux)
    assert recu["verifications"]["refus"] == "non_fait" and recu["apres_refus"] is None
    assert recu["autres_a_corriger"] == 1  # l'absence de bandeau : jamais tue


def test_service_a_identifier_seulement(s, faux):
    recu = donnees(s, prospect(s, visite([service(0)], [service(0)])), faux)
    assert recu["avant"] == [] and recu["a_identifier"] == 1
    assert recu["apres_refus"] == {"reviennent": [], "contactes": 0, "services": 1}


def test_theme_seul(s, faux):
    app = trouvaille("Hotjar", "https://static.hotjar.com/c/x.js", statut="conditionne", condition="app_cmp_a_verifier")
    recu = donnees(s, theme_seul(s, [META, app], non_analyses=["templates/index.json"]), faux)
    assert recu["verifications"] == {"theme": "partiel", "avant": "non_fait", "refus": "non_fait"}
    assert recu["pages"] is None and recu["apres_refus"] is None
    assert [o["nom"] for o in recu["avant"]] == ["Pixel Meta"]
    assert (recu["a_confirmer"], recu["bandeau_a_confirmer"]) == (1, True)


def test_theme_non_vu_pendant_la_visite_pas_attribue_au_bandeau(s, faux):
    recu = donnees(s, rive_claire(s), faux)  # Hotjar : dans le thème, pas observé pendant la visite
    assert (recu["a_confirmer"], recu["bandeau_a_confirmer"]) == (1, False)


def test_outil_a_corriger_constate_a_la_main(s, faux):
    d = prospect(s, rien_avant())
    post_form(s, d, "ajouter", nom="Vu à la main", categorie="publicite", situation="avant")
    recu = donnees(s, d, faux)
    assert recu["avant"] == [] and recu["autres_a_corriger"] == 1


def test_balise_google_commune_un_seul_outil(s, faux):
    from test_web_v40 import GA4, GTM, fusionne
    d = fusionne(s, [dict(GTM), dict(GA4)], visite=visite(
        [requete("www.googletagmanager.com", "Google Tag Manager", ["accueil"])]))
    outil, = donnees(s, d, faux)["avant"]
    assert outil == {"nom": "Balise Google", "description": "Google Tag Manager ou Google Analytics 4."}


# ---------- fabrication ----------

def test_bouton_page_d_attente_puis_video_rangee_avec_les_exports(s, faux):
    d = rive_claire(s)
    assert "Créer la vidéo" in page_technique(s, d)
    faux.ordonner(attendre=True)
    r = post_form(s, d, "video")
    assert r.status == 303 and "/video?jeton=" in r.headers["Location"]
    attente = get(s, base(d) + "/video")
    assert "Vidéo en cours" in attente.lisible and 'http-equiv="refresh"' in attente.texte
    assert not (d / "exports").exists() or not list((d / "exports").iterdir())
    faux.feu_vert()
    page = fin(s, d)
    assert page.status == 200 and "Vidéo prête" in page.lisible and str(d / "exports" / NOM_VIDEO) in page.lisible
    assert 'http-equiv="refresh"' not in page.texte
    assert [p.name for p in (d / "exports").iterdir()] == [NOM_VIDEO]
    assert (d / "exports" / NOM_VIDEO).read_bytes() == b"FAUSSE VIDEO"
    assert NOM_VIDEO in page_technique(s, d) and travaux(s) == []


def test_la_video_se_lit_depuis_le_navigateur(s, faux):
    d = rive_claire(s)
    creer(s, d)
    r = get(s, f"{base(d)}/export/{NOM_VIDEO}")
    assert r.status == 200 and r.headers["Content-Type"] == "video/mp4" and r.texte == "FAUSSE VIDEO"
    assert "media-src 'self'" in r.headers["Content-Security-Policy"]
    assert get(s, f"{base(d)}/export/video-2026-01-01_000000.mp4").status == 404
    assert get(s, f"{base(d)}/export/..%2Fvideo.mp4").status == 404


def test_deux_videos_deux_fichiers(s, faux):
    d = rive_claire(s)
    creer(s, d)
    creer(s, d)
    assert sorted(p.name for p in (d / "exports").iterdir()) == [NOM_VIDEO.replace(".mp4", "-2.mp4"), NOM_VIDEO]


def test_VA4_la_voix_vient_du_dossier_de_donnees(s, faux):
    d = rive_claire(s)
    page = creer(s, d)
    assert "--voix" not in faux.appels[-1]["argv"] and "sans la voix" in page.lisible
    assert str(s.donnees / "voix") in page.lisible
    (s.donnees / "voix").mkdir()
    page = creer(s, d)
    argv = faux.appels[-1]["argv"]
    assert argv[0] == "video" and argv[3:] == ["--voix", str(s.donnees / "voix")]
    assert "sans la voix" not in page.lisible
    assert "voix" not in txt(get(s, "/").texte)  # ce n'est pas un client


def test_VC3_l_avertissement_du_scanner_est_montre(s, faux):
    d = rive_claire(s)
    faux.ordonner(stderr="attention : voix incomplète, sous-titres seuls. Il manque : refus\n")
    page = creer(s, d)
    assert "Vidéo prête" in page.lisible and "voix incomplète, sous-titres seuls. Il manque : refus" in page.lisible


def test_une_seule_video_a_la_fois(s, faux):
    d = rive_claire(s)
    faux.ordonner(attendre=True)
    assert post_form(s, d, "video").status == 303
    r = post_form(s, d, "video")
    assert r.status == 409 and "déjà en cours" in r.lisible
    faux.feu_vert()
    assert "Vidéo prête" in fin(s, d).lisible and len(faux.appels) == 1


def test_le_mot_de_passe_n_est_jamais_transmis(s, faux, monkeypatch):
    monkeypatch.setenv("SCANNER_MOT_DE_PASSE", "secret")
    creer(s, rive_claire(s))
    assert faux.appels[-1]["mdp"] is None


def test_jeton_obligatoire(s, faux):
    d = rive_claire(s)
    assert req(s, "POST", f"{base(d)}/video?jeton=faux", b"", {}).status == 403
    assert faux.appels == []


def test_page_video_sans_fabrication(s):
    assert get(s, base(rive_claire(s)) + "/video").status == 404


# ---------- échecs : dits, sans trace ----------

@pytest.mark.parametrize("ordre, attendu", [
    ({"code": 2, "ecrire": False, "stderr": 'erreur : ffmpeg absent : pip install ".[video]"\n'}, "ffmpeg absent"),
    ({"code": 2, "ecrire": False, "stderr": "usage: scanner-boutique\nscanner-boutique: error: unrecognized arguments: x\n"},
     "scanner-boutique est trop ancien"),
    ({"code": 0, "ecrire": False}, "aucun message"), ({"code": 1, "stderr": "Traceback\nKeyError: 'x'\n"}, "KeyError")])
def test_VC4_echec_du_scanner(s, faux, ordre, attendu):
    d = rive_claire(s)
    faux.ordonner(**ordre)
    page = creer(s, d)
    assert "Vidéo impossible" in page.lisible and attendu in page.lisible
    assert not (d / "exports").exists() or not list((d / "exports").iterdir())
    assert travaux(s) == []
    faux.ordonner()
    assert "Vidéo prête" in creer(s, d).lisible  # la place est rendue


def test_VC5_ordinateur_lent_la_page_previent(s, faux):
    """Mesuré sur un PC à 2 cœurs presque sans mémoire libre : 7 minutes."""
    d = rive_claire(s)
    faux.ordonner(attendre=True)
    assert post_form(s, d, "video").status == 303
    attente = get(s, base(d) + "/video")
    faux.feu_vert()
    assert "jusqu'à dix minutes" in attente.lisible and "fermez les autres applications" in attente.lisible
    assert "Vidéo prête" in fin(s, d).lisible


def test_VC5_duree_maximale(s, faux, monkeypatch):
    from shopify_consent.web import video
    assert video.DUREE_MAX == 20 * 60
    monkeypatch.setattr(video, "DUREE_MAX", 1)
    d = rive_claire(s)
    faux.ordonner(attendre=True)
    page = creer(s, d)
    assert "Vidéo impossible" in page.lisible and "fabrication arrêtée après" in page.lisible
    assert "fermez les autres applications, puis recommencez" in page.lisible
    assert travaux(s) == []


def test_VC4_scanner_absent(tmp_path):
    serveur, fil = demarrer(tmp_path, ["programme-inexistant-xyz"])
    try:
        page = creer(serveur, rive_claire(serveur))
        assert "Vidéo impossible" in page.lisible and "scanner-boutique introuvable" in page.lisible
    finally:
        serveur.srv.shutdown()
        serveur.srv.server_close()
        fil.join(10)


def test_VC2_annotations_ou_visite_illisibles(s, faux):
    d = rive_claire(s)
    (d / "annotations.json").write_bytes(b"{")
    r = post_form(s, d, "video")
    assert r.status == 409 and "annotations illisibles" in r.lisible
    d = prospect(s, nom="ancienne")
    vieux = scan()
    del vieux["pages_visitees"]
    (d / "scan.json").write_bytes(octets(vieux))
    r = post_form(s, d, "video")
    assert r.status == 409 and "scan.json" in r.lisible
    assert faux.appels == []


def test_README_explique_la_video():
    web = (ROOT / "README.md").read_text(encoding="utf-8").split("## Interface web\n", 1)[1].split("\n## ", 1)[0]
    for mot in ("Créer la vidéo", "scanner-boutique video", "contrat-video-v1", "<données>/voix/", '".[video]"'):
        assert mot in web, mot
