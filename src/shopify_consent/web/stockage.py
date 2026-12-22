"""Stockage des rapports : <données>/<client>/<AAAA-MM-JJ_HHMMSS>_<boutique>/ (analyse.json, rapport.json, theme.zip, theme/)."""
import json
import os
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path

from .. import __version__, cli
from . import archive
from .archive import Refus

RESERVES = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}
PREFIXE_TRAVAIL = ".en-cours-"
LONGUEUR_MAX = 60
DOSSIER_FICHES = "fiches"  # <données>/fiches/ : les fiches de correction, jamais un client
INVITATION = "Choisissez le dossier qui contient layout, sections et snippets."


def nom_dossier(texte, boutique=False):
    """Nom de dossier lisible (accents gardés) : sans caractère interdit sous Windows, sans « .. », sans espace final.
    Retourne "" s'il ne reste rien d'utilisable."""
    t = unicodedata.normalize("NFC", texte.strip())
    if boutique:
        t = re.sub(r"(?i)^https?://", "", t).rstrip("/")
    t = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", t)
    t = re.sub(r"\.{2,}", ".", t)  # jamais « .. » dans un nom
    t = " ".join(m for m in t.split() if m.strip(".") != "")  # un « . » isolé ne survit pas
    t = t.strip(" .")[:LONGUEUR_MAX].strip(" .")
    if t.split(".")[0].strip().upper() in RESERVES:
        t = "_" + t
    return t


def _champ_vide(nom):
    return Refus(f"champ « {nom} » : aucun caractère utilisable pour un nom de dossier")


def est_dossier_fiches(nom):
    """Vrai pour « fiches » sous toutes ses écritures (casse, point ou espace final : Windows les confond)."""
    return nom.rstrip(" .").casefold() == DOSSIER_FICHES


def analyser_et_stocker(donnees, verrou, maintenant, client, boutique, chemin, fichier_zip):
    """Analyse (dossier ou zip) puis range le rapport. Retourne (nom du dossier client, nom du dossier du rapport).
    Rien n'est visible dans <données> tant que le rapport n'est pas complet : refus = aucun dossier."""
    donnees = Path(donnees)
    client, boutique, chemin = client.strip(), boutique.strip(), chemin.strip()
    if len(chemin) >= 2 and chemin[0] == chemin[-1] == '"':  # « Copier en tant que chemin » de l'Explorateur
        chemin = chemin[1:-1].strip()
    if not client:
        raise Refus("champ « client » obligatoire")
    if not boutique:
        raise Refus("champ « boutique » obligatoire")
    nom_client, nom_boutique = nom_dossier(client), nom_dossier(boutique, boutique=True)
    if not nom_client:
        raise _champ_vide("client")
    if not nom_boutique:
        raise _champ_vide("boutique")
    if est_dossier_fiches(nom_client):
        raise Refus("champ « client » : nom réservé (dossier des fiches)")
    if chemin and fichier_zip:
        raise Refus("indiquez soit un chemin (champ « chemin »), soit un zip (champ « zip »), pas les deux")
    if not chemin and not fichier_zip:
        raise Refus("indiquez un chemin de dossier (champ « chemin ») ou un fichier zip (champ « zip »)")

    travail = Path(tempfile.mkdtemp(dir=donnees, prefix=PREFIXE_TRAVAIL))
    reussi = False
    try:
        date = maintenant()
        if fichier_zip:
            nom_zip, octets = fichier_zip
            theme_ref = Path(nom_zip.replace("\\", "/")).name or "theme.zip"
            try:
                (travail / "theme.zip").write_bytes(octets)
            except OSError as e:
                raise Refus(f"zip refusé : extraction impossible ({e.strerror or e})") from None
            racine = archive.extraire(octets, travail / "theme")
        else:
            racine = Path(chemin)
            try:
                if racine.is_dir():
                    racine = archive.racine_theme(racine)  # JA1 : dossier extrait dans un dossier du même nom
            except OSError:
                pass
            theme_ref = str(racine.resolve())
        try:
            d = cli.resultat(racine)
        except OSError as e:
            raise Refus(f"erreur : lecture du thème impossible ({e.strerror or e})") from None
        if "erreur" in d:
            raise Refus(f"erreur : {d['erreur']} {INVITATION}")
        rapport = {
            "format": "rapport-v1", "client": client, "boutique": boutique,
            "date": date.isoformat(timespec="seconds"),
            "sources": [{"type": "statique", "version_outil": __version__, "theme": theme_ref,
                         "code_sortie": d["code_sortie"], "fichier": "analyse.json"}],
        }
        try:
            (travail / "analyse.json").write_bytes((cli.texte_json(d) + "\n").encode("utf-8"))
            (travail / "rapport.json").write_bytes(
                (json.dumps(rapport, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        except OSError as e:
            raise Refus(f"erreur : écriture impossible ({e.strerror or e})") from None
        final = _placer(donnees, verrou, travail, nom_client, f"{date.strftime('%Y-%m-%d_%H%M%S')}_{nom_boutique}")
        reussi = True
        return final.parent.name, final.name
    finally:
        if not reussi:
            shutil.rmtree(travail, ignore_errors=True)


def _placer(donnees, verrou, travail, nom_client, base):
    racine = donnees.resolve()
    with verrou:
        dossier_client = donnees / nom_client
        try:
            dossier_client.mkdir(exist_ok=True)
            final = dossier_client / base
            n = 2
            while final.exists():
                final = dossier_client / f"{base}-{n}"
                n += 1
            if not final.resolve().is_relative_to(racine):
                raise Refus("erreur : dossier de rapport hors du dossier de données")
            os.rename(travail, final)
        except OSError as e:
            try:
                dossier_client.rmdir()  # seulement s'il est vide
            except OSError:
                pass
            raise Refus(f"erreur : écriture impossible ({e.strerror or e})") from None
        return final


def purger_travaux(donnees):
    """Supprime les dossiers de travail laissés par un arrêt brutal (directement sous <données> seulement)."""
    for p in Path(donnees).iterdir():
        if p.name.startswith(PREFIXE_TRAVAIL) and p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)


# ---------- lecture ----------

def _lire_json(chemin, nom):
    try:
        octets = chemin.read_bytes()
    except FileNotFoundError:
        raise ValueError(f"{nom} absent") from None
    except OSError as e:
        raise ValueError(f"{nom} illisible ({e.strerror or e})") from None
    try:
        return json.loads(octets.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ValueError(f"{nom} n'est pas un JSON valide : {e}") from None


def _liste_de(d, cle, typ, nom):
    v = d.get(cle)
    if not isinstance(v, list) or not all(isinstance(x, typ) for x in v):
        raise ValueError(f"format inattendu : « {cle} » absent ou invalide dans {nom}")
    return v


TYPES_CONNUS = ("statique", "dynamique")


def _nom_source(s, i):
    t = s.get("type")
    return t if isinstance(t, str) and t else f"n°{i + 1}"


def _source_invalide(cle, s, i):
    return ValueError(f"format inattendu : « {cle} » absent ou invalide dans rapport.json (source {_nom_source(s, i)})")


def _nom_simple(nom):
    """Nom de fichier du dossier du rapport : ni séparateur, ni « .. », ni « : » (lecteur ou flux), ni chemin absolu."""
    return (isinstance(nom, str) and nom not in ("", ".") and ".." not in nom
            and not any(c in nom for c in '/\\:\x00'))


def _valider_racine(r):
    if not isinstance(r, dict) or r.get("format") != "rapport-v1":
        raise ValueError("format inattendu : rapport.json n'est pas un rapport-v1")
    for cle in ("client", "boutique", "date"):
        if not isinstance(r.get(cle), str):
            raise ValueError(f"format inattendu : « {cle} » absent ou invalide dans rapport.json")
    s = r.get("sources")
    if not isinstance(s, list) or not s or not all(isinstance(x, dict) for x in s):
        raise ValueError("format inattendu : « sources » absent, vide ou invalide dans rapport.json")


def _valider_source(s, i):
    """Champs communs à tous les types de source."""
    if not isinstance(s.get("type"), str) or not s["type"]:
        raise _source_invalide("type", s, i)
    if not isinstance(s.get("version_outil"), str):
        raise _source_invalide("version_outil", s, i)
    if type(s.get("code_sortie")) is not int or s["code_sortie"] not in (0, 1, 2):
        raise _source_invalide("code_sortie", s, i)
    if not _nom_simple(s.get("fichier")):
        raise _source_invalide("fichier", s, i)


def _valider_source_type(s, i):
    """Champs propres au type ; un type inconnu n'a rien de plus à valider."""
    champs = {"statique": ("theme",), "dynamique": ("url", "pays")}.get(s["type"], ())
    for cle in champs:
        if not isinstance(s.get(cle), str):
            raise _source_invalide(cle, s, i)


def _valider_rapport(r):
    """Tout se contrôle ici, avant d'ouvrir le moindre fichier de source."""
    _valider_racine(r)
    vus = set()
    for i, s in enumerate(r["sources"]):
        _valider_source(s, i)
        _valider_source_type(s, i)
        if s["type"] in vus:
            raise ValueError(f"format inattendu : deux sources de type « {s['type']} » dans rapport.json")
        vus.add(s["type"])


def code_global(sources):
    """Le pire des codes : 2 prime sur 1, qui prime sur 0."""
    return max(s["code_sortie"] for s in sources)


def _valider_analyse(a):
    if not isinstance(a, dict):
        raise ValueError("format inattendu : analyse.json n'est pas un objet")
    if not isinstance(a.get("code_sortie"), int):
        raise ValueError("format inattendu : « code_sortie » absent ou invalide dans analyse.json")
    for t in _liste_de(a, "trouvailles", dict, "analyse.json"):
        if not (all(isinstance(t.get(c), str) for c in ("fichier", "url_ou_signature", "traceur", "statut"))
                and isinstance(t.get("ligne"), int) and t["statut"] in cli.LABEL):
            raise ValueError("format inattendu : trouvaille invalide dans analyse.json")
    for u in _liste_de(a, "non_analyses", dict, "analyse.json"):
        if not all(isinstance(u.get(c), str) for c in ("fichier", "raison")):
            raise ValueError("format inattendu : fichier non analysé invalide dans analyse.json")
    _liste_de(a, "apps_actives", str, "analyse.json")
    _liste_de(a, "apps_blocs", str, "analyse.json")


class Entree:
    """Un rapport du dossier de données : rapport lu et validé si lisible, sinon `raison`.
    `analyse` : contenu de analyse.json (source statique) ou None ; `scan` : contenu du fichier de la source
    dynamique ou None. Les sources se retrouvent par leur type, jamais par leur position."""

    def __init__(self, client_dir, nom, rapport=None, analyse=None, raison=None, scan=None):
        self.client_dir, self.nom = client_dir, nom
        self.rapport, self.analyse, self.raison, self.scan = rapport, analyse, raison, scan

    def source(self, type_):
        return next((s for s in (self.rapport or {}).get("sources", ()) if s["type"] == type_), None)

    @property
    def statique(self):
        return self.source("statique")

    @property
    def dynamique(self):
        return self.source("dynamique")

    @property
    def inconnues(self):
        return sorted(s["type"] for s in (self.rapport or {}).get("sources", ()) if s["type"] not in TYPES_CONNUS)

    @property
    def code(self):
        return code_global(self.rapport["sources"])


def _lire_fichier_source(dossier, s):
    """Contenu JSON du fichier d'une source, lu dans le dossier du rapport seulement."""
    chemin = dossier / s["fichier"]
    try:
        if chemin.resolve().parent != dossier.resolve():
            raise ValueError(f"format inattendu : « fichier » hors du dossier du rapport (source {s['type']})")
    except OSError:
        raise ValueError(f"{s['fichier']} illisible") from None
    return _lire_json(chemin, s["fichier"])


def lire_rapport(dossier):
    dossier = Path(dossier)
    try:
        rapport = _lire_json(dossier / "rapport.json", "rapport.json")
        _valider_rapport(rapport)
        analyse = scan = None
        for s in rapport["sources"]:
            if s["type"] == "statique":
                analyse = _lire_fichier_source(dossier, s)
                _valider_analyse(analyse)
            elif s["type"] == "dynamique":
                scan = _lire_fichier_source(dossier, s)
                if not isinstance(scan, dict):
                    raise ValueError(f"format inattendu : {s['fichier']} n'est pas un objet")
    except ValueError as e:
        return Entree(dossier.parent.name, dossier.name, raison=str(e))
    return Entree(dossier.parent.name, dossier.name, rapport, analyse, scan=scan)


def lister(donnees):
    """Tous les rapports (<données>/<client>/<rapport>), lisibles ou non ; les noms commençant par « . » sont ignorés."""
    entrees = []
    try:
        clients = sorted(p for p in Path(donnees).iterdir()
                         if p.is_dir() and not p.name.startswith(".") and not est_dossier_fiches(p.name))
    except OSError:
        return entrees
    for c in clients:
        try:
            rapports = sorted(p for p in c.iterdir() if p.is_dir() and not p.name.startswith("."))
        except OSError:
            continue
        entrees.extend(lire_rapport(r) for r in rapports)
    return entrees


def trouver(donnees, segment_client, segment_rapport):
    """Dossier du rapport désigné par deux segments d'URL déjà décodés, ou None (IE6 : jamais hors de <données>)."""
    for seg in (segment_client, segment_rapport):
        if not seg or seg.startswith(".") or any(c in seg for c in '/\\:\x00'):
            return None
    if est_dossier_fiches(segment_client):
        return None
    racine = Path(donnees).resolve()
    dossier = racine / segment_client / segment_rapport
    try:
        resolu = dossier.resolve()
        if resolu.parent.parent != racine or not resolu.is_dir():
            return None
    except OSError:
        return None
    return dossier
