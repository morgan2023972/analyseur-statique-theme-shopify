"""Fiches de correction : des fichiers Markdown à en-tête, hors du dépôt (<données>/fiches/ par défaut), lus à chaque
affichage (jamais de cache). Une fiche dit à quels traceurs ou sites elle s'applique ; la liaison est portée par la fiche.

En-tête : première ligne « --- », des lignes « clé: valeur », une ligne « --- ». Clés : id, titre, s_applique_a, hotes,
revue ; les listes sont séparées par « ; ». Une clé inconnue est ignorée. Aucune exception ne sort de ce module : une
fiche illisible devient une `Illisible` avec sa raison."""
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from ..model import INCONNU

DOSSIER = "fiches"
ID_RE = re.compile(r"[a-z0-9-]+")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
JOURS_REVUE = 183
OBLIGATOIRES = ("id", "titre", "revue")


class FicheIllisible(Exception):
    """Raison pour laquelle un fichier n'est pas une fiche."""


@dataclass(frozen=True)
class Fiche:
    id: str
    titre: str
    s_applique_a: tuple
    hotes: tuple
    revue: date
    corps: str


@dataclass(frozen=True)
class Illisible:
    nom_fichier: str
    raison: str


@dataclass
class EtatFiches:
    """Ce que contient le dossier des fiches à cet instant. `existe` faux : le dossier est absent (jamais créé)."""
    dossier: Path
    existe: bool = False
    fiches: list = field(default_factory=list)  # triées par id
    illisibles: list = field(default_factory=list)  # triées par nom de fichier
    erreur: str | None = None  # le dossier existe mais ne se lit pas

    @property
    def par_id(self):
        return {f.id: f for f in self.fiches}


def _liste(valeur):
    return tuple(v.strip() for v in valeur.split(";") if v.strip())


def _en_tete(texte):
    """(clés, corps) d'un texte de fiche, ou FicheIllisible."""
    lignes = texte.split("\n")
    if lignes[0].rstrip() != "---":
        raise FicheIllisible("en-tête absent (première ligne « --- » attendue)")
    fin = next((i for i in range(1, len(lignes)) if lignes[i].rstrip() == "---"), None)
    if fin is None:
        raise FicheIllisible("en-tête non fermé")
    cles = {}
    for ligne in lignes[1:fin]:
        if not ligne.strip():
            continue
        cle, deux_points, valeur = ligne.partition(":")
        cle = cle.strip()
        if not deux_points or not cle:
            raise FicheIllisible(f"ligne d'en-tête invalide : {ligne.strip()}")
        if cle in cles:
            raise FicheIllisible(f"clé « {cle} » en double")
        cles[cle] = valeur.strip()
    return cles, "\n".join(lignes[fin + 1:])


def lire_fichier(chemin, racine):
    """Lit une fiche ; `racine` est le dossier des fiches, résolu. Lève FicheIllisible."""
    chemin = Path(chemin)
    try:
        if chemin.is_symlink() or chemin.resolve().parent != racine:
            raise FicheIllisible("lien symbolique refusé")
        octets = chemin.read_bytes()
    except OSError as e:
        raise FicheIllisible(f"lecture impossible ({e.strerror or e})") from None
    try:
        texte = octets.decode("utf-8")
    except UnicodeDecodeError:
        raise FicheIllisible("non UTF-8 (enregistrer le fichier en UTF-8)") from None
    texte = texte.removeprefix("﻿").replace("\r\n", "\n").replace("\r", "\n")
    cles, corps = _en_tete(texte)
    for cle in OBLIGATOIRES:
        if not cles.get(cle):
            raise FicheIllisible(f"clé « {cle} » absente")
    ident = cles["id"]
    if not ID_RE.fullmatch(ident):
        raise FicheIllisible(f"« id » invalide : {ident} (minuscules, chiffres et tirets)")
    if ident != chemin.name.removesuffix(".md"):
        raise FicheIllisible(f"différent du nom de fichier : « id » vaut {ident}, le fichier s'appelle "
                             f"{chemin.name.removesuffix('.md')}")
    revue = cles["revue"]
    try:
        if not DATE_RE.fullmatch(revue):
            raise ValueError
        jour = date.fromisoformat(revue)
    except ValueError:
        raise FicheIllisible(f"date « revue » invalide : {revue} (AAAA-MM-JJ attendu)") from None
    return Fiche(ident, cles["titre"], _liste(cles.get("s_applique_a", "")), _liste(cles.get("hotes", "")), jour, corps)


def lire_dossier(dossier):
    """Toutes les fiches du dossier (*.md, sans descendre), lues maintenant."""
    dossier = Path(dossier)
    try:
        if not dossier.is_dir():
            return EtatFiches(dossier)
        racine = dossier.resolve()
        fichiers = sorted((p for p in dossier.iterdir() if p.suffix == ".md" and (p.is_file() or p.is_symlink())),
                          key=lambda p: p.name)
    except OSError as e:
        return EtatFiches(dossier, True, erreur=str(e.strerror or e))
    etat = EtatFiches(dossier, True)
    for p in fichiers:
        try:
            etat.fiches.append(lire_fichier(p, racine))
        except FicheIllisible as e:
            etat.illisibles.append(Illisible(p.name, str(e)))
    etat.fiches.sort(key=lambda f: f.id)
    return etat


def trouver(dossier, ident):
    """La fiche `ident` : une Fiche, une Illisible (avec sa raison), ou None (id invalide ou fichier absent).
    Le chemin est toujours <dossier>/<id>.md avec un id de [a-z0-9-]+ : jamais de lecture hors du dossier."""
    if not ID_RE.fullmatch(ident):
        return None
    dossier = Path(dossier)
    chemin = dossier / f"{ident}.md"
    try:
        if not (chemin.is_file() or chemin.is_symlink()):
            return None
        return lire_fichier(chemin, dossier.resolve())
    except FicheIllisible as e:
        return Illisible(chemin.name, str(e))
    except OSError:
        return None


def liees(etat, outil):
    """(fiches liées à l'outil, id introuvable ou None). Correspondance exacte : nom du traceur, ou domaine principal
    (casse ignorée) pour « tiers non identifié » ; un outil manuel ne se lie que par sa clé `fiche`."""
    if outil.manuelle:
        ident = outil.manuelle.get("fiche")
        if not ident:
            return [], None
        fiche = etat.par_id.get(ident)
        return ([fiche], None) if fiche else ([], ident)
    if outil.annexe:
        return [], None
    site = outil.site.casefold() if outil.traceur == INCONNU else None
    liees_ = [f for f in etat.fiches
              if outil.traceur in f.s_applique_a or (site and site in {h.casefold() for h in f.hotes})]
    return sorted(liees_, key=lambda f: f.id), None


def a_revoir(fiche, aujourdhui):
    return (aujourdhui - fiche.revue).days > JOURS_REVUE
