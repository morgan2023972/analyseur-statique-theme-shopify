"""Vidéo du rapport client : ses données (video-v1), puis sa fabrication par `scanner-boutique video`, en arrière-plan.

Les données viennent du même calcul que la version client (client.Rapport) : mêmes nombres, mêmes noms, rien de plus.
Tout reste sur ce poste. La voix est un dossier d'enregistrements dans les données, jamais dans l'outil."""
import json
import os
import shutil
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path

from . import client, exports, outils, scanner, stockage, visite

DOSSIER_VOIX = "voix"  # <données>/voix/<clé>.wav ; facultatif, jamais créé par l'outil
DUREE_MAX = 20 * 60  # secondes ; une minute en général, 7 mesurées sur un PC lent à court de mémoire
BALISE_COMMUNE = "Google Tag Manager ou Google Analytics 4."  # le seul groupe de plusieurs outils : même ordre que le rapport
TROP_ANCIEN = "scanner-boutique est trop ancien pour la vidéo : mettez-le à jour (voir README)"


# ---------- données video-v1 (tests/fixtures/contrat-video-v1/CONTRAT.md) ----------

def _priorite(groupe):
    return min(outils.RANG_PRIORITE[e.priorite] for e in groupe)


def _description(groupe):
    return groupe[0].description if len(groupe) == 1 else BALISE_COMMUNE


def donnees(entree, ann, vue, echec):
    r = client.Rapport(entree, ann, vue, echec)
    theme = "non_fait" if not r.theme else "partiel" if entree.analyse["non_analyses"] else "fait"
    d = {"schema": "video-v1", "boutique": client.nom_boutique(entree.rapport),
         "date": client.date_lettres(entree.rapport["date"]), "fictif": False,
         "verifications": {"theme": theme, "avant": "non_fait", "refus": "non_fait"}, "pages": None, "apres_refus": None}
    a_confirmer = r.sections["a-confirmer"]
    if vue is None:
        avant, autres = [[e] for e in r.a_corriger], []
    else:
        d["verifications"].update(avant="fait", refus="fait" if r.refus_teste else "non_fait")
        d["pages"] = {"visitees": len(r.pages), "non_visitees": [
            visite.LIBELLES_PAGES[p["role"]].lower() for p in visite.pages_de(r.scan) if p["statut"] != "fait"]}
        if any(r.rempli.values()):
            d["pages"]["ajout"] = True
        avant = r.actifs
        montres = {e.outil.cle for e in r.vus} | {e.outil.cle for g in r.seulement_apres for e in g}
        autres = [e for e in r.sections["a-corriger"] if e.outil.cle not in montres]  # constat du bandeau compris
        a_confirmer = [e for e in a_confirmer if e.outil.cle not in montres]
        if r.refus_teste:
            reviennent = [g for g in r.actifs if client.groupe_revient(g)] + r.seulement_apres
            d["apres_refus"] = {
                "reviennent": [client.nom_court(g) for g in sorted(reviennent, key=_priorite)],
                "contactes": sum(map(client.groupe_contacte, r.actifs)),
                "services": sum(client.groupe_revient([e]) or client.groupe_contacte([e]) for e in r.a_identifier)}
    d["avant"] = [{"nom": client.nom_court(g), "description": _description(g)} for g in sorted(avant, key=_priorite)]
    d.update(autres_a_corriger=len(autres), a_confirmer=len(a_confirmer), a_identifier=len(r.a_identifier),
             bandeau_a_confirmer=vue is None and bool(a_confirmer)
             and all(outils.attend_le_bandeau(e.outil) for e in a_confirmer))
    return d


# ---------- fabrication ----------

@dataclass
class Video:
    dossier: Path  # le rapport
    en_cours: bool = True
    fichier: Path | None = None
    message: str = ""  # raison de l'échec
    avertissements: list = field(default_factory=list)
    sans_voix: bool = False


class Videos:
    """Une fabrication à la fois ; `courante` est la dernière lancée."""

    def __init__(self, dossier_donnees, commande, verrou, maintenant):
        self.donnees, self.commande = Path(dossier_donnees), scanner.decouper(commande or scanner.COMMANDE)
        self.verrou, self.maintenant = verrou, maintenant
        self.courante = None
        self._place = threading.Lock()  # protège `courante`, `_processus` et `_arret`
        self._processus = None
        self._arret = False

    @property
    def dossier_voix(self):
        return self.donnees / DOSSIER_VOIX

    def demarrer(self, dossier, contenu):
        """Lance la vidéo de ce rapport ; False si une autre est en cours."""
        with self._place:
            if self.courante is not None and self.courante.en_cours:
                return False
            v = self.courante = Video(Path(dossier))
        threading.Thread(target=self._suivre, args=(v, contenu), daemon=True).start()
        return True

    def arreter(self):
        with self._place:
            self._arret = True
            if self._processus is not None:
                self._processus.terminate()

    def _suivre(self, v, contenu):
        try:
            self._fabriquer(v, contenu)
        except Exception as e:  # une vidéo ne doit jamais faire tomber l'interface
            v.message = f"{type(e).__name__} : {e}"
        finally:
            v.en_cours = False

    def _fabriquer(self, v, contenu):
        programme = shutil.which(self.commande[0])
        if programme is None:
            v.message = scanner.ABSENT
            return
        travail = stockage.dossier_de_travail(self.donnees)  # purgé au démarrage suivant si l'interface est tuée
        try:
            entree, sortie = travail / "donnees.json", travail / "video.mp4"
            entree.write_bytes((json.dumps(contenu, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            v.sans_voix = not self.dossier_voix.is_dir()
            voix = [] if v.sans_voix else ["--voix", str(self.dossier_voix)]
            code, erreurs = self._executer([programme, *self.commande[1:], "video", str(entree), str(sortie), *voix])
            lignes = [l.strip() for l in erreurs.splitlines() if l.strip()]
            if code is None:
                v.message = (f"fabrication arrêtée après {DUREE_MAX // 60} minutes : l'ordinateur manque sans doute de mémoire ; "
                             "fermez les autres applications, puis recommencez")
            elif code != 0 or not sortie.is_file():
                derniere = (lignes or ["aucun message"])[-1].removeprefix("erreur : ")
                v.message = TROP_ANCIEN if "unrecognized arguments" in derniere else derniere
            else:
                v.avertissements = [l.removeprefix("attention : ") for l in lignes if l.startswith("attention : ")]
                v.fichier = exports.ranger_video(v.dossier, sortie, self.maintenant(), self.verrou)
        finally:
            shutil.rmtree(travail, ignore_errors=True)

    def _executer(self, commande):
        """(code ou None si la durée maximale est dépassée, erreurs)."""
        env = dict(os.environ, PYTHONUTF8="1")
        env.pop(scanner.VARIABLE_MOT_DE_PASSE, None)
        with self._place:
            if self._arret:
                return 2, "interface arrêtée"
            p = self._processus = subprocess.Popen(commande, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                   stderr=subprocess.PIPE, env=env)
        try:
            _, erreurs = p.communicate(timeout=DUREE_MAX)
            code = p.returncode
        except subprocess.TimeoutExpired:
            p.kill()
            _, erreurs = p.communicate()
            code = None
        finally:
            with self._place:
                self._processus = None
        return code, erreurs.decode("utf-8", "replace")
