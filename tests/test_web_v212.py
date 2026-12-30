"""Critères V2.12 : contrat rapport.json côté analyseur (MA contrat figé, MB validation, MC liste, MD page d'un rapport,
ME non-régression, MF documentation).

Les dossiers de référence de tests/fixtures/contrat-rapport-v1/ sont copiés (jamais modifiés) dans le dossier de
données d'un serveur de test ; les variantes sont des copies modifiées dans tmp_path. Aucun ordre supposé que le
critère ne fixe pas. Les fichiers de référence sont figés par leur empreinte SHA-256 : le dépôt V3 les recopie et
vérifie les mêmes valeurs.
"""
import hashlib
import json
import re
import shutil
from pathlib import Path
from urllib.parse import quote

import pytest

from test_web_v27 import FIXTURES, ROOT, copie, get, poster, rapports, s, txt  # noqa: F401
from test_web_v28 import annoter, base, cles_techniques, page_technique, post_form

REF = FIXTURES / "contrat-rapport-v1"

EMPREINTES = {
    "CONTRAT.md": "440085e567498ff5074e169f9bfb3d62481e5d132f77d44b53cd872e172f4f12",
    "statique/rapport.json": "03d9f29e1c8e0e1bc3a79d80a59bf1ed0f9b1d00847bd25777867ce7af2e64f6",
    "statique/analyse.json": "738ae0861118dda4967d2e073f7aa7450bb561b1244e1b88a0e07bff28526a90",
    "dynamique/rapport.json": "933b097ddb74572146c56f4474037037947bb6d491045b7613e6fe2fa747d4d8",
    "dynamique/scan.json": "46d72cf485e3c012c9fa7420625c4f9351b1bd0e8126451ea147513482a8c5d9",
    "fusionne/rapport.json": "9aeb93757328f0cd1cefdf358c9976f02fc4d160073fb8041aeeab759ad8fce9",
    "fusionne/analyse.json": "738ae0861118dda4967d2e073f7aa7450bb561b1244e1b88a0e07bff28526a90",
    "fusionne/scan.json": "46d72cf485e3c012c9fa7420625c4f9351b1bd0e8126451ea147513482a8c5d9",
}

SCAN_MA3 = {
    "url": "https://exemple.fr/", "pays": "FR", "date": "2026-12-22T10:00:00",
    "plateforme": "shopify", "region_mesuree": "FRIDF",
    "bandeau": {"demande_par_shopify": True, "detecte": True, "type": "onetrust", "refus_premier_niveau": True},
    "constats": [],
    "phases": {
        "avant_consentement": {"statut": "fait", "trouvailles": [
            {"type": "cookie", "nom": "_fbp", "domaine": ".exemple.fr", "traceur": "Meta Pixel", "categorie": "tiers"}]},
        "apres_refus": {"statut": "fait", "trouvailles": [], "hotes_contactes": ["static.klaviyo.com"]}},
    "pixels": {"statut": "fait", "liste": []},
    "erreurs": [],
    "code_sortie": 1}

SECTION = re.compile(r'<section class="visite-boutique">.*?</section>\n', re.S)


# ---------- outils ----------

def dumps(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def placer(s, ref, nom=None, client="Client"):
    dest = s.donnees / client / f"2026-12-22_100000_{nom or ref}"
    shutil.copytree(REF / ref, dest)
    return dest


def lire_rapport_json(dossier):
    return json.loads((dossier / "rapport.json").read_bytes())


def ecrire_rapport_json(dossier, r):
    (dossier / "rapport.json").write_bytes(dumps(r))


def entree(dossier):
    from shopify_consent.web import stockage
    return stockage.lire_rapport(dossier)


def ligne(s, dossier):
    """Cellules (par classe) de la ligne d'accueil du rapport."""
    page = get(s, "/").texte
    for tr in re.findall(r'<tr class="rapport">(.*?)</tr>', page, re.S):
        if quote(dossier.name, safe="") in tr:
            return {c: txt(v) for c, v in re.findall(r'<td class="([a-z-]+)">(.*?)</td>', tr, re.S)}
    raise AssertionError("ligne absente de l'accueil")


def page(s, dossier):
    r = get(s, base(dossier))
    assert r.status == 200
    return r.texte


def section(pg):
    m = SECTION.search(pg)
    assert m, "bloc « Visite de la boutique » absent"
    return txt(m.group(0))


def photo(dossier):
    return {p.relative_to(dossier).as_posix(): p.read_bytes() for p in sorted(dossier.rglob("*")) if p.is_file()}


# ---------- MA : contrat figé ----------

def test_MA1_fichiers_et_empreintes():
    fichiers = {p.relative_to(REF).as_posix() for p in REF.rglob("*") if p.is_file()}
    assert fichiers == set(EMPREINTES)
    for nom, attendu in EMPREINTES.items():
        octets = (REF / nom).read_bytes()
        assert hashlib.sha256(octets).hexdigest() == attendu, nom
        assert b"\r" not in octets and not octets.startswith(b"\xef\xbb\xbf"), nom
        octets.decode("utf-8")
        if nom.endswith(".json"):
            assert octets == dumps(json.loads(octets)), nom  # JSON indenté de 2 espaces, LF final


def test_MA1_contrat_en_francais_simple():
    texte = (REF / "CONTRAT.md").read_text(encoding="utf-8")
    for mot in ("rapport-v1", "sources", "code_sortie", "fichier", "statique", "dynamique", "theme", "url", "pays",
                "scan.json"):
        assert mot in texte, mot


def test_MA2_les_trois_dossiers_sont_lisibles(s):
    dossiers = [placer(s, nom) for nom in ("statique", "dynamique", "fusionne")]
    for d in dossiers:
        e = entree(d)
        assert e.raison is None and e.rapport is not None, d.name
    accueil = get(s, "/")
    assert accueil.status == 200
    assert accueil.texte.count('<tr class="rapport">') == 3 and "class=\"illisible\"" not in accueil.texte
    for d in dossiers:
        assert get(s, base(d)).status == 200


@pytest.mark.parametrize("nom", ["dynamique", "fusionne"])
def test_MA3_scan_json_de_reference(nom):
    assert json.loads((REF / nom / "scan.json").read_bytes()) == SCAN_MA3


# ---------- MB : validation ----------

def muter(s, fn, nom="cas"):
    """Copie de fusionne/ dont rapport.json est modifié par fn(r)."""
    d = placer(s, "fusionne", nom)
    r = lire_rapport_json(d)
    fn(r)
    ecrire_rapport_json(d, r)
    return d


def supprimer(cle):
    return lambda sou: sou.pop(cle)


def regler(cle, valeur):
    return lambda sou: sou.__setitem__(cle, valeur)


def sur(i, f):
    return lambda r: f(r["sources"][i])


def verifier_illisible(s, d, *attendus):
    raison = entree(d).raison
    assert raison, "le rapport devrait être illisible"
    for a in attendus:
        assert a in raison, (a, raison)
    assert ligne(s, d)["illisible"] == f"illisible : {raison}"
    r = get(s, base(d))
    assert r.status == 200
    assert f"illisible : {raison}" in r.lisible and "Rapport illisible" in r.texte
    assert get(s, "/").status == 200  # le serveur a survécu


@pytest.mark.parametrize("fn", [sur(1, supprimer("type")), sur(1, regler("type", 5)), sur(1, regler("type", "")),
                                sur(0, supprimer("type"))])
def test_MB1_source_sans_type(s, fn):
    verifier_illisible(s, muter(s, fn), "type")


@pytest.mark.parametrize("fn", [sur(1, supprimer("code_sortie")), sur(1, regler("code_sortie", "1")),
                                sur(1, regler("code_sortie", 1.0)), sur(1, regler("code_sortie", True)),
                                sur(1, regler("code_sortie", 3)), sur(1, regler("code_sortie", -1)),
                                sur(1, regler("code_sortie", None)), sur(0, regler("code_sortie", 4))])
def test_MB2_code_sortie_invalide(s, fn):
    verifier_illisible(s, muter(s, fn), "code_sortie")


@pytest.mark.parametrize("valeur", ["../analyse.json", "sous/scan.json", "sous\\scan.json", "C:scan.json",
                                    "/etc/passwd", "C:\\x\\scan.json", "..", ".", "", 5])
def test_MB3_fichier_hors_du_dossier(s, valeur):
    verifier_illisible(s, muter(s, sur(1, regler("fichier", valeur))), "fichier")


def test_MB3_fichier_absent_de_la_source(s):
    verifier_illisible(s, muter(s, sur(1, supprimer("fichier"))), "fichier")


def test_MB3_aucun_fichier_ouvert_hors_du_dossier(s, monkeypatch):
    d = muter(s, sur(1, regler("fichier", "../scan.json")))
    (d.parent / "scan.json").write_bytes(dumps(SCAN_MA3))  # un scan valide, mais hors du dossier du rapport
    ouverts = []
    lire = Path.read_bytes
    ouvrir = Path.open
    monkeypatch.setattr(Path, "read_bytes", lambda self: ouverts.append(self) or lire(self))
    monkeypatch.setattr(Path, "open", lambda self, *a, **k: ouverts.append(self) or ouvrir(self, *a, **k))
    verifier_illisible(s, d, "fichier")
    racine = d.resolve()
    assert ouverts and all(Path(p).resolve().is_relative_to(racine) for p in ouverts), ouverts


def test_MB_validation_des_sources_avant_toute_lecture_de_fichier(s):
    d = muter(s, sur(1, regler("fichier", "../scan.json")))
    (d / "analyse.json").unlink()  # sans la validation d'abord, on lirait analyse.json et le message le nommerait
    raison = entree(d).raison
    assert "fichier" in raison and "analyse.json" not in raison, raison
    d2 = muter(s, sur(1, supprimer("type")), "cas2")
    (d2 / "analyse.json").unlink()
    raison = entree(d2).raison
    assert "type" in raison and "analyse.json" not in raison, raison


@pytest.mark.parametrize("fn, attendu", [
    (sur(0, supprimer("theme")), "theme"), (sur(0, regler("theme", 5)), "theme"),
    (sur(1, supprimer("url")), "url"), (sur(1, regler("url", 5)), "url"),
    (sur(1, supprimer("pays")), "pays"), (sur(1, regler("pays", None)), "pays"),
])
def test_MB4_champs_propres_au_type(s, fn, attendu):
    verifier_illisible(s, muter(s, fn), attendu)


def test_MB4_pays_vide_est_permis(s):
    d = muter(s, sur(1, regler("pays", "")))
    assert entree(d).raison is None


@pytest.mark.parametrize("type_", ["dynamique", "statique"])
def test_MB5_deux_sources_du_meme_type(s, type_):
    def deux(r):
        r["sources"].append(dict(next(x for x in r["sources"] if x["type"] == type_)))
    verifier_illisible(s, muter(s, deux), "deux sources", type_)


@pytest.mark.parametrize("vide", [[], {}, None])
def test_MB6_sources_vide(s, vide):
    verifier_illisible(s, muter(s, regler_racine("sources", vide)), "sources")


def regler_racine(cle, valeur):
    return lambda r: r.__setitem__(cle, valeur)


def test_MB7_scan_json_absent(s):
    d = muter(s, lambda r: None)
    (d / "scan.json").unlink()
    verifier_illisible(s, d, "scan.json absent")


def test_MB7_scan_json_invalide(s):
    d = muter(s, lambda r: None)
    (d / "scan.json").write_bytes(b"{pas du json")
    verifier_illisible(s, d, "scan.json n'est pas un JSON valide")


@pytest.mark.parametrize("contenu", [b"[]", b'"texte"', b"3", b"null"])
def test_MB7_scan_json_pas_un_objet(s, contenu):
    d = muter(s, lambda r: None)
    (d / "scan.json").write_bytes(contenu)
    verifier_illisible(s, d, "scan.json", "objet")


def test_MB7_analyse_json_absent(s):
    d = muter(s, lambda r: None)
    (d / "analyse.json").unlink()
    verifier_illisible(s, d, "analyse.json absent")


def test_MB8_source_de_type_inconnu_lisible(s):
    def api(r):
        r["sources"].append({"type": "api", "version_outil": "9", "code_sortie": 0, "fichier": "absent.json"})
    d = muter(s, api)
    assert entree(d).raison is None
    pg = page(s, d)
    assert "source non prise en charge : api" in txt(pg)
    assert "Rapport illisible" not in pg
    assert ligne(s, d)["sources"] == "thème, boutique, api"


# ---------- MC : liste des rapports ----------

def test_MC1_fusionne_une_ligne(s):
    d = placer(s, "fusionne")
    assert get(s, "/").texte.count('<tr class="rapport">') == 1
    assert "<th>Sources</th>" in get(s, "/").texte
    assert ligne(s, d) == {"boutique": "exemple.fr", "date": "2026-12-22 10:00:00", "code": "1", "compte": "1",
                           "sources": "thème, boutique"}


@pytest.mark.parametrize("statique, dynamique, global_", [(0, 1, 1), (1, 2, 2), (2, 1, 2), (0, 0, 0), (1, 0, 1)])
def test_MC1_code_global_pire_des_codes(s, statique, dynamique, global_):
    def codes(r):
        r["sources"][0]["code_sortie"], r["sources"][1]["code_sortie"] = statique, dynamique
    d = muter(s, codes)
    cellules = ligne(s, d)
    assert cellules["code"] == str(global_)
    assert cellules["compte"] == "1"  # le compte est celui de analyse.json, pas du code
    assert f"Code global du rapport : {global_}" in section(page(s, d))


def test_MC1_statique_seul(s):
    d = placer(s, "statique")
    assert ligne(s, d) == {"boutique": "exemple.fr", "date": "2026-12-22 10:00:00", "code": "1", "compte": "1",
                           "sources": "thème"}


def test_MC2_dynamique_seul(s):
    d = placer(s, "dynamique")
    assert entree(d).raison is None
    assert ligne(s, d) == {"boutique": "exemple.fr", "date": "2026-12-22 10:00:00", "code": "1", "compte": "—",
                           "sources": "boutique"}
    ecrire = lire_rapport_json(d)
    ecrire["sources"][0]["code_sortie"] = 2
    ecrire_rapport_json(d, ecrire)
    assert ligne(s, d)["code"] == "2"


# ---------- MD : page d'un rapport ----------

def test_MD1_theme_inchange_puis_bloc_visite(s):
    d = placer(s, "fusionne")
    fusionne = page(s, d)
    r = lire_rapport_json(d)
    r["sources"] = [x for x in r["sources"] if x["type"] == "statique"]
    ecrire_rapport_json(d, r)
    statique = page(s, d)
    assert SECTION.search(statique) is None
    assert SECTION.sub("", fusionne, count=1) == statique  # la partie thème est rendue exactement pareil
    bloc = section(fusionne)
    for attendu in ("Visite de la boutique", "URL : https://exemple.fr/", "Pays déclaré : FR",
                    "Version de l'outil : 0.1.0", "Code de la source : 1", "Code global du rapport : 1",
                    "visite illisible : « pages_visitees »"):  # scan de référence : forme d'avant les 4 pages (V4a)
        assert attendu in bloc, attendu
    assert fusionne.index('class="resume"') < fusionne.index("visite-boutique") < fusionne.index("Outils et version client")


def test_MD1_pays_non_declare(s):
    d = muter(s, sur(1, regler("pays", "")))
    assert "Pays déclaré : non déclaré" in section(page(s, d))


def test_MD2_ordre_des_sources_sans_effet(s):
    d = placer(s, "fusionne")
    normal = page(s, d)
    r = lire_rapport_json(d)
    r["sources"].reverse()
    assert r["sources"][0]["type"] == "dynamique"
    ecrire_rapport_json(d, r)
    assert entree(d).raison is None
    assert page(s, d) == normal
    assert ligne(s, d)["sources"] == "thème, boutique"


def test_MD3_dynamique_seul(s):
    d = placer(s, "dynamique")
    avant = photo(d)
    pg = page(s, d)
    texte = txt(pg)
    assert "Rapport" in texte and "exemple.fr" in texte and "Client Exemple" in texte and "2026-12-22" in texte
    assert "Code de sortie" in texte
    bloc = section(pg)
    assert "Visite de la boutique" in bloc and "https://exemple.fr/" in bloc and "visite illisible : « pages_visitees »" in bloc
    for absent in ('class="trouvailles"', "<form", "Exports", "Thème analysé", "Aucune trouvaille", "Outils et version client"):
        assert absent not in pg, absent
    for action in ("annoter", "ajouter", "supprimer", "exporter"):
        r = post_form(s, d, action, cible="x", nom="n", id="x")
        assert r.status == 409, action
        assert "rien à annoter : visite illisible : « pages_visitees »" in r.lisible, action
    assert get(s, base(d) + "/client").status == 409
    assert "rien à annoter : visite illisible : « pages_visitees »" in get(s, base(d) + "/client").lisible
    assert photo(d) == avant  # rien n'a été écrit
    assert get(s, "/").status == 200


def test_MD4_valeurs_de_la_source_dynamique_echappees(s):
    def piege(r):
        r["sources"][0].update({"url": "https://x.fr/<script>alert(1)</script>", "pays": "<b>FR</b>",
                                "version_outil": "<i>1</i>"})
    d = placer(s, "dynamique")
    r = lire_rapport_json(d)
    piege(r)
    ecrire_rapport_json(d, r)
    pg = page(s, d)
    assert "<script" not in pg.lower() and "<b>" not in pg and "<i>" not in pg
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in pg and "&lt;b&gt;FR&lt;/b&gt;" in pg and "&lt;i&gt;1&lt;/i&gt;" in pg
    assert "<script" not in get(s, "/").texte.lower()


# ---------- ME : non-régression ----------

def test_ME1_rapport_ecrit_comme_en_v2_11(s, tmp_path):
    from shopify_consent import __version__
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Client", "b.fr", str(theme)).status == 303
    d = rapports(s.donnees)[0]
    attendu = {"format": "rapport-v1", "client": "Client", "boutique": "b.fr", "date": "2026-12-16T10:00:00",
               "sources": [{"type": "statique", "version_outil": __version__, "theme": str(theme.resolve()),
                            "code_sortie": 1, "fichier": "analyse.json"}]}
    assert (d / "rapport.json").read_bytes() == dumps(attendu)
    assert sorted(p.name for p in d.iterdir()) == ["analyse.json", "rapport.json"]


def test_ME2_rapport_statique_liste_page_annotations_exports(s):
    d = placer(s, "statique")
    assert ligne(s, d)["code"] == "1" and ligne(s, d)["compte"] == "1"
    pg = page_technique(s, d)
    assert 'class="trouvailles"' in pg and "Thème analysé" in pg and "<dd>theme.zip</dd>" in pg
    assert "visite-boutique" not in pg and "Visite de la boutique" not in pg
    cle = cles_techniques(pg)[0]
    assert annoter(s, d, cle, priorite="haute").status == 303
    assert post_form(s, d, "exporter").status == 303
    assert (d / "annotations.json").is_file() and len(list((d / "exports").iterdir())) == 1
    assert get(s, base(d) + "/client").status == 200


def test_ME3_visite_d_avant_les_4_pages_export_refuse_puis_theme_seul(s):
    """RP7 du rapport client : jamais un rapport du thème seul quand le dossier contient une visite inutilisable."""
    d = placer(s, "fusionne")
    for r in (get(s, base(d) + "/client"), post_form(s, d, "exporter")):
        assert r.status == 409 and "visite à refaire : une seule page visitée" in r.lisible and "scan.json" in r.lisible
    assert not (d / "exports").exists()
    cle = cles_techniques(page_technique(s, d))[0]
    assert annoter(s, d, cle, priorite="haute").status == 303
    r = lire_rapport_json(d)
    r["sources"] = [x for x in r["sources"] if x["type"] == "statique"]
    ecrire_rapport_json(d, r)
    assert post_form(s, d, "exporter").status == 303
    assert len(list((d / "exports").iterdir())) == 1


# ---------- MF : documentation ----------

def test_MF1_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert re.search(r"^#+ Contrat rapport\.json", readme, re.M)
    assert "tests/fixtures/contrat-rapport-v1/CONTRAT.md" in readme
    limites = readme.split("## Limites connues", 1)[1].split("\n## ", 1)[0]
    assert "Une visite d'avant les 4 pages (sans `pages_visitees`) est dite illisible" in limites
