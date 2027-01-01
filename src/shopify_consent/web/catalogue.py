"""Catalogue des textes de la version client : catégories (risque et action), traceurs (nom affiché, catégorie,
description d'une ligne), situations et phrases générales. Textes validés : ne pas les reformuler.

Chaque traceur que l'outil peut nommer (detect.SIGNATURES, tracker_for_url, model) a une entrée dans TRACEURS : un test
(JG1) échoue sinon. Dans la version client, `==mot==` est surligné et `**mot**` est en gras.
"""
from collections import namedtuple

Categorie = namedtuple("Categorie", "libelle pourquoi que_faire")
Traceur = namedtuple("Traceur", "nom categorie description")

CATEGORIES = {
    "publicite": Categorie(
        "Publicité et ciblage",
        "Ce type d'outil dépose des cookies ou collecte des données de navigation pour mesurer ou cibler vos publicités. "
        "La loi (RGPD et directive ePrivacy, appliquées en France par la CNIL) impose d'obtenir l'accord du visiteur "
        "avant qu'il se déclenche.",
        "Ce type d'outil doit ==attendre que le visiteur ait cliqué sur « Accepter »== dans votre bandeau cookies."),
    "audience": Categorie(
        "Mesure d'audience",
        "Ce type d'outil mesure la fréquentation de votre boutique. Seuls certains outils, configurés de façon très "
        "stricte, peuvent se passer de consentement ; ce n'est en général pas le cas de celui-ci.",
        "Il doit ==attendre l'accord du visiteur==, ou être remplacé par une solution de mesure qui en est dispensée."),
    "sessions": Categorie(
        "Enregistrement de sessions",
        "Ce type d'outil enregistre ce que fait le visiteur sur la page (clics, défilement, parfois saisies). C'est une "
        "collecte poussée qui exige le consentement préalable.",
        "Il doit ==attendre l'accord du visiteur==, et ses réglages de confidentialité doivent être vérifiés."),
    "emailing": Categorie(
        "Marketing par e-mail",
        "Ce type d'outil suit la navigation pour personnaliser vos e-mails et vos relances. Ce suivi demande le "
        "consentement préalable.",
        "Le suivi de navigation doit ==attendre l'accord du visiteur== ; vos inscriptions à la newsletter ne sont pas "
        "concernées."),
    "balises": Categorie(
        "Gestionnaire de balises",
        "Ce type d'outil sert à charger d'autres outils (statistiques, publicité). Il n'est pas un traceur en soi, mais "
        "tout ce qu'il charge part sans attendre le consentement s'il n'est pas configuré pour l'attendre.",
        "Le gestionnaire et les outils qu'il contient doivent ==attendre l'accord du visiteur== ; son contenu doit être "
        "vérifié."),
    "inconnu": Categorie(
        "Services à identifier",
        "Votre boutique contacte des services extérieurs que mon outil ne sait pas nommer. Il peut s'agir de services "
        "nécessaires (paiement, sécurité) ou de traceurs.",
        "Chaque service doit ==être identifié== : selon son rôle, il devra attendre l'accord du visiteur ou pourra être "
        "conservé tel quel."),
    "technique": Categorie(
        "Bibliothèque technique",
        "Fichier de code courant hébergé sur un serveur public (par exemple jQuery). Ce n'est pas un traceur.",
        "Rien d'obligatoire. (Annexe du rapport.)"),
    "bandeau": Categorie(
        "Votre bandeau cookies",
        "Script de votre outil de gestion du consentement : il doit se charger d'emblée pour afficher le bandeau.",
        "Rien à faire. (Annexe du rapport.)"),
    "video": Categorie(
        "Vidéo intégrée",
        "Le lecteur vidéo d'un service extérieur (YouTube, Vimeo) peut déposer des cookies et suivre le visiteur dès "
        "l'affichage de la page, avant son accord.",
        "La vidéo ne doit se charger qu'après l'accord du visiteur ou lorsqu'il clique pour la lire."),
}

# Catégories proposées pour un outil ajouté à la main.
CATEGORIES_MANUELLES = ("publicite", "audience", "sessions", "emailing", "balises", "video", "inconnu")

# Clé = nom du traceur tel que l'outil le donne. Pour « tiers non identifié » et « bibliothèque (CDN public) »,
# le nom affiché est calculé (le site) : il est vide ici.
TRACEURS = {
    "GA4": Traceur("Google Analytics 4", "audience", "Statistiques de visite de Google."),
    "Google Ads": Traceur("Google Ads", "publicite", "Mesure et ciblage de vos publicités Google."),
    "GTM": Traceur("Google Tag Manager", "balises", "Outil de Google qui charge d'autres outils de suivi."),
    "Google (balise non identifiée)": Traceur(
        "Balise Google", "balises",
        "Balise Google dont l'outil ne peut pas dire si elle sert aux statistiques ou à la publicité."),
    "Meta Pixel": Traceur("Pixel Meta (Facebook, Instagram)", "publicite",
                          "Mesure et ciblage de vos publicités Facebook et Instagram."),
    "TikTok": Traceur("Pixel TikTok", "publicite", "Mesure et ciblage de vos publicités TikTok."),
    "Pinterest": Traceur("Balise Pinterest", "publicite", "Mesure et ciblage de vos publicités Pinterest."),
    "Microsoft UET": Traceur("Balise Microsoft Advertising", "publicite",
                             "Mesure et ciblage de vos publicités Bing / Microsoft."),
    "Snapchat Pixel": Traceur("Pixel Snapchat", "publicite", "Mesure et ciblage de vos publicités Snapchat."),
    "Reddit Pixel": Traceur("Pixel Reddit", "publicite", "Mesure et ciblage de vos publicités Reddit."),
    "Taboola Pixel": Traceur("Pixel Taboola", "publicite", "Mesure de vos campagnes de contenus sponsorisés Taboola."),
    "Criteo OneTag": Traceur("Criteo", "publicite",
                             "Publicités de reciblage (produits vus, affichés sur d'autres sites)."),
    "Hotjar": Traceur("Hotjar", "sessions", "Enregistrement des visites et cartes de clics."),
    "Clarity": Traceur("Microsoft Clarity", "sessions",
                       "Enregistrement des visites et cartes de clics de Microsoft."),
    "Contentsquare": Traceur("Contentsquare", "sessions",
                             "Analyse du comportement des visiteurs (enregistrements, parcours)."),
    "Klaviyo": Traceur("Klaviyo", "emailing", "Suivi de navigation pour vos e-mails et relances de panier."),
    "tiers non identifié": Traceur("", "inconnu", "Service extérieur chargé par votre boutique."),
    "bibliothèque (CDN public)": Traceur("", "technique", "Bibliothèque de code hébergée sur un serveur public."),
    "CMP (Cookiebot)": Traceur("Cookiebot", "bandeau", "Votre outil de bandeau cookies."),
    "CMP (OneTrust)": Traceur("OneTrust", "bandeau", "Votre outil de bandeau cookies."),
    "YouTube": Traceur("YouTube", "video", "Lecteur vidéo YouTube intégré à vos pages."),
    "Vimeo": Traceur("Vimeo", "video", "Lecteur vidéo Vimeo intégré à vos pages."),
    "Vidéo externe (YouTube ou Vimeo)": Traceur("Vidéo YouTube ou Vimeo", "video",
                                                "Lecteur vidéo YouTube ou Vimeo intégré à vos pages."),
}

# Services que seul le scanner de boutique sait nommer (visite) : cookies de Shopify, outils de bandeau, bibliothèques.
VISITE = {
    "Shopify (statistiques)": Traceur("Shopify (statistiques)", "audience",
                                      "Cookies de Shopify qui mesurent les visites de votre boutique."),
    "Shopify (marketing)": Traceur("Shopify (marketing)", "publicite",
                                   "Cookies de Shopify qui attribuent les ventes à vos publicités et campagnes."),
    **{nom: Traceur(nom, "bandeau", "Votre outil de bandeau cookies.")
       for nom in ("Didomi", "Usercentrics", "iubenda", "Pandectes")},
    **{nom: Traceur(nom, "technique", "Bibliothèque de code hébergée sur un serveur public.")
       for nom in ("jQuery", "cdnjs", "jsDelivr", "unpkg", "Google Hosted Libraries")},
    "Google Fonts": Traceur("Google Fonts", "technique", "Polices de caractères hébergées par Google."),
}


def entree(nom):
    """Entrée d'un nom, que l'analyseur ou seul le scanner sache le donner ; None s'il est inconnu."""
    return TRACEURS.get(nom) or VISITE.get(nom)


# Constats sur le bandeau faits pendant la visite : une ligne à part, annotée comme un outil.
Constat = namedtuple("Constat", "nom description pourquoi que_faire verdict priorite")
CONSTATS_BANDEAU = {
    "aucun_bandeau": Constat(
        "Bandeau cookies absent",
        "Pendant la visite, aucun bandeau ne s'est affiché, alors que des outils de suivi ou des services "
        "extérieurs étaient actifs.",
        "Sans bandeau, le visiteur ne peut ni accepter ni refuser : son accord n'est jamais recueilli. La loi (RGPD et "
        "directive ePrivacy, appliquées en France par la CNIL) impose de le demander **avant** tout suivi.",
        "Votre boutique doit demander l'accord du visiteur avant tout suivi, et lui permettre de refuser aussi facilement "
        "que d'accepter.",
        "a_corriger", "haute"),
    "sans_refus": Constat(
        "Refus absent du premier écran du bandeau",
        "Pendant la visite, aucun choix de refus n'a été trouvé sur le premier écran du bandeau.",
        "La CNIL demande que refuser soit aussi simple qu'accepter. Si le visiteur doit ouvrir un second écran pour refuser, "
        "ce n'est pas le cas.",
        "Le premier écran du bandeau doit permettre de refuser aussi facilement que d'accepter.",
        "a_confirmer", "moyenne"),
}

SITUATIONS = {
    "avant": "Se déclenche avant le consentement",
    "confirmer": "Probablement bloqué par votre bandeau, à confirmer",
    "attend": "Attend le consentement",
    "clic": "Se lance seulement quand le visiteur clique",
}

RESUME_ZERO = "Aucun outil de suivi ne se déclenche avant l'accord du visiteur dans le code de votre thème."

CONTACT = "Pour en parler ou demander un devis, répondez à l'e-mail qui accompagne ce rapport."
# Prochaine étape par défaut : (sources du rapport, ce qu'il reste à faire) -> texte. CONTACT la termine toujours.
_ETAPE_PROSPECT = ("Cette visite montre ce qui se déclenche. Avec votre thème, je peux trouver d'où vient chaque outil, "
                   "chiffrer les corrections et les prendre en charge.")
_ETAPE_THEME = "La visite de votre boutique en ligne vérifiera ce qui se déclenche réellement."
_ETAPE_PROTEGEE = "Dès l'ouverture de votre boutique, je ferai la visite pour vérifier ce qui se déclenche réellement."
PROCHAINES_ETAPES = {cle: f"{texte}\n{CONTACT}" for cle, texte in {
    ("complet", "corrections"): "Ces corrections demandent d'intervenir dans votre thème et dans vos réglages. Je peux les "
                                "prendre en charge, puis refaire la visite pour vérifier qu'elles fonctionnent.",
    ("complet", "points"): "Je peux éclaircir avec vous les points à confirmer et les services à identifier, puis vous dire "
                           "s'il y a quelque chose à corriger.",
    ("complet", "rien"): "Je peux refaire la visite après un changement de thème, d'application ou de réglage, pour "
                         "vérifier que rien n'a changé.",
    ("prospect", "corrections"): _ETAPE_PROSPECT,
    ("prospect", "points"): _ETAPE_PROSPECT,
    ("prospect", "rien"): "Cette visite montre ce qui se déclenche. Avec votre thème, je peux chercher aussi les outils qui "
                          "ne se sont pas déclenchés sur les pages visitées.",
    ("theme", "corrections"): _ETAPE_THEME + " Je peux aussi prendre les corrections en charge.",
    ("theme", "points"): _ETAPE_THEME,
    ("theme", "rien"): _ETAPE_THEME,
    ("protegee", "corrections"): _ETAPE_PROTEGEE + " Je peux aussi prendre les corrections en charge avant l'ouverture.",
    ("protegee", "points"): _ETAPE_PROTEGEE,
    ("protegee", "rien"): _ETAPE_PROTEGEE,
}.items()}

INCOMPLET_UN = "{n} fichier de votre thème n'a pas pu être lu : ce diagnostic ne le couvre pas."
INCOMPLET_PLUSIEURS = "{n} fichiers de votre thème n'ont pas pu être lus : ce diagnostic ne les couvre pas."

# ---------- ce que le diagnostic ne couvre pas ----------

LIMITE_PIXELS = "Les pixels installés dans Shopify qui ne se sont pas déclenchés pendant la visite ne sont pas couverts."
LIMITE_PAGES = ("Le diagnostic visite la page d'accueil, une collection, une fiche produit et le panier vide, sans rien "
                "ajouter au panier ni passer commande. Les traceurs qui ne se déclenchent qu'au paiement, après un ajout au "
                "panier, dans le compte client ou sur d'autres pages ne sont pas couverts.")  # PD1 (V3.1d), mot pour mot
LIMITE_PAGES_AJOUT = (
    "Le diagnostic visite la page d'accueil, une collection, une fiche produit et le panier, après y avoir ajouté un "
    "article, sans passer commande. Les traceurs qui ne se déclenchent qu'au paiement, dans le compte client ou sur "
    "d'autres pages ne sont pas couverts.")  # AD4 (V3.1f), mot pour mot
LIMITE_AJOUT = {"avant_consentement": "L'ajout au panier n'a pas pu être vérifié avant l'accord du visiteur.",
                "apres_refus": "L'ajout au panier n'a pas pu être vérifié après le refus."}
LIMITE_PAGE_MANQUANTE = "Page non visitée cette fois : {pages}."
LIMITE_PAGES_MANQUANTES = "Pages non visitées cette fois : {pages}."
LIMITE_SANS_THEME = "Sans votre thème, je vois les outils qui se déclenchent, pas l'endroit d'où ils viennent."
LIMITES_THEME = ("Les applications et les pixels installés dans Shopify, hors du thème, ne sont pas couverts.",
                 "Le fonctionnement réel de votre bandeau n'a pas été vérifié : il le sera pendant la visite.")
# Début de la raison écrite par le scanner -> phrase du rapport client.
_RAISONS_AJOUT = (
    ("produit épuisé", "Le produit visité était épuisé, ou demandait de choisir une option."),
    ("aucun bouton", "Aucun bouton d'ajout n'a été reconnu sur la fiche produit."),
    ("aucune fiche produit", "Aucune fiche produit n'a pu être ouverte."),
    ("fiche produit non visitée", "Aucune fiche produit n'a pu être ouverte."),
    ("bouton recouvert", "Un élément de la page recouvrait le bouton, peut-être votre bandeau cookies."))


def raison_ajout(raison):
    return next((phrase for debut, phrase in _RAISONS_AJOUT if raison.startswith(debut)),
                "La boutique n'a pas confirmé l'ajout.")


# La même chose pour « il accepte » et « il change d'avis » (V3.1g du scanner).
_RAISONS_SCENARIO = (
    ("aucun bandeau", "Sans bandeau, il n'y a pas de choix à faire."),
    ("bouton d'acceptation", "Le bouton pour accepter n'a pas été reconnu avec certitude."),
    ("aucun moyen de changer d'avis", "Aucun lien pour changer d'avis n'a été trouvé sur la page d'accueil (à vérifier)."),
    ("refus global absent", "Les réglages s'ouvrent, mais sans bouton pour tout refuser d'un coup."),
    ("choix non conservé", "Le bandeau est revenu malgré le choix du visiteur."),
    ("le clic", "Le clic de la visite n'a pas abouti."))


def raison_scenario(raison):
    return next((phrase for debut, phrase in _RAISONS_SCENARIO if raison.startswith(debut)),
                "La visite n'a pas pu aller au bout de cette étape.")


LIMITE_JURIDIQUE = "Ce diagnostic est une analyse technique. Il ne constitue pas un avis juridique."

# ---------- visite qui n'a pas eu lieu : raison de visite-impossible.json (None : pas encore tentée) ----------

VisiteAbsente = namedtuple("VisiteAbsente", "examen etape")
VISITE_ABSENTE = {
    None: VisiteAbsente("Pas encore faite.", "Elle montrera ce qui se déclenche réellement pour un visiteur."),
    "protegee": VisiteAbsente(
        "Non faite : boutique protégée par un mot de passe.",
        "Votre boutique est protégée par un mot de passe. Je la visiterai dès son ouverture au public. Ne m'envoyez jamais "
        "votre mot de passe."),
    "injoignable": VisiteAbsente("Non faite : votre boutique n'a pas répondu.", "Votre boutique n'a pas répondu."),
    "anti_robot": VisiteAbsente("Non faite : votre boutique a refusé l'accès à mon outil de visite.",
                                "Votre boutique a refusé l'accès à mon outil de visite."),
    "delai": VisiteAbsente("Non faite : votre boutique a mis trop de temps à répondre.",
                           "Votre boutique a mis trop de temps à répondre."),
    "region_hors_pays": VisiteAbsente("Non faite : votre boutique n'a pas pu être vue depuis la France.",
                                      "Votre boutique n'a pas pu être vue depuis la France."),
    "incomplete": VisiteAbsente("Non faite : une page au moins n'a pas pu s'ouvrir.",
                                "La visite n'est pas allée au bout : une page au moins n'a pas pu s'ouvrir."),
}

VERDICTS = ("a_corriger", "a_confirmer", "a_identifier", "conforme", "exempte", "faux_positif")
PRIORITES = ("haute", "moyenne", "basse")
LIBELLES_VERDICT = {"a_corriger": "À corriger", "a_confirmer": "À confirmer",
                    "a_identifier": "À identifier", "conforme": "Conforme",
                    "exempte": "Exempté (nécessaire au fonctionnement)", "faux_positif": "Faux positif"}
LIBELLES_PRIORITE = {"haute": "Haute", "moyenne": "Moyenne", "basse": "Basse"}
MENTION_EXEMPTE = "Nécessaire au fonctionnement de la boutique : pas de consentement requis"
