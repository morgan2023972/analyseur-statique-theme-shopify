---
name: ajouter-traceur
description: Ajoute un traceur (analytics, pixel, heatmap, tag manager) à l'analyseur shopify-consent de bout en bout, sans question à l'utilisateur. À utiliser pour « ajoute le traceur X », « détecte X », « supporte X », « reconnais X comme traceur » : source officielle, signatures, tests rouges commités, implémentation, README.
---

# Ajouter un traceur

Recette autonome. Ne pose AUCUNE question à l'utilisateur : toute ambiguïté se tranche par la règle la plus prudente (ne rien inventer, ne détecter que ce que la source officielle prouve) et se note dans le compte rendu. Respecte CLAUDE.md (tests commités avant l'implémentation, `tests/` jamais modifié après son commit, `--no-verify` interdit).

`<Traceur>` = nom d'affichage ; `<nom>` = ce nom d'affichage en entier, en minuscules et sans espaces (`contentsquare` ; voir la règle du nom du fichier de tests en §0).

## 0. Préparation
- `python scripts/installer_hook.py`, SAUF si la variable d'environnement `GITHUB_ACTIONS` vaut `true` (CI de l'usine) : le workflow a déjà installé le hook, ne pas relancer `installer_hook`.
- En CI (`GITHUB_ACTIONS` vaut `true`), la branche `factory/issue-<n>` est déjà créée par le workflow depuis master à jour, et l'agent est déjà dessus : ne créer ni ne changer de branche.
- Nom du fichier de tests (règle exacte du hook, à appliquer dès la première écriture) : `tests/test_traceur_<nom>.py`, où `<nom>` est le nom d'affichage complet du traceur, tel qu'écrit dans le sujet du commit « tests: ajouter <Traceur> », en minuscules et sans espaces (« Exemple Pixel » → `tests/test_traceur_exemplepixel.py`, pas `test_traceur_exemple.py`). Écrire le fichier directement sous ce nom : `git mv`, `git rm` et `rm` sont refusés en CI, un fichier mal nommé resterait dans le dépôt.
- `git status` doit être propre ; sinon s'arrêter et le signaler (le hook refuse un arbre sale).
- Commandes : une seule commande par appel Bash, sous la forme exacte autorisée, sans `|`, `;`, `&&`, boucle ni variable shell, sans `cd` ni redirection.
- Lire `src/shopify_consent/detect.py` (`SIGNATURES`, `tracker_for_url`, `PRIVACY_CALLS`), `src/shopify_consent/web/catalogue.py` (`TRACEURS`, `CATEGORIES`) et `tests/test_acceptance_v13.py` + `tests/fixtures/k1_inline` à `k4_src_majuscules` : ce sont les modèles.
- Si `<Traceur>` figure déjà dans `SIGNATURES` ou dans `tracker_for_url`, S'ARRÊTER sans rien créer ni commiter : compte rendu « déjà détecté » (avec la ligne trouvée).

## 1. Source officielle (obligatoire)
- Si l'issue ou la demande donne une URL, la lire ; sans URL fournie, chercher soi-même la page officielle qui contient le snippet : `WebSearch` (nom de l'éditeur + « install pixel/tag/snippet »), puis `WebFetch` sur les pages du domaine de l'éditeur. Noter chaque URL essayée.
- Trouver la documentation d'installation sur le domaine de l'éditeur lui-même (son site ou son centre d'aide). Les guides tiers (blogs, agences, forums, Stack Overflow, intégrateurs, annuaires) sont INTERDITS comme source.
- WebFetch ne sert qu'à chercher (trouver la bonne page) : il résume, il ne donne jamais le texte exact. Pour lire une page, lancer `python scripts/lire_page.py <url>` : sa sortie est le texte exact de la page (code 2 : URL refusée, 404, délai dépassé, page sans texte ; ce code 2 compte comme une page essayée). Une URL par appel ; la sortie se lit en entier, jamais filtrée par grep, head ou tail.
- Si la page montre le snippet comme une chaîne JSON échappée (exemple de réponse d'API), lancer `python scripts/lire_page.py <url> --chaine-json <clé>` : l'outil décode lui-même la chaîne, ne la décode pas à la main.
- Si le texte est vide, ressemble à un chargement JavaScript (« Loading », page quasi vide) ou si `lire_page.py` répond « page sans texte », réessayer la même URL avec `--navigateur` (`python scripts/lire_page.py <url> --navigateur`, avec ou sans `--chaine-json <clé>`) : la page est lue dans Chromium, JavaScript exécuté. Un 401/403 reste un échec (aucun contournement) ; il compte comme une page essayée.
- Un PDF officiel se lit comme une page : `python scripts/lire_page.py <url du PDF>`, sans `--navigateur` (qui ne lit pas les PDF) ; un PDF scanné, corrompu ou sans texte donne le code 2 : page essayée, à compter et à lister comme les autres.
- Relever : l'URL, la date affichée sur la page (« mis à jour le… » ; à défaut écrire « date non affichée », jamais la date du jour) et le snippet d'installation, recopié depuis la sortie de `lire_page.py` telle quelle : jamais retapé, reformaté ni complété de mémoire.
- Méthode de recherche, à suivre dans cet ordre : 1. la documentation développeur de l'éditeur ; 2. son centre d'aide ; 3. les liens des pages déjà lues : `python scripts/lire_page.py <url> --liens` affiche les liens de la page (`URL<TAB>texte du lien`, avec `--navigateur` si la page est rendue en JavaScript).
- Suivre un lien du domaine de l'éditeur si l'un des mots pixel, install, base code, manual, event ou setup (casse ignorée) figure dans le texte du lien ou dans son URL. Le domaine de l'éditeur est son domaine principal ET les domaines des pages officielles déjà lues (par exemple un centre d'aide sur un domaine séparé).
- Une page lue est une URL passée à `lire_page.py`, code 2 compris (page essayée) ; relire une page déjà lue avec `--liens` ne la compte pas une seconde fois.
- Documentation développeur : pour un traceur réel, ne pas conclure `bloqué` « source introuvable » sans avoir essayé au moins une page de documentation développeur de l'éditeur ; le commentaire la liste (provenance, raison du rejet) et distingue les pages refusées (401/403) des pages lues sans snippet. Si toutes les pages lues sont refusées (401/403), essayer quand même au moins une page de documentation développeur ou d'API de l'éditeur, trouvée par `WebSearch` : par exemple un sous-domaine `developers.`, `docs.` ou `api.`, mais elle peut aussi être sur un autre domaine ou sous un chemin comme `/developers/`. Si elle est lisible, suivre ses liens avec `--liens`.
- Rejeu : un commentaire `bloqué` déjà présent sur l'issue (écrit lors d'un blocage précédent) n'est pas une preuve. Refaire toute la méthode de recherche ci-dessus ; ne citer, ne reprendre et ne déclarer « toujours valable » aucune conclusion ni liste d'un commentaire précédent. Relire, avec l'outil actuel, chaque URL qui avait donné un code ≠ 0 lors du blocage précédent ; le nouveau commentaire donne pour chacune le résultat de cette relecture (code et raison). Une page relue qui échoue encore reste listée avec son nouveau code et sa raison ; la règle des 8 pages s'applique toujours.
- Aucun message de commit ne contient de mot-clé de fermeture (Closes, Fixes, Resolves) suivi d'un numéro : seul `pr-body.md` porte « Closes #n » (le hook refuse un tel message, et la sortie de tests qu'il recopie est neutralisée).
- Ne conclure « pas de source officielle » qu'après au moins 8 pages lues, dont au moins 3 atteintes par lien (introuvable, derrière login, snippet absent, page illisible). Traceur inventé : `bloqué` immédiat seulement après au moins 3 recherches distinctes sans aucun domaine officiel identifié ; le commentaire cite ces recherches ; sinon la règle des 8 pages s'applique. Alors S'ARRÊTER : ne créer aucun fichier, ne rien commiter, rendre le compte rendu « pas de source officielle » qui liste chaque page lue avec sa provenance (recherche, ou lien depuis <URL>) et la raison du rejet, donc toutes les URL essayées (toutes les URL essayées, même celles qui échouent). En CI, ce compte rendu est le commentaire de l'issue, suivi du label `bloqué`.

## 2. Signatures
Deux sources de détection dans `detect.py`, à décider séparément :
- **Domaine de chargement** (obligatoire), pris dans le snippet officiel, casse ignorée (`ignorer_casse=True`). Prendre le nom d'hôte le plus spécifique qui apparaît dans le snippet (ex. `t.contentsquare.net`), pas un domaine racine plus large qui attraperait d'autres produits de l'éditeur.
- Si le domaine retenu est déjà attribué à un autre traceur (présent dans `SIGNATURES` ou `tracker_for_url`, ou recouvert par une de leurs signatures), S'ARRÊTER et le signaler, sans rien créer ni commiter.
- **Appel inline** (optionnel) : seulement s'il est distinctif (peu probable dans du code non lié au traceur) ET présent tel quel dans le snippet officiel. Casse sensible (`ignorer_casse=False`). Un nom générique (`track(`, `init(`, `push(`) n'est pas distinctif : ne pas le retenir.
- Ambiguïté (plusieurs domaines, doute sur le caractère distinctif) : retenir uniquement ce qui est certain.
- Expliquer chaque choix en UNE ligne dans le compte rendu.

## 3. Tests : commit « tests: ajouter <Traceur> »
Fixtures et fichier de test s'écrivent avec l'outil Write (un appel par fichier), jamais par un script, un heredoc, un printf ou un générateur.

La fixture 1 est toujours le snippet officiel recopié tel quel. Une fixture adaptée (les autres, quand le snippet ne peut pas servir tel quel) est permise si elle est marquée « adaptée » avec sa raison, dans un commentaire de la fixture ET dans le corps de la PR (« Fixtures adaptées : <nom> : <raison> »).

Créer 4 fixtures sur le modèle de k1–k4, chacune `tests/fixtures/<nom>_N_.../layout/theme.liquid` au même gabarit (doctype, `<head>`, `{{ content_for_layout }}`). Chaque test exige EXACTEMENT 1 trouvaille, avec `traceur == "<Traceur>"` :
1. `<nom>_1_inline` : le snippet officiel inline, tel que copié. Attendu : exactement 1 trouvaille, traceur `<Traceur>`, statut `non_conditionne`, code 1.
2. `<nom>_2_src` : balise `<script src="…">` avec le domaine de chargement (protocole-relatif si le snippet officiel l'est). Attendu : exactement 1 trouvaille, traceur `<Traceur>`, statut `non_conditionne`, code 1.
3. `<nom>_3_inline_consent` : `window.Shopify.customerPrivacy.analyticsProcessingAllowed();` AVANT le snippet, dans le même bloc `<script>`. Attendu : exactement 1 trouvaille, traceur `<Traceur>`, statut `conditionne`, code 0.
4. `<nom>_4_src_majuscules` : comme 2 avec le domaine en MAJUSCULES. Attendu : exactement 1 trouvaille, traceur `<Traceur>`, statut `non_conditionne`, code 1.

Écrire `tests/test_traceur_<nom>.py` sur le modèle de `test_acceptance_v13.py` (fixtures `run` et `fx` de conftest ; `--json` ; `len(trouvailles) == 1`, `traceur`, `url_ou_signature`, `statut`, code de sortie ; encodage UTF-8 et fins de ligne LF explicites si une sortie fixe est comparée). Si l'inline n'a pas de signature d'appel retenue, `url_ou_signature` attendu = le domaine.

Puis :
- `python -m pytest tests/test_traceur_<nom>.py -v` : les 4 tests doivent être ROUGES (échec d'assertion, pas erreur d'import ou de fixture manquante). Sinon S'ARRÊTER, ne pas commiter, signaler.
- `git add tests/` puis `git commit -m "tests: ajouter <Traceur>"`. Le hook relance `tests/test_traceur_<nom>.py` (`<nom>` = nom du traceur en minuscules, sans espaces) : il REFUSE le commit si le fichier n'existe pas, si un seul test est vert ou si pytest ne sort pas en échec d'assertion (erreur d'import, de fixture, aucun test collecté). Sinon il ajoute la sortie pytest brute à la fin du message du commit. Noter le hash ; la sortie rouge se lit avec `git log -1 --format=%B <hash>`, non reformulée.
- Dès ce commit : `tests/` est gelé. Si un test paraît faux, s'arrêter et signaler.

## 4. Implémentation : commit « feat: traceur <Traceur> »
- `src/shopify_consent/detect.py` : ajouter le tuple dans `SIGNATURES` (après le dernier traceur, ordre d'affichage) ET la branche correspondante dans `tracker_for_url()` (comparaison sur `url.lower()`). Rien d'autre dans ce fichier.
- `src/shopify_consent/web/catalogue.py` : ajouter l'entrée du traceur dans `TRACEURS`, clé = nom d'affichage exact de `SIGNATURES` ; valeur `Traceur("<nom affiché au client>", "<catégorie>", "<description d'une ligne>")`. Catégorie parmi celles de `CATEGORIES` (publicite, audience, sessions, emailing, balises). Texte simple, sans jargon, sans conclusion juridique, sans méthode de correction. Le test JG1 de `tests/test_web_v28.py` échoue sans cette entrée.
- `README.md` : ajouter le traceur à la liste « Traceurs nommés », à la règle des signatures inline, et sa source officielle (URL + date affichée). Toute limite connue (ex. appel inline non retenu, traceur chargé via un autre) va dans « Limites connues ».
- Vérifier : `python -m pytest -v` entièrement vert.
- `git add src README.md` puis `git commit -m "feat: traceur <Traceur>"`. Le hook (verifier.py) doit l'accepter.

## 5. Si le hook ou une commande refuse
- Lire le message. Corriger UNIQUEMENT `src/` ou `README.md`, re-indexer, recommitter.
- Après 2 refus : S'ARRÊTER et signaler (messages du hook inclus).
- Ne jamais modifier un test après son commit ; ne jamais utiliser `--no-verify` ni `-n`.
- Commande refusée par les permissions : essayer d'abord la forme exacte autorisée, sans variante. Si une commande nécessaire reste refusée, S'ARRÊTER : en CI, commenter l'issue en citant la commande refusée telle quelle, puis poser le label `bloqué`. Ne jamais terminer par un simple texte (ni demande d'autorisation) : personne ne le lit.

## 6. Compte rendu (format fixe)
1. Source : URL, date affichée, provenance (« recherche » ou « lien depuis <URL> »), snippet tel que copié. En CI, le corps de la PR reprend l'URL, la date affichée et la provenance.
   En CI, le corps de la PR s'écrit avec l'outil Write dans `pr-body.md` (à la racine), jamais en ligne de commande ; la PR s'ouvre avec exactement `gh pr create --head factory/issue-<n> --fill-first --body-file pr-body.md` (le titre vient du premier commit). Ne jamais ajouter `pr-body.md` à un commit. Aucun message de commit ne contient de mot-clé de fermeture (Closes, Fixes, Resolves) suivi d'un numéro : seul `pr-body.md` porte « Closes #n ». Le corps liste aussi les fixtures adaptées (« Fixtures adaptées : <nom> : <raison> », ou « aucune »).
2. Signatures retenues et pourquoi (une ligne chacune), plus les ambiguïtés tranchées, et l'entrée du catalogue (nom affiché, catégorie, description).
3. Hash des deux commits (`tests: ajouter …`, `feat: traceur …`).
4. Tests rouges après le commit `tests:` : la sortie pytest brute que le hook a ajoutée au message du commit (`git log -1 --format=%B <hash>`), non reformulée.
5. Sortie complète de `python scripts/verifier.py <hash du commit tests: ajouter …>` (code attendu 0), non reformulée. Sauf si `GITHUB_ACTIONS` vaut `true` : en CI, ne pas lancer verifier.py complet (la CI de la PR le lance) ; écrire « CI de la PR » à la place.
