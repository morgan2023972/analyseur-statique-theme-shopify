from dataclasses import dataclass

CONDITIONNE = "conditionne"
NON_CONDITIONNE = "non_conditionne"
INCONNU = "tiers non identifié"
GOOGLE_NON_IDENTIFIE = "Google (balise non identifiée)"
GOOGLE_ADS = "Google Ads"
BIBLIOTHEQUE = "bibliothèque (CDN public)"
CMP_COOKIEBOT = "CMP (Cookiebot)"
CMP_ONETRUST = "CMP (OneTrust)"
CMPS = frozenset({CMP_COOKIEBOT, CMP_ONETRUST})  # script de la CMP elle-même : listé, hors code 1
HORS_CODE_1 = frozenset({BIBLIOTHEQUE}) | CMPS  # bibliothèques sur CDN public et scripts de CMP
APP_CMP = "app_cmp_a_verifier"
CMP_AUTO = "cmp_auto_a_verifier"  # (d) : après uc.js de Cookiebot en blocage automatique
VIDEO_EXTERNE = "Vidéo externe (YouTube ou Vimeo)"  # filtre Shopify external_video_tag
CLIC_POUR_LIRE = "clic_pour_lire"  # vidéo en façade <deferred-media> > <template> : le lecteur se charge au clic
CLIC_POUR_LIRE_A_VERIFIER = "clic_pour_lire_a_verifier"  # façade incertaine (template seul, ou vidéo préparée hors template)
CHARGEMENT_DIFFERE_A_VERIFIER = "chargement_differe_a_verifier"  # iframe dont l'URL vidéo est dans un attribut data-*


@dataclass(frozen=True)
class Finding:
    fichier: str
    ligne: int
    url_ou_signature: str
    traceur: str
    statut: str
    condition: str | None = None  # APP_CMP, CMP_AUTO, CLIC_POUR_LIRE, CLIC_POUR_LIRE_A_VERIFIER ou CHARGEMENT_DIFFERE_A_VERIFIER
    noscript: bool = False  # pixel de secours <noscript> : jamais conditionné, absent du JSON

    def as_json(self):
        d = {"fichier": self.fichier, "ligne": self.ligne, "url_ou_signature": self.url_ou_signature,
             "traceur": self.traceur, "statut": self.statut}
        if self.condition is not None:
            d["condition"] = self.condition
        return d


@dataclass(frozen=True)
class Unanalyzed:
    fichier: str
    raison: str
