# shopify-consent

Analyseur statique de thème Shopify : signale les scripts tiers chargés sans condition de consentement.

## Commandes

- Tests : `python -m pytest -v`
- Lancement sans installation : `PYTHONPATH=src python -m shopify_consent <dossier_thème> [--json]`
- Lancement installé : `pip install .` puis `shopify-consent <dossier_thème> [--json]`
- Interface web locale (V2.7) : `PYTHONPATH=src python -m shopify_consent.web [--donnees <dossier>] [--scanner <commande>] [--port <n>] [--sans-navigateur]`

## Contraintes techniques

- Python 3.11+, bibliothèque standard uniquement ; pytest en dépendance de dev.
- L'analyse du thème se fait sans accès réseau et sans exécuter de JS. Le réseau ne sert qu'au scanner de boutique, programme externe que l'interface web lance à la demande explicite de l'utilisateur, jamais importé.
- Sortie déterministe.

## Codes de sortie

- 0 : rien à signaler (les scripts conditionnés ne comptent pas)
- 1 : au moins un script non conditionné, hors bibliothèques sur CDN public et scripts de CMP
- 2 : analyse impossible ou incomplète (le code 2 prime sur le 1)

## Règles de méthode

- Plan d'abord : rien n'est codé avant validation.
- Tests commités AVANT l'implémentation, dans un commit séparé.
- Après ce commit, ne jamais modifier `tests/` ni `tests/fixtures/` ; si un test semble faux, s'arrêter et le signaler.
- Compte rendu : hash des commits, `git diff --stat`, sortie de tests jamais reformulée.
- Toute limite connue va dans « Limites connues » du README.
- Ne jamais lancer scripts/verifier.py complet en local : se fier au hook rapide, puis suivre la CI avec `gh run watch` jusqu'au vert.
- Le hook ne lance que les tests de la version et le noyau. Après chaque push : `gh run watch` jusqu'au vert ; un push rouge se corrige par un nouveau commit, jamais par un contournement.
- À partir de la V1.3, scripts/verifier.py et pyproject.toml sont protégés comme tests/ : ne les modifie qu'au commit de tests.
- Un test qui compare une sortie fixe son encodage et ses fins de ligne, y compris l'encodage de sortie d'un sous-processus Python (`PYTHONUTF8=1`).
- La référence de verifier.py est toujours le dernier commit tests: de la version, jamais HEAD d'un commit d'implémentation.
- Installe le hook avec `python scripts/installer_hook.py` avant de travailler.
- Ne jamais contourner le hook (--no-verify interdit).
- Un test ne suppose jamais un ordre que le critère ne fixe pas.
- Tout traceur que l'outil sait nommer a une entrée dans `src/shopify_consent/web/catalogue.py` (nom affiché au client, catégorie, description d'une ligne), ajoutée dans le commit `feat:` avec `src/` : le test JG1 de `tests/test_web_v28.py` échoue sinon. Textes simples, sans jargon ni méthode de correction.
- Un test d'étape de workflow exécute son bloc `run:` sous le shell de GitHub (bash -eo pipefail, lancé avec `--noprofile --norc`) avec de faux outils en tête du PATH, pas seulement sa logique Python.
- Un message de commit ne contient jamais un mot-clé de fermeture (close, fix, resolve et leurs formes, avec `#n` ou `propriétaire/dépôt#n`) suivi d'un numéro d'issue réel : GitHub ferme l'issue au push sur master. Le hook commit-msg refuse un tel message, quel que soit le préfixe, et neutralise ceux de la sortie pytest qu'il recopie pour `tests: ajouter` (le dièse devient `＃`). Dans un exemple de test, utiliser 99999 ou 0 ; avant tout commit dont le message recopie une sortie de tests, vérifier par recherche qu'aucun n'y figure.

## Agent dans la CI (usine)

- Quand tu tournes dans `factory.yml` (issue labellisée `factory`), le label vaut validation du plan : ne pose aucune question.
- La branche `factory/issue-<n>` est créée par le workflow depuis master à jour, et tu es déjà dessus : ne crée ni ne change de branche.
- Lance une seule commande par appel Bash, sous la forme exacte autorisée : sans `|`, `;`, `&&`, boucle ni variable shell. La sortie de `lire_page.py` se lit en entier, jamais filtrée par grep ou head.
- Fixtures et tests s'écrivent avec l'outil Write, jamais par un script, un heredoc ou un générateur.
- La fixture 1 est toujours le snippet officiel recopié tel quel. Une fixture adaptée (une autre, quand le snippet ne peut pas servir tel quel) est permise si elle est marquée « adaptée » avec sa raison, dans un commentaire de la fixture ET dans le corps de la PR (« Fixtures adaptées : <nom> : <raison> »).
- Commande refusée : essaie la forme exacte autorisée. Si une commande nécessaire reste refusée, commente l'issue en citant la commande refusée, puis pose `bloqué`. Ne termine jamais par un simple texte.
- Pousse uniquement `factory/issue-<n>`, jamais `master`. Une PR « Closes #n » : un commit `tests:` puis un commit `feat:` (`src/` et `README.md` seulement), rien d'autre.
- Le corps de la PR s'écrit avec l'outil Write dans `pr-body.md` (racine du dépôt), jamais en ligne de commande, puis `gh pr create --head factory/issue-<n> --fill-first --body-file pr-body.md`, exactement : le titre vient du premier commit. Ne jamais ajouter `pr-body.md` à un commit.
- Après `gh pr create`, active la fusion automatique avec exactement `gh pr merge --auto --rebase factory/issue-<n>` ; aucune autre forme de `gh pr merge`. Seuls `tests/`, `src/` et `README.md` passent le check `garde-chemins` : tout autre chemin (CLAUDE.md compris) rend la PR rouge.
- Le workflow a déjà lancé `installer_hook` : ne le relance pas.
- Sans URL dans l'issue, cherche toi-même la page officielle (WebSearch puis WebFetch), dans cet ordre : 1. la documentation développeur de l'éditeur ; 2. son centre d'aide ; 3. les liens des pages déjà lues : `python scripts/lire_page.py <url> --liens` affiche les liens de la page (`URL<TAB>texte du lien`, avec `--navigateur` si la page est rendue en JavaScript).
- Suis un lien du domaine de l'éditeur si l'un des mots pixel, install, base code, manual, event ou setup (casse ignorée) figure dans le texte du lien ou dans son URL. Le domaine de l'éditeur est son domaine principal ET les domaines des pages officielles déjà lues (par exemple un centre d'aide sur un domaine séparé).
- Une page lue est une URL passée à `lire_page.py`, code 2 compris (page essayée) ; relire une page déjà lue avec `--liens` ne la compte pas une seconde fois. `bloqué` pour une source introuvable seulement après au moins 8 pages lues, dont au moins 3 atteintes par lien.
- Traceur inventé : `bloqué` immédiat seulement après au moins 3 recherches distinctes sans aucun domaine officiel identifié ; le commentaire cite ces recherches. Sinon la règle des 8 pages s'applique.
- Le commentaire `bloqué` liste chaque page lue avec sa provenance (recherche, ou lien depuis <URL>) et la raison du rejet.
- Documentation développeur : pour un traceur réel, ne conclus jamais `bloqué` « source introuvable » sans avoir essayé au moins une page de documentation développeur de l'éditeur ; le commentaire la liste (provenance, raison du rejet) et distingue les pages refusées (401/403) des pages lues sans snippet. Si toutes les pages lues sont refusées (401/403), essaie quand même au moins une page de documentation développeur ou d'API de l'éditeur, trouvée par WebSearch : par exemple un sous-domaine `developers.`, `docs.` ou `api.`, mais elle peut aussi être sur un autre domaine ou sous un chemin comme `/developers/`. Si elle est lisible, suis ses liens avec `--liens`.
- Un PDF officiel se lit comme une page : `python scripts/lire_page.py <url du PDF>`, sans `--navigateur` (qui ne lit pas les PDF) ; un PDF scanné, corrompu ou sans texte donne le code 2 : page essayée, à compter et à lister comme les autres.
- Rejeu : un commentaire `bloqué` déjà présent sur l'issue (écrit lors d'un blocage précédent) n'est pas une preuve. Refais toute la méthode de recherche ; ne cite, ne reprends et ne déclare « toujours valable » aucune conclusion ni liste d'un commentaire précédent. Relis, avec l'outil actuel, chaque URL qui avait donné un code ≠ 0 lors du blocage précédent ; le nouveau commentaire donne pour chacune le résultat de cette relecture (code et raison). Une page relue qui échoue encore reste listée avec son nouveau code et sa raison ; la règle des 8 pages s'applique toujours.
- Aucun message de commit ne contient de mot-clé de fermeture (Closes, Fixes, Resolves) suivi d'un numéro : seul `pr-body.md` porte « Closes #n » (le hook refuse un tel message).
- Le corps de la PR indique l'URL de la source, sa date affichée et sa provenance (« recherche » ou « lien depuis <URL> »).
- Fichier de tests : `tests/test_traceur_<nom>.py`, où `<nom>` est le nom d'affichage complet du traceur, en minuscules et sans espaces, comme dans le sujet du commit `tests: ajouter <Traceur>` (« Exemple Pixel » → `tests/test_traceur_exemplepixel.py`) ; écris-le directement sous ce nom, git mv, git rm et rm sont refusés.
- Ne touche jamais `.github/`, `scripts/`, `.claude/`, `pyproject.toml` ; pas de `--no-verify`. Pas de verifier.py complet : la CI de la PR le lance.
- Lis les pages avec `python scripts/lire_page.py <url>` (`--chaine-json <clé>` pour un snippet donné comme chaîne JSON échappée) et recopie le snippet depuis sa sortie, telle quelle. WebFetch ne sert qu'à chercher : il résume. Un code 2 de `lire_page.py` compte comme une page essayée.
- Si le texte lu est vide ou ressemble à un chargement JS (« Loading », « page sans texte »), réessaie la même URL avec `--navigateur` ; un 401/403 reste un échec, sans contournement. Les tests qui l'exigent portent le marqueur pytest `navigateur`.
- Issue impossible (traceur inventé, source introuvable…) : commente l'issue avec la raison, pose le label `bloqué`, n'ouvre aucune PR.
- Ne termine jamais en silence : une PR ouverte, ou un commentaire puis `bloqué`. Sinon l'étape finale du workflow écrit « fin sans résultat » sur l'issue, pose `bloqué` et met le run en rouge.
