"""Catalogue des textes de la version client : catégories (risque et action), traceurs (nom affiché, catégorie,
description d'une ligne), situations et phrases générales. Textes validés : ne pas les reformuler.

Chaque traceur que l'outil peut nommer (detect.SIGNATURES, tracker_for_url, model) a une entrée dans TRACEURS : un test
(JG1) échoue sinon. `**mot**` s'affiche en gras dans la version client.
"""
from collections import namedtuple

Categorie = namedtuple("Categorie", "libelle pourquoi que_faire")
Traceur = namedtuple("Traceur", "nom categorie description")

CATEGORIES = {
    "publicite": Categorie(
        "Publicité et ciblage",
        "Cet outil dépose des cookies ou collecte des données de navigation pour mesurer ou cibler vos publicités. "
        "La loi (RGPD et directive ePrivacy, appliquées en France par la CNIL) impose d'obtenir l'accord du visiteur "
        "**avant** qu'il se déclenche.",
        "Cet outil doit attendre que le visiteur ait cliqué sur « Accepter » dans votre bandeau cookies."),
    "audience": Categorie(
        "Mesure d'audience",
        "Cet outil mesure la fréquentation de votre boutique. Seuls certains outils, configurés de façon très stricte, "
        "peuvent se passer de consentement ; ce n'est en général pas le cas de celui-ci.",
        "Cet outil doit attendre l'accord du visiteur, ou être remplacé par une solution de mesure qui en est dispensée."),
    "sessions": Categorie(
        "Enregistrement de sessions",
        "Cet outil enregistre ce que fait le visiteur sur la page (clics, défilement, parfois saisies). C'est une "
        "collecte poussée qui exige le consentement préalable.",
        "Cet outil doit attendre l'accord du visiteur, et ses réglages de confidentialité doivent être vérifiés."),
    "emailing": Categorie(
        "Marketing par e-mail",
        "Cet outil suit la navigation pour personnaliser vos e-mails et vos relances. Ce suivi demande le consentement "
        "préalable.",
        "Le suivi de navigation doit attendre l'accord du visiteur ; vos inscriptions à la newsletter ne sont pas "
        "concernées."),
    "balises": Categorie(
        "Gestionnaire de balises",
        "Cet outil sert à charger d'autres outils (statistiques, publicité). Il n'est pas un traceur en soi, mais tout "
        "ce qu'il charge part sans attendre le consentement s'il n'est pas configuré pour l'attendre.",
        "Le gestionnaire et les outils qu'il contient doivent attendre l'accord du visiteur ; son contenu doit être "
        "vérifié."),
    "inconnu": Categorie(
        "Outil tiers non identifié",
        "Votre boutique charge un service extérieur que l'outil ne sait pas nommer. Il peut s'agir d'un service "
        "nécessaire (paiement, sécurité) ou d'un traceur.",
        "Ce service doit être identifié : selon son rôle, il devra attendre l'accord du visiteur ou pourra être "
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

# Services que seul le scanner de boutique sait nommer (visite) : outils de bandeau et bibliothèques publiques.
VISITE = {
    **{nom: Traceur(nom, "bandeau", "Votre outil de bandeau cookies.")
       for nom in ("Didomi", "Usercentrics", "iubenda", "Pandectes")},
    **{nom: Traceur(nom, "technique", "Bibliothèque de code hébergée sur un serveur public.")
       for nom in ("jQuery", "cdnjs", "jsDelivr", "unpkg", "Google Hosted Libraries")},
    "Google Fonts": Traceur("Google Fonts", "technique", "Polices de caractères hébergées par Google."),
}

SITUATIONS = {
    "avant": "Se déclenche avant le consentement",
    "confirmer": "Probablement bloqué par votre bandeau, à confirmer",
    "attend": "Attend le consentement",
    "clic": "Se lance seulement quand le visiteur clique",
}

RESUME_UN = "Sur votre thème, **{n} outil** se déclenche avant que le visiteur ait donné son accord."
RESUME_PLUSIEURS = "Sur votre thème, **{n} outils** se déclenchent avant que le visiteur ait donné son accord."
RESUME_ZERO = "Aucun outil de suivi ne se déclenche avant l'accord du visiteur dans le code de votre thème."
PROCHAINE_ETAPE = ("Ces corrections demandent d'intervenir dans le code de votre thème et dans vos réglages. Je peux les "
                   "prendre en charge et vérifier ensuite qu'elles fonctionnent : contactez-moi pour un devis.")
PORTEE = ("Ce diagnostic porte sur le code de votre thème Shopify. Il ne couvre pas les applications installées hors du "
          "thème, les pixels ajoutés dans l'espace “Événements clients”, ni le fonctionnement réel du bandeau sur la "
          "boutique en ligne. Il ne constitue pas un avis juridique.")

VERDICTS = ("a_corriger", "a_confirmer", "conforme", "exempte", "faux_positif")
PRIORITES = ("haute", "moyenne", "basse")
LIBELLES_VERDICT = {"a_corriger": "À corriger", "a_confirmer": "À confirmer", "conforme": "Conforme",
                    "exempte": "Exempté (nécessaire au fonctionnement)", "faux_positif": "Faux positif"}
LIBELLES_PRIORITE = {"haute": "Haute", "moyenne": "Moyenne", "basse": "Basse"}
MENTION_EXEMPTE = "Nécessaire au fonctionnement de la boutique : pas de consentement requis"
