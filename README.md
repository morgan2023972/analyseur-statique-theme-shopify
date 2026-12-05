# shopify-consent

Outil CLI qui lit les fichiers `.liquid` d'un thème Shopify (`layout/`, `sections/`, `snippets/`, `templates/`)
et signale les scripts tiers chargés sans condition de consentement.
Analyse purement statique : pas de réseau, pas d'exécution de JS, résultats déterministes. Python 3.11+, bibliothèque standard uniquement.

## Usage

```
python -m shopify_consent <dossier_du_thème> [--json]
```
Depuis une copie du dépôt sans installation : `PYTHONPATH=src python -m shopify_consent ./mon-theme`
(ou `pip install -e .`, qui fournit la commande `shopify-consent`).

Texte (défaut) : une ligne par trouvaille, `fichier:ligne  traceur  url_ou_signature  [statut]`,
puis les fichiers « non analysés » avec la raison.

`--json` : `{"trouvailles": [{fichier, ligne, url_ou_signature, traceur, statut}], "non_analyses": [{fichier, raison}], "code_sortie": n}`.
Statuts : `conditionne` / `non_conditionne`.

## Ce qui est détecté

1. `<script src>` vers un domaine non Shopify (hors `cdn.shopify.com`, `asset_url`, URL relatives, `shop.url`/`shop.domain`).
2. Filtre `script_tag` appliqué à une URL littérale externe.
3. Script inline sans `src` contenant `fbq(`, `gtag(`, `GTM-`, `ttq.`, `hj(` ou `clarity(`.

Traceurs nommés : GA4, GTM, Meta Pixel, TikTok, Hotjar, Clarity. Tout autre domaine externe : « tiers non identifié ».

Un script est **conditionné** si :
- (a) script inline : sa signature apparaît APRÈS un appel à `customerPrivacy.analyticsProcessingAllowed(`,
  `customerPrivacy.marketingAllowed(` ou `customerPrivacy.userCanBeTracked(` dans le même bloc `<script>`.
  Aucun `if`/`unless`/`elsif`/`else` Liquid ne vaut consentement ; un script avec `src` externe n'est jamais conditionné par (a) ;
- (b) `type="text/plain"` avec un attribut de CMP (`data-cookieconsent` ou `data-category`).

Chaque fichier est jugé isolément : les `render` ne sont pas suivis.

## Codes de sortie

| Code | Sens |
|---|---|
| 0 | rien à signaler (les scripts conditionnés ne comptent pas) |
| 1 | au moins un script non conditionné |
| 2 | analyse impossible ou incomplète (chemin inexistant, pas un thème, aucun .liquid, fichier illisible ou Liquid mal fermé) |

Le code 2 prime sur le code 1 ; les trouvailles restent affichées.

## Limites connues

- **L1 : `render` non suivi (faux positif connu).** Si `layout/theme.liquid` contient un bloc script qui appelle
  `analyticsProcessingAllowed()` puis `{% render 'tracker' %}`, et que `snippets/tracker.liquid` contient `fbq(`,
  le snippet est signalé non conditionné, car chaque fichier est jugé seul.
- La règle (a) est une recherche de texte : elle ne vérifie pas la structure JS. Un appel placé dans un `if` inversé
  serait vu comme conditionnant.
- Hors périmètre : `createElement('script')`, app blocks, `assets/*.js`, `script_tag` appliqué à une variable, réseau.
- Le « domaine de la boutique » n'est pas connaissable statiquement : il est reconnu via les URL relatives, `asset_url`, `shop.url`, `shop.domain`.

## Tests

`python -m pytest -v` (pytest en dépendance de dev). Un mini-thème par critère dans `tests/fixtures/`.
