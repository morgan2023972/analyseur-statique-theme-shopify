# shopify-consent

Analyseur statique de thème Shopify : signale les scripts tiers chargés sans condition de consentement.

## Commandes

- Tests : `python -m pytest -v`
- Lancement sans installation : `PYTHONPATH=src python -m shopify_consent <dossier_thème> [--json]`
- Lancement installé : `pip install .` puis `shopify-consent <dossier_thème> [--json]`

## Contraintes techniques

- Python 3.11+, bibliothèque standard uniquement ; pytest en dépendance de dev.
- Aucun accès réseau dans l'outil, aucune exécution de JS.
- Sortie déterministe.

## Codes de sortie

- 0 : rien à signaler (les scripts conditionnés ne comptent pas)
- 1 : au moins un script non conditionné, hors bibliothèques sur CDN public
- 2 : analyse impossible ou incomplète (le code 2 prime sur le 1)

## Règles de méthode

- Plan d'abord : rien n'est codé avant validation.
- Tests commités AVANT l'implémentation, dans un commit séparé.
- Après ce commit, ne jamais modifier `tests/` ni `tests/fixtures/` ; si un test semble faux, s'arrêter et le signaler.
- Compte rendu : hash des commits, `git diff --stat`, sortie de tests jamais reformulée.
- Toute limite connue va dans « Limites connues » du README.
- Ne jamais lancer scripts/verifier.py complet en local : se fier au hook rapide, puis suivre la CI avec `gh run watch` jusqu'au vert.
- À partir de la V1.3, scripts/verifier.py et pyproject.toml sont protégés comme tests/ : ne les modifie qu'au commit de tests.
- Un test qui compare une sortie fixe son encodage et ses fins de ligne.
- La référence de verifier.py est toujours le dernier commit tests: de la version, jamais HEAD d'un commit d'implémentation.
- Installe le hook avec `python scripts/installer_hook.py` avant de travailler.
- Ne jamais contourner le hook (--no-verify interdit).
- Un test ne suppose jamais un ordre que le critère ne fixe pas.
- Un test d'étape de workflow exécute son bloc `run:` sous le shell de GitHub (bash -eo pipefail, lancé avec `--noprofile --norc`) avec de faux outils en tête du PATH, pas seulement sa logique Python.

## Agent dans la CI (usine)

- Quand tu tournes dans `factory.yml` (issue labellisée `factory`), le label vaut validation du plan : ne pose aucune question.
- La branche `factory/issue-<n>` est créée par le workflow depuis master à jour, et tu es déjà dessus : ne crée ni ne change de branche.
- Lance une seule commande par appel Bash, sous la forme exacte autorisée : sans `|`, `;`, `&&`, boucle ni variable shell. La sortie de `lire_page.py` se lit en entier, jamais filtrée par grep ou head.
- Fixtures et tests s'écrivent avec l'outil Write, jamais par un script, un heredoc ou un générateur.
- Commande refusée : essaie la forme exacte autorisée. Si une commande nécessaire reste refusée, commente l'issue en citant la commande refusée, puis pose `bloqué`. Ne termine jamais par un simple texte.
- Pousse uniquement `factory/issue-<n>`, jamais `master`. Une PR « Closes #n » : un commit `tests:` puis un commit `feat:` (`src/` et `README.md` seulement), rien d'autre.
- Après `gh pr create`, active la fusion automatique avec exactement `gh pr merge --auto --rebase factory/issue-<n>` ; aucune autre forme de `gh pr merge`. Seuls `tests/`, `src/` et `README.md` passent le check `garde-chemins` : tout autre chemin (CLAUDE.md compris) rend la PR rouge.
- Le workflow a déjà lancé `installer_hook` : ne le relance pas.
- Sans URL dans l'issue, cherche toi-même la page officielle (WebSearch puis WebFetch) ; `bloqué` seulement après au moins 3 pages essayées, toutes les URL essayées listées dans le commentaire.
- Ne touche jamais `.github/`, `scripts/`, `.claude/`, `pyproject.toml` ; pas de `--no-verify`. Pas de verifier.py complet : la CI de la PR le lance.
- Lis les pages avec `python scripts/lire_page.py <url>` (`--chaine-json <clé>` pour un snippet donné comme chaîne JSON échappée) et recopie le snippet depuis sa sortie, telle quelle. WebFetch ne sert qu'à chercher : il résume. Un code 2 de `lire_page.py` compte comme une page essayée.
- Si le texte lu est vide ou ressemble à un chargement JS (« Loading », « page sans texte »), réessaie la même URL avec `--navigateur` ; un 401/403 reste un échec, sans contournement. Les tests qui l'exigent portent le marqueur pytest `navigateur`.
- Issue impossible (traceur inventé, source introuvable…) : commente l'issue avec la raison, pose le label `bloqué`, n'ouvre aucune PR.
- Ne termine jamais en silence : une PR ouverte, ou un commentaire puis `bloqué`. Sinon l'étape finale du workflow écrit « fin sans résultat » sur l'issue, pose `bloqué` et met le run en rouge.
