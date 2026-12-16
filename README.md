# shopify-consent

Outil CLI qui lit les fichiers `.liquid` d'un thème Shopify (`layout/`, `sections/`, `snippets/`, `templates/`)
et signale les scripts tiers chargés sans condition de consentement.
Analyse purement statique : pas de réseau, pas d'exécution de JS, résultats déterministes. Python 3.11+, bibliothèque standard uniquement.

## Usage

```
python -m shopify_consent <dossier_du_thème> [--json]
```
## Installation

```
python -m venv .venv
.venv/Scripts/activate        # Windows ; Linux/macOS : source .venv/bin/activate
pip install .
shopify-consent ./mon-theme
```
`pip install .` télécharge `setuptools` (backend de build) : l'installation demande un accès à PyPI, l'outil lui-même n'utilise jamais le réseau.
Sans installation : `PYTHONPATH=src python -m shopify_consent ./mon-theme`.

Texte (défaut) : une ligne par trouvaille, `fichier:ligne  traceur  url_ou_signature  [statut]`,
puis, s'il y en a, `apps actives (non analysées) : handle1, handle2`, puis les fichiers « non analysés » avec la raison.
Une trouvaille conditionnée par une app de bannière cookies porte `[conditionné par app CMP <handle> (à vérifier)]`.
Le résumé final précise `(dont N bibliothèque(s) CDN, hors code 1)` quand il y en a, `(dont K script(s) de CMP, hors code 1)` pour les scripts de CMP, et `(dont N bibliothèque(s) CDN et K script(s) de CMP, hors code 1)` quand il y a les deux.

`--json` : `{"trouvailles": [{fichier, ligne, url_ou_signature, traceur, statut[, condition]}], "non_analyses": [{fichier, raison}], "apps_actives": [handle, …], "code_sortie": n}`.
Statuts : `conditionne` / `non_conditionne`. La clé `condition` n'existe que pour une trouvaille conditionnée par une app de bannière cookies : elle vaut alors `app_cmp_a_verifier`.
`apps_actives` est toujours présente : handles des apps activées en app embed, triés, sans doublon (`[]` sans `config/settings_data.json`).

## Ce qui est détecté

1. `<script src>` vers un domaine non Shopify (hors `cdn.shopify.com`, `asset_url`, URL relatives, `shop.url`/`shop.domain`).
2. Filtre `script_tag` appliqué à une URL littérale externe.
3. Script inline sans `src` contenant `fbq(`, `gtag(`, `GTM-`, `ttq.`, `static.hotjar.com` (Hotjar), `clarity.ms/tag` (Clarity) `t.contentsquare.net` (Contentsquare) `s.pinimg.com/ct/core.js` (Pinterest) `bat.bing.com/bat.js` (Microsoft UET), `sc-static.net/scevent.min.js` (Snapchat Pixel), `static.klaviyo.com` (Klaviyo), `redditstatic.com/ads/pixel.js` (Reddit Pixel), `cdn.taboola.com/libtrc/unip/` (Taboola Pixel) ou `dynamic.criteo.com/js/ld/ld.js` (Criteo OneTag). Pour ces traceurs, la signature affichée est donc le domaine détecté dans le snippet officiel.
4. Script inline qui crée un `<script>` par `createElement('script')` et lui donne une URL **littérale** externe, par `.src = "https://…"` ou `.setAttribute('src', 'https://…')` : trouvaille à l'URL écrite (« tiers non identifié » si le domaine est inconnu). Une chaîne suivie d'une concaténation (`'…/gtm.js?id=' + i`, `"https://" + hote`) n'est pas une URL littérale ; une URL de la boutique (`asset_url`, `cdn.shopify.com`) est ignorée ; une URL vers un traceur déjà détecté dans le même bloc ne crée pas de seconde trouvaille.
Une `src` relative au protocole (`//t.contentsquare.net/uxa/ID.js`) est traitée comme une URL `https:` ; la trouvaille garde la `src` telle qu'écrite.

**Une balise Google = une trouvaille.** Si un fichier contient une `src` `googletagmanager.com/gtag/js` et un bloc inline dont la seule signature est `gtag(`, seule la trouvaille de la `src` (à sa ligne) est gardée, à condition que les deux aient le même statut. Un bloc `gtag(` sans `src` gtag/js dans le fichier reste « GA4 » ; un bloc qui contient aussi `fbq(` garde sa trouvaille Meta Pixel.

**Bibliothèques sur CDN public.** Une URL dont l'hôte est exactement (casse ignorée) l'un de `code.jquery.com`, `cdnjs.cloudflare.com`, `cdn.jsdelivr.net`, `unpkg.com`, `ajax.googleapis.com`, `stackpath.bootstrapcdn.com`, `kit.fontawesome.com` est nommée « bibliothèque (CDN public) ». Elle reste listée avec le statut `non_conditionne`, mais ne déclenche pas le code 1. Un hôte hors liste (`cdn.jsdelivr.net.example.com`, `cdn.weglot.com`) reste « tiers non identifié ».

**Scripts de CMP.** Une URL dont l'hôte est exactement (casse ignorée) `consent.cookiebot.com` est nommée « CMP (Cookiebot) », et `cdn.cookielaw.org` « CMP (OneTrust) ». Comme une bibliothèque sur CDN public, elle reste listée avec le statut `non_conditionne` mais ne déclenche pas le code 1 : le script de la CMP ne peut pas attendre le consentement qu'il sert à recueillir. Une app de bannière cookies active (règle (c)) ne change pas leur statut. Un hôte voisin (`consent.cookiebot.com.example.com`, `evil-cdn.cookielaw.org`) reste « tiers non identifié ». La présence du script ne dit rien du blocage réel des autres scripts (voir « Limites connues »).

**Apps actives (app embed).** `config/settings_data.json` est lu (commentaire `/* … */` de tête toléré ; `current` donné comme nom de preset résolu dans `presets`) : chaque bloc `shopify://apps/<handle>/blocks/…` de `current.blocks` qui n'est pas `"disabled": true` donne une app active, listée sans être analysée ; cela ne change pas le code de sortie. Un `current` sans `blocks` donne une liste vide. Un `settings_data.json` illisible (encodage, JSON invalide, structure inattendue) figure dans « non analysés » avec sa raison : code 2.

Traceurs nommés : GA4, Google Ads, GTM, Meta Pixel, TikTok, Hotjar, Clarity, Contentsquare, Pinterest, Microsoft UET, Snapchat Pixel, Klaviyo, Reddit Pixel, Taboola Pixel, Criteo OneTag. Un chargement `googletagmanager.com/gtm.js` ou `googletagmanager.com/gtag/js` est nommé par son `id` (préfixes sensibles à la casse) : `G-` donne GA4, `AW-` Google Ads, `GTM-` GTM ; un `id` qui ne permet pas de conclure (id Liquid dynamique, préfixe `GT-`, `DC-`, `aw-` en minuscules, id absent) : « Google (balise non identifiée) ». Bibliothèque sur un CDN public de la liste : « bibliothèque (CDN public) ». Script de CMP : « CMP (Cookiebot) » ou « CMP (OneTrust) ». Tout autre domaine externe : « tiers non identifié ».

### Sources officielles des traceurs

| Traceur | Source officielle |
|---|---|
| GA4 | https://developers.google.com/tag-platform/gtagjs/install (mise à jour du 06/11/2026) |
| GTM | https://support.google.com/tagmanager/answer/14847097 (date non affichée) |
| Google Ads | https://support.google.com/google-ads/answer/7548399 (date non affichée) |
| Meta Pixel | https://developers.facebook.com/docs/meta-pixel/get-started (date non affichée) |
| TikTok | https://ads.tiktok.com/help/article/get-started-pixel (Last updated: November 2026) |
| Hotjar | non publique (compte requis) |
| Clarity | https://learn.microsoft.com/en-us/clarity/setup-and-installation/clarity-setup (date non affichée dans le corps de la page) |
| Contentsquare | https://docs.contentsquare.com/en/web/ (Last updated Dec 3, 2026) |
| Pinterest | https://help.pinterest.com/en/business/article/install-the-base-code (date non affichée) |
| Microsoft UET | https://learn.microsoft.com/en-us/advertising/msa-help/hlp_ba_proc_uetv2addtag (mise à jour affichée : 2026-07-27) |
| Snapchat Pixel | https://developers.snap.com/marketing-api/Ads-API/snap-pixel (date non affichée) |
| Klaviyo | https://developers.klaviyo.com/en/docs/javascript_api (Last updated 2025-02-03) |
| Reddit Pixel | https://business.reddithelp.com/s/article/manual-conversion-events-with-the-reddit-pixel (date non affichée) |
| Taboola Pixel | https://developers.taboola.com/pixel/docs/add-the-base-pixel-manually (date non affichée) |
| Criteo OneTag | https://developers.criteo.com/retailer-integration/docs/onetag (date non affichée) |

Un test vérifie que chaque traceur de `SIGNATURES` a une URL https dans ce tableau (Google Ads, sans signature inline, est exigé par un test V2.2) ; seul Hotjar (liste `EXCEPTIONS_SOURCE` du test) peut porter la mention exacte « non publique (compte requis) » à la place.

### Sources officielles des CMP

| CMP | Source officielle |
|---|---|
| Cookiebot | https://www.cookiebot.com/en/developer/ (date non affichée) |
| OneTrust | https://developer.onetrust.com/onetrust/docs/content-security-policy-cdn (Updated about 1 year ago) |

Un test exige une URL https par CMP nommée dans le code (`CMPS`), comme pour les traceurs.

Un script est **conditionné** si :
- (a) script inline : chaque occurrence de sa signature est conditionnée. Un **appel de consentement** est l'un de `customerPrivacy.analyticsProcessingAllowed(`, `customerPrivacy.marketingAllowed(`, `customerPrivacy.userCanBeTracked(`, `customerPrivacy.saleOfDataAllowed(` ; plus, dans un bloc `<script>` qui contient `visitorConsentCollected`, une lecture `.detail.analyticsAllowed`, `.detail.marketingAllowed` ou `.detail.saleOfDataAllowed`. `preferencesProcessingAllowed(` et `.detail.preferencesAllowed` n'en sont pas (mauvaise finalité). Les appels sont cherchés dans le code du bloc, hors chaînes, commentaires `//` et `/* */`, gabarits et balises Liquid. Une occurrence est conditionnée :
  - hors de toute fonction déclarée, si elle est placée APRÈS un appel de consentement du même bloc ;
  - dans le corps d'une fonction déclarée `function nom(…) { … }` du même bloc (la plus proche de l'occurrence), si cette fonction a au moins un appel `nom(` (hors la déclaration et hors son propre corps) et si tous ses appels sont placés après un appel de consentement. La position de l'occurrence ne compte alors pas : une fonction déclarée après le test, mais appelée avant, n'est pas conditionnée.

  Une trouvaille inline est `conditionne` seulement si TOUTES les occurrences de sa signature dans le bloc le sont (pour une URL de `createElement`, toutes ses affectations).
  Aucun `if`/`unless`/`elsif`/`else` Liquid ne vaut consentement ; un script avec `src` externe n'est jamais conditionné par (a) ;
- (b) `type="text/plain"` avec un attribut de CMP (`data-cookieconsent` ou `data-category`) ;
- (c) **à vérifier** : une app de bannière cookies est active en app embed (handle contenant `cookie`, `gdpr`, `consent` ou `privacy`, casse ignorée). Toute trouvaille non conditionnée (hors bibliothèque sur CDN public et script de CMP) devient `conditionne`, avec `"condition": "app_cmp_a_verifier"` en JSON et la mention `[conditionné par app CMP <handle> (à vérifier)]` en texte. Une trouvaille déjà conditionnée par (a) ou (b) n'a ni la clé ni la mention. Une app désactivée ou un `settings_data.json` illisible ne conditionne rien.

### Casse

La casse est ignorée UNIQUEMENT pour les signatures de domaine (`static.hotjar.com`, `clarity.ms/tag`, `t.contentsquare.net`, `s.pinimg.com/ct/core.js`, `bat.bing.com/bat.js`, domaines des `src`).
Les signatures de code (`fbq(`, `gtag(`, `GTM-`, `ttq.`) sont sensibles à la casse : `gtm-banner` ne déclenche rien, `GTM-ABC123` oui.

### Comportements ratifiés

- Un appel de consentement placé dans un AUTRE bloc `<script>` que la signature ne conditionne pas : non conditionné.
- `type="text/plain"` sans attribut de CMP (`data-cookieconsent`, `data-category`) : non conditionné.
- Un traceur dans la branche principale d'un `if` Liquid est non conditionné : aucun `if` Liquid ne conditionne.

Chaque fichier est jugé isolément : les `render` ne sont pas suivis.

## Codes de sortie

| Code | Sens |
|---|---|
| 0 | rien à signaler (les scripts conditionnés ne comptent pas) |
| 1 | au moins un script non conditionné, hors bibliothèques sur CDN public et scripts de CMP |
| 2 | analyse impossible ou incomplète (chemin inexistant, pas un thème, aucun .liquid, fichier illisible ou Liquid mal fermé, `config/settings_data.json` illisible) |

Le code 2 prime sur le code 1 ; les trouvailles restent affichées.

## Limites connues

- **L1 : `render` non suivi (faux positif connu).** Si `layout/theme.liquid` contient un bloc script qui appelle
  `analyticsProcessingAllowed()` puis `{% render 'tracker' %}`, et que `snippets/tracker.liquid` contient `fbq(`,
  le snippet est signalé non conditionné, car chaque fichier est jugé seul.
- La règle (a) est une recherche de texte, sans analyse des blocs JS (seul un masquage approximatif des chaînes, commentaires, regex et gabarits sert à repérer les accolades). Un appel placé après le test de consentement mais dans son `else` (repli « API absente → on charge quand même »), ou dans un `if` inversé, est vu comme conditionné.
- **Fonctions : déclarations seulement.** Seules les déclarations `function nom(…) { … }` sont suivies : pas `var nom = function`, les fonctions fléchées, les méthodes ni les appels indirects (`nom.call(`, `setTimeout(nom)`) ; un traceur dans l'une d'elles est jugé par sa seule position. Les appels imbriqués ne sont pas remontés : avec `function load(){ fbq(…) }`, `function go(){ load(); }` puis `if (consentement) { go(); }`, l'appel `load()` est placé avant le consentement, donc `fbq(` est non conditionné. Un appel précédé d'un point (`window.nom()`) compte comme un appel. Un `${…}` dans un gabarit est masqué avec lui.
- **Consent Mode v2.** `gtag('consent', 'default', …)` ne conditionne rien : le script Google se charge quand même (l'appel `gtag(` reste la signature GA4).
- **CMP : noms seulement.** Seuls les scripts de chargement Cookiebot (`consent.cookiebot.com`) et OneTrust (`cdn.cookielaw.org`) sont nommés, à l'hôte exact ; d'autres hôtes des mêmes éditeurs (par exemple `cookie-cdn.1trust.app`, cité par la documentation OneTrust) restent « tiers non identifié ». Leur présence ne dit rien du blocage réel des autres scripts : le blocage automatique (`data-blockingmode="auto"`, `OtAutoBlock.js`) et le blocage manuel (OneTrust `optanon-category`, Usercentrics, iubenda, Didomi, CookieYes, `type="{{ variable }}"`) ne sont pas reconnus (prévu en V2.5).
- **Appels `hj(` / `clarity(` seuls.** Ces signatures ont été supprimées (faux négatifs sur les snippets officiels, identifiants ambigus) :
  un `hj('event', …)` ou `clarity('set', …)` sans le snippet de chargement dans le même bloc n'est plus détecté. Un traceur chargé via GTM n'est pas vu non plus.
- Dawn v16.2.0 (copie figée dans `tests/fixtures/e1_dawn/`) est analysé sans trouvaille ; les autres thèmes ne sont pas vérifiés.
- **Contentsquare.** Seul le domaine `t.contentsquare.net` est reconnu. Un snippet Hotjar récent chargé via Contentsquare est signalé « Contentsquare », jamais « Hotjar ».
- **Hotjar : pas de source publique.** La documentation d'installation de Hotjar exige un compte (les pages d'aide refusent les accès automatisés) : le snippet reconnu (`static.hotjar.com`) n'a donc pas pu être revérifié sur une page officielle ; le tableau des sources porte la mention « non publique (compte requis) ».
- **GA4 et GTM : la documentation Google actuelle charge `gtm.js`.** La page Google de la ligne GA4 (mise à jour du 06/11/2026) montre un snippet unique qui charge `https://www.googletagmanager.com/gtm.js?id=TAG_ID`, y compris pour GA4. Pour une `src` ou un filtre `script_tag` `googletagmanager.com/gtm.js`, seul le paramètre `id` compte, quelle que soit sa position : `G-…` donne « GA4 », `GTM-…` donne « GTM » (préfixes sensibles à la casse ; un autre paramètre valant `G-…` est ignoré). Un `id` Liquid dynamique (`{{ … }}`), un autre préfixe (`GT-`, `AW-`, `DC-`) ou un `id` absent donnent « Google (balise non identifiée) ». Le chargement `googletagmanager.com/gtag/js` suit la même règle depuis la V2.2 (`AW-` donne « Google Ads », `GT-` « Google (balise non identifiée) ») ; la page Google Ads citée dans le tableau des sources montre ce chargement. Le snippet inline qui construit l'URL (`'…/gtm.js?id='+i`) est détecté par `GTM-` : « GTM ». L'`id` est lu dans l'URL telle qu'écrite : la balise réellement configurée côté Google (un conteneur GTM qui charge GA4, par exemple) n'est pas connaissable statiquement.
- **TikTok et Clarity : snippet non publié sur la page.** Les pages officielles renvoient vers le tableau de bord de l'éditeur pour copier le code ; les domaines reconnus (`analytics.tiktok.com`, `clarity.ms/tag`) ne sont donc pas revérifiés sur une page publique.
- **Pinterest.** Seul `s.pinimg.com/ct/core.js` est reconnu (source officielle : https://help.pinterest.com/en/business/article/install-the-base-code, date non affichée). L'appel inline `pintrk(` n'est pas retenu : un `pintrk('page')` sans le snippet de chargement dans le même bloc n'est pas détecté. Le pixel `<noscript>` (`ct.pinterest.com`) n'est pas analysé (hors `<script>`).
- **Microsoft UET.** Seul `bat.bing.com/bat.js` est reconnu (source officielle : https://learn.microsoft.com/en-us/advertising/msa-help/hlp_ba_proc_uetv2addtag, mise à jour affichée 2026-07-27). Les appels inline `uetq` / `new UET(` ne sont pas retenus : un `window.uetq.push(...)` sans le snippet de chargement dans le même bloc n'est pas détecté. UET chargé via un gestionnaire de balises n'est pas vu.
- **Snapchat Pixel.** Seul `sc-static.net/scevent.min.js` est reconnu (source officielle : https://developers.snap.com/marketing-api/Ads-API/snap-pixel, exemple de réponse d'API `pixel_javascript`, date non affichée). L'appel inline `snaptr(` n'est pas retenu : un `snaptr('track', …)` sans le snippet de chargement dans le même bloc n'est pas détecté. Snap Pixel chargé via un gestionnaire de balises n'est pas vu.
- **Klaviyo.** Seul `static.klaviyo.com` est reconnu (source officielle : https://developers.klaviyo.com/en/docs/javascript_api, Last updated 2025-02-03). Les appels inline `klaviyo.identify(` et `klaviyo.track(` ne sont pas retenus (trop génériques). Klaviyo chargé via l'app embed Shopify ou un gestionnaire de balises n'est pas vu.
- **Reddit Pixel.** Seul `redditstatic.com/ads/pixel.js` est reconnu (source officielle : https://business.reddithelp.com/s/article/manual-conversion-events-with-the-reddit-pixel, date non affichée). L'appel inline `rdt(` n'est pas retenu comme signature : le snippet officiel contient déjà le chemin du script. Reddit Pixel installé par l'app Shopify ou un pixel personnalisé Shopify (sandbox) n'est pas vu.
- **Taboola Pixel.** Seul `cdn.taboola.com/libtrc/unip/` est reconnu (source officielle : https://developers.taboola.com/pixel/docs/add-the-base-pixel-manually, date non affichée). L'appel inline `_tfa.push` n'est pas retenu : le snippet officiel contient déjà le chemin du script. Les autres scripts `cdn.taboola.com/libtrc/` (widgets éditeur) ne sont pas nommés. Taboola Pixel installé par l'app Shopify ou un pixel personnalisé Shopify (sandbox) n'est pas vu.
- **Criteo OneTag.** Seul `dynamic.criteo.com/js/ld/ld.js` est reconnu (source officielle : https://developers.criteo.com/retailer-integration/docs/onetag, date non affichée). L'appel inline `criteo_q.push` n'est pas retenu : le snippet officiel charge le script par une balise `src` distincte. D'autres hôtes Criteo (ex. `static.criteo.net`) ne sont pas nommés. Criteo OneTag installé par l'app Shopify, un gestionnaire de balises ou un pixel personnalisé Shopify (sandbox) n'est pas vu.
- **Chargements par `createElement`.** Seule une URL littérale complète (`.src = "https://…"`, `.setAttribute('src', '…')`) dans un bloc qui contient `createElement('script')` est vue. Une URL construite par concaténation ou par une variable, ou un `createElement(s)` dont le nom de balise est une variable, ne l'est que si le domaine ou la signature d'un traceur connu apparaît dans le bloc.
- **App de bannière cookies : condition à vérifier.** La présence d'une app de bannière active ne prouve pas que les scripts du thème sont bloqués : beaucoup de CMP ne bloquent que ce qui passe par l'API Customer Privacy de Shopify, pas un `fbq(` écrit en dur dans le thème. Le repérage par mots du handle (`cookie`, `gdpr`, `consent`, `privacy`) peut se tromper dans les deux sens : une app de bannière au handle sans ces mots n'est pas reconnue, une app sans rapport dont le handle les contient l'est.
- **Apps actives : liste seulement.** Les apps en app embed sont listées sans être analysées (leurs scripts sont servis par Shopify, hors du thème). Seuls les blocs de `current.blocks` de `config/settings_data.json` sont lus : les app blocks placés dans les sections ne sont pas listés.
- **Bibliothèques sur CDN public.** La liste des 7 hôtes est fermée : un CDN public hors liste reste « tiers non identifié », et un traceur servi par l'un de ces CDN serait nommé « bibliothèque (CDN public) », hors code 1.
- Hors périmètre : pixels en balise `noscript`, app blocks de sections, `assets/*.js`, `script_tag` appliqué à une variable, blocage réel par la CMP, réseau.
- **`comment … endcomment` dans `{% liquid %}`.** Cette syntaxe (sans `{% %}`, fermée dans la même balise) est reconnue par le contrôle des blocs, et son contenu est masqué pour la détection comme celui de `{% comment %}` : un domaine de traceur écrit dans ce commentaire n'est pas signalé. Le commentaire se lit ligne par ligne (premier mot `comment` / `endcomment`, imbrication comptée). Non fermé dans la balise, le fichier est non analysé, avec la ligne du `comment` ouvrant.
- **Condition de consentement dans `{% liquid %}`.** Un `if` de consentement écrit dans une balise `{% liquid %}` n'est pas pris en compte (hors périmètre).
- Le « domaine de la boutique » n'est pas connaissable statiquement : il est reconnu via les URL relatives, `asset_url`, `shop.url`, `shop.domain`.
- **Usine : la restriction d'outils n'est pas une barrière technique.** `--allowedTools` / `--disallowedTools` limitent l'agent de la CI, mais `git commit` déclenche un hook qui lance Python, et un outil autorisé peut en lancer d'autres. Ce ne sont pas les barrières réelles.
- **Usine : l'app Claude a la permission `workflows`.** Elle peut donc pousser une modification de `.github/workflows/` (le workflow lui-même ne la demande pas, mais l'app l'a). La barrière réelle est le check `garde-chemins` : workflow `pull_request_target`, toujours lu depuis la base (`master`), qui ne récupère ni n'exécute aucun code de la PR et liste les fichiers par l'API. Il est rouge dès qu'un fichier (ou l'ancien nom d'un fichier renommé) sort de la liste blanche `tests/`, `src/`, `README.md`. Une PR qui modifie `verifier.yml` rend `verifier` vert (le workflow d'une PR vient de sa branche) mais `garde-chemins` rouge. Un check rouge bloque la fusion, y compris l'auto-merge, à condition que `garde-chemins` soit requis dans la protection de `master` ; sans ce réglage la barrière n'existe pas.
- **Usine : limites de `garde-chemins`.** Il juge des chemins, pas du contenu : une PR qui ne touche que `src/` peut contenir n'importe quel code Python, exécuté dans la CI sans secret. `CLAUDE.md` n'est pas dans la liste blanche : une PR qui le modifie est rouge (la fusion passe par toi). Un administrateur peut contourner la protection, ce qui sert aux pushes directs de version. Une PR de plus de 3000 fichiers, ou dont les fichiers ne sont pas tous listés par l'API, est rouge.
- **Usine : le workflow d'une PR.** Un workflow modifié dans une PR est lu depuis la branche de la PR (sauf `garde-chemins`, en `pull_request_target`). `verifier.py` et `scripts/` de `scenarios.yml` sont pris sur la base de la PR, mais le reste du code de la PR (`src/`, tests) s'exécute dans la CI, sans secret.
- **Usine : mode de fusion.** `--pr` rejette tout commit de fusion dans la PR, et le `verifier.py` du push sur `master` exige que la référence `tests:` précède les commits `feat:`. Fusionner par « rebase » conserve ces commits ; un « squash » ou un commit de fusion ferait échouer la CI de `master`. L'auto-merge de l'usine est donc toujours `--rebase`, et la protection doit imposer l'historique linéaire.
- **`lire_page.py` ne lit du HTML statique que sans `--navigateur`.** Sans l'option, aucun JavaScript n'est exécuté : une page rendue côté client (texte absent du HTML servi) donne le code 2 « page sans texte ». Avec `--navigateur` (Playwright + Chromium, absents de l'outil `src/` et de ses dépendances), le JavaScript s'exécute, mais l'attente s'arrête après 5 s de rendu au plus : un contenu affiché plus tard est manqué. Le nom d'hôte n'est pas résolu avant la requête : un nom public qui pointerait vers une adresse privée n'est pas détecté. Aucun contournement anti-robot : une page derrière un compte, un captcha ou un anti-robot (401/403) donne le code 2, même avec `--navigateur`. `LIRE_PAGE_HOTE_TEST=127.0.0.1:<port>` est réservé aux tests : avec `--navigateur` seulement, il autorise l'URL `http://127.0.0.1:<port>/` exacte ; `localhost`, `0.0.0.0`, un autre port ou un autre schéma restent refusés.
- **Usine : rejeu et mots-clés de fermeture, consignes et limites.** Le rejeu sans mémoire est une consigne du prompt, du skill et de `CLAUDE.md`, non imposée techniquement : rien ne vérifie que l'agent a relu chaque URL en échec, seul le commentaire le montre. Le contrôle du mot-clé de fermeture ne connaît que les formes que GitHub reconnaît en anglais, avec `#n` ou `propriétaire/dépôt#n` : une URL d'issue après un mot-clé n'est pas contrôlée. Il lit le fichier de message du hook : un commit fait avec `--no-verify` (interdit par `CLAUDE.md`) ou un message modifié après coup (`git commit --amend` passe encore par le hook, mais pas un rebase) y échappent, de même qu'une fusion faite sur GitHub. La neutralisation ne concerne que la sortie recopiée par `tests: ajouter` ; les messages `tests:` écrits à la main ne sont protégés que par le refus du hook. Le message de la V2.3.4 reste dans l'historique de `master` (l'issue a été rouverte à la main).
- **`lire_page.py` et les PDF.** Le texte d'un PDF vient de pypdf : un PDF scanné (images) n'a pas de texte et donne le code 2, sans OCR ; la mise en page (colonnes, indentation, retraits, césures, ligatures) peut changer le texte extrait, donc un snippet recopié depuis un PDF peut différer de ce que montre le visionneur, et seul un relecteur le voit. `--navigateur` ne lit pas les PDF (Chromium les télécharge au lieu de les afficher) : un PDF se lit toujours en mode statique. Un PDF de plus de 200 pages, ou de plus de 10 Mo, est refusé. pypdf n'est pas une dépendance de l'outil : il est installé par la CI et l'usine, et les tests marqués `pdf` sont ignorés sans pypdf sur un poste (`pip install pypdf` pour les lancer). Rien ne garantit qu'un PDF officiel contient le snippet en texte : un PDF fait d'images, ou un snippet seulement dessiné, reste introuvable pour l'agent.
- **Usine : limites de l'étape finale et de la trace.** Le bilan se fie au login `claude[bot]` pour le commentaire et au dernier label `factory` posé avant le début du run : un label reposé pendant le run n'est pas daté correctement. Le masquage de la trace est un masquage par motifs et par valeurs connues : un secret d'une autre forme y apparaîtrait en clair, dans un artefact public pendant 7 jours. Le bilan écrit avec le jeton du workflow ; si l'API est indisponible, il rend le run rouge sans pouvoir commenter. Dans les tests du bloc `run:`, le faux gh renvoie des données déjà filtrées : les filtres `--jq` des appels `gh api` ne sont pas exécutés par les tests, seulement en CI réelle.
- **Usine : consignes de commande non imposées techniquement.** Les règles « une seule commande par appel Bash » (sans `|`, `;`, `&&`, boucle ni variable) et « fixtures écrites avec Write » sont des consignes du prompt et du skill. Les permissions de l'agent sont des règles par préfixe : elles refusent les autres formes, mais rien n'oblige l'agent à essayer la bonne. Un agent qui s'obstine finit sur un refus ; il doit alors commenter et poser `bloqué`, sinon c'est le bilan qui écrit « fin sans résultat ». Le log du run ne montre que les 1 500 premiers caractères du dernier message de l'agent (la trace complète est dans l'artefact). Il encadre ce texte par `::stop-commands::` pour neutraliser les commandes de workflow qu'il contiendrait. Les refus affichés sont ceux que `claude-code-action` écrit dans `permission_denials` : si ce format change, le log affiche « trace absente » ou « refus : 0 ». Le contrôle de branche existante dépend de `git ls-remote` : une erreur réseau rend l'étape rouge sans commentaire, et c'est le bilan qui commente.
- **Usine : recherche par liens.** `--liens` ne voit que les liens présents dans le HTML servi, ou dans le DOM rendu après au plus 5 s avec `--navigateur` : un lien ajouté plus tard, un menu ouvert par un clic, une page derrière un compte (401/403) ne sont pas listés, et l'outil ne les contourne pas. Le filtre par mot-clé (texte du lien ou URL), la limite au domaine de l'éditeur et le comptage « 8 pages dont 3 par lien » sont des consignes du prompt, du skill et de `CLAUDE.md`, non imposées techniquement : rien ne vérifie que l'agent a lu 8 pages avant de conclure, ni le contenu de son commentaire ; seule la trace de l'agent le montre. La méthode est générique : un éditeur dont toute la documentation est derrière une connexion reste introuvable, et un snippet que seul un outil de l'éditeur génère (copié depuis une interface connectée) n'est pas lisible.
- **Usine : documentation développeur, provenance et nom du fichier de tests, consignes non imposées.** L'essai d'une page de documentation développeur avant `bloqué`, la distinction pages refusées / pages lues sans snippet, la provenance dans le corps de la PR et le nom du fichier de tests sont des consignes du prompt, du skill et de `CLAUDE.md`, non imposées techniquement. Seul le hook refuse un fichier de tests mal nommé (commit `tests: ajouter`), sans le renommer, et l'agent ne peut ni le renommer ni le supprimer (`git mv`, `git rm`, `rm` refusés). La documentation développeur peut elle aussi être refusée (401/403) ou absente : le commentaire `bloqué` le dit alors page par page.

## Scénarios cachés

Un dépôt GitHub privé séparé (`analyseur-scenarios-caches-`) contient des thèmes que l'implémentation n'a jamais vus : il empêche d'ajuster le code aux seuls tests visibles. Aucun contenu de scénario n'est dans ce dépôt-ci (les tests utilisent un faux dépôt dans `tests/fixtures/w_scenarios/`).

Structure du dépôt caché : `scenarios/<nom>/theme/` (un thème) et `scenarios/<nom>/attendu.json`.

```
{"code_sortie": 1,
 "trouvailles": [{"fichier": "layout/theme.liquid", "traceur": "GA4", "statut": "non_conditionne"}]}
```

Format exact de `attendu.json` (aucune autre clé n'est acceptée, sinon le fichier est invalide) :

- `code_sortie` : `0`, `1` ou `2`.
- `trouvailles` : liste d'objets `{fichier, traceur, statut}`, sans numéro de ligne.
- `fichier` : chemin relatif à la racine du thème, avec `/` comme séparateur, quel que soit l'OS (`layout/theme.liquid`, `snippets/in_if.liquid`).
- `statut` : liste fermée, `conditionne` ou `non_conditionne`.
- Les trouvailles conditionnées figurent dans `--json` (avec le statut `conditionne`) : elles doivent donc être listées dans `attendu.json`. Elles ne comptent pas dans le code de sortie.
- Comparaison : le code de sortie doit être égal, et les trouvailles sont comparées comme un multi-ensemble de `(fichier, traceur, statut)` : l'ordre est sans effet, les doublons comptent. `ligne` et `url_ou_signature` ne sont pas comparés.

Exemple de sortie `--json` (fixture `k3_inline_consent`, code de sortie 0) :

```
{
  "trouvailles": [
    {
      "fichier": "layout/theme.liquid",
      "ligne": 4,
      "url_ou_signature": "t.contentsquare.net",
      "traceur": "Contentsquare",
      "statut": "conditionne"
    }
  ],
  "non_analyses": [],
  "apps_actives": [],
  "code_sortie": 0
}
```

`python scripts/scenarios.py <chemin_du_depot>` lance `python -m shopify_consent <theme> --json` sur chaque scénario (ordre alphabétique) et affiche uniquement `<nom> OK` ou `<nom> ÉCHEC`, jamais une valeur attendue ou obtenue. Codes : 0 tous conformes ; 1 au moins un ÉCHEC ; 2 exécution impossible, avec un message qui dit lequel des cas s'applique : `secret SCENARIOS_TOKEN absent`, `dépôt de scénarios inaccessible`, `aucun scénario`, `<nom> : attendu.json manquant`, `<nom> : attendu.json invalide` (le 2 prime sur le 1, il n'est jamais vert dans ces cas).

`python scripts/scenarios.py --cloner <url> <destination>` clone le dépôt (`git clone --depth 1`, `GIT_TERMINAL_PROMPT=0`) avec le secret `SCENARIOS_TOKEN` (lecture seule) : en-tête `Authorization: Basic` (`x-access-token:<jeton>` en base64) passé par l'environnement, jamais par la ligne de commande.

Le job CI `scenarios-caches` (`.github/workflows/scenarios.yml`) clone le dépôt, lance les scénarios et est obligatoire : un scénario rouge bloque la version. Un scénario rouge rend le check rouge, et un check rouge bloque la fusion si `scenarios-caches` est requis par la protection de `master` (voir « Usine »). Sur une `pull_request` venant d'un fork, GitHub ne fournit pas le secret : le job sort alors avec le code 2.

Limite : l'accès au dépôt caché est une interdiction, pas une barrière technique. `.claude/settings.json` interdit à Claude Code de le cloner ou de le lire (règles `deny` sur Bash, Read, Grep, Glob et WebFetch) et un test vérifie ces règles, mais un autre outil, une commande non couverte par un motif ou un humain peuvent toujours le lire.

## Usine (issue → PR)

Une issue ouverte par `morgan2023972` reçoit le label `factory` : le workflow `.github/workflows/factory.yml` lance Claude Code (`anthropics/claude-code-action@v1`, secret `CLAUDE_CODE_OAUTH_TOKEN`). L'agent suit `CLAUDE.md` (et le skill `ajouter-traceur` pour un traceur), pousse la branche `factory/issue-<n>` (jamais `master`) et ouvre une PR « Closes #n » avec un commit `tests:` puis un commit `feat:` (`src/` et `README.md` seulement). Il active ensuite la fusion automatique avec la seule commande autorisée `gh pr merge --auto --rebase factory/issue-<n>` : la PR est fusionnée par GitHub dès que tous les checks requis sont verts.

- **Pas de lancement** sans le label `factory`, pour une issue d'un autre auteur ou une issue fermée.
- **Branche créée par le workflow.** L'étape « Créer la branche de l'usine », avant l'agent, récupère `master` à jour (`git fetch origin master`) et crée `factory/issue-<n>` depuis `origin/master`, jamais depuis une branche distante restante. L'agent est déjà dessus ; `git checkout` et `git switch` lui sont refusés. Si la branche existe déjà sur origin (`git ls-remote`), l'étape commente l'issue (« branche déjà existante », avec le lien du run), pose `bloqué` et arrête le run en rouge avant l'agent. Le bilan voit alors `USINE_DEJA_SIGNALE=1` et ne commente pas une seconde fois. Pour rejouer, supprimer la branche (et fermer sa PR) puis reposer `factory`.
- **Consignes de commande.** L'agent fait une seule commande par appel Bash, sous la forme exacte autorisée, sans `|`, `;`, `&&`, boucle ni variable shell. Il lit la sortie de `lire_page.py` en entier, sans grep ni head. Il écrit fixtures et tests avec l'outil Write, jamais par un script ou un heredoc. Si une commande nécessaire est refusée, il commente l'issue en citant la commande refusée, puis pose `bloqué` ; il ne termine jamais par un simple texte.
- **Échec** (traceur inventé, source officielle introuvable après au moins 8 pages lues dont 3 atteintes par lien, déjà détecté…) : l'agent commente l'issue avec la raison et toutes les URL essayées, pose le label `bloqué`, n'ouvre aucune PR. Sans URL dans l'issue, il cherche lui-même la page officielle (WebSearch puis WebFetch).
- **Jamais en silence : l'étape finale « Bilan »** (`if: always()`, dernière étape de `factory.yml`). Elle lit par l'API les événements de l'issue, ses commentaires et les PR de la branche `factory/issue-<n>`, et compare tout au label `factory` de ce run (le dernier posé avant le début du run, horodaté par la première étape). Le run est vert si une PR `factory/issue-<n>` du dépôt a été ouverte après ce label, ou si le label `bloqué` ET un commentaire de `claude[bot]` ont été posés après lui. Un `bloqué` ou un commentaire antérieur au run, une PR d'une autre branche ou d'un fork ne comptent pas. Sinon l'étape commente l'issue (« fin sans résultat » et le lien du run), pose `bloqué` et met le job en rouge. La logique est un script de l'étape, exécuté tel quel par les tests. L'étape tourne sous le shell par défaut de GitHub (bash -e, `-eo pipefail`) : le `-e` est suspendu le temps du script de bilan, pour que son code 3 (ou 1, données illisibles) mène bien au commentaire et à `bloqué` ; un appel `gh` en échec rend l'étape rouge, jamais verte. Les tests exécutent le bloc `run:` entier, extrait de `factory.yml`, sous `bash --noprofile --norc -eo pipefail`, avec un faux gh placé en tête du PATH qui note ses appels.
- **Lecture des pages : `scripts/lire_page.py`.** WebFetch résume les pages : l'agent ne peut pas en recopier un snippet. WebFetch ne sert donc qu'à chercher ; `python scripts/lire_page.py <url>` lit (HTML statique, stdlib, aucun JavaScript) et affiche le texte exact : blocs `<pre>` octet pour octet, fins de ligne LF, `<script>` et `<style>` écartés. `--chaine-json <clé>` affiche décodées les chaînes JSON de cette clé (snippets donnés comme exemple de réponse d'API) : le décodage est fait par l'outil, jamais par l'agent. Le snippet des fixtures est la sortie de l'outil recopiée telle quelle. Refus sans requête (code 2) : URL non https, adresse IP, `localhost`, nom sans point, identifiants dans l'URL, redirection vers l'un d'eux. Code 2 aussi pour un 404, un délai dépassé, un type non textuel ou une page sans texte ; ce code 2 compte comme une page essayée.
- **Pages rendues en JavaScript : `--navigateur`.** `python scripts/lire_page.py <url> --navigateur` (avec ou sans `--chaine-json <clé>`) charge la page dans Chromium headless via Playwright, attend la fin du chargement (`wait_until="load"`, pas `networkidle`) puis la stabilité du texte (1 s sans changement, 5 s au plus), et applique les mêmes règles d'extraction. Délai par défaut 30 s (`--delai` le change). Playwright n'est importé qu'avec cette option ; il est installé dans `factory.yml` et `verifier.yml` (étape « Installer Playwright et Chromium ») et en dépendance optionnelle (`pip install ".[navigateur]"`). Chaque requête du navigateur, redirections et sous-ressources comprises, passe par le même contrôle d'URL. Une redirection est contrôlée avant que le navigateur ne la suive (la requête part de l'outil, sans suivre la redirection). Les lignes vides de début et de fin du texte rendu sont retirées (mise en page du DOM) ; le contenu des blocs `<pre>` reste intact. Les tests marqués `navigateur` sont ignorés sans Playwright sur un poste, mais exécutés (et rouges si Playwright manque) en CI. Le skill `ajouter-traceur` et le prompt de l'agent demandent de réessayer avec `--navigateur` quand le texte est vide ou ressemble à un chargement JavaScript.
- **Documents PDF : `lire_page.py` lit les PDF.** Une réponse `application/pdf` (ou dont les octets commencent par `%PDF-`) est lue avec pypdf, importé seulement pour un PDF : le texte des pages, dans l'ordre, sort comme celui d'une page web, et `--chaine-json` s'y applique (avec `--liens`, la sortie est vide). Code 2 avec un message clair pour un PDF sans texte (scanné : aucune reconnaissance de caractères), corrompu, tronqué, chiffré ou de plus de 200 pages, et pour pypdf absent (`pip install pypdf`). L'en-tête `Accept` demande aussi `application/pdf` ; les 401/403, délais et refus d'URL sont inchangés. pypdf est installé à une version exacte (`pip install pypdf==7.3.1`) par l'étape « Installer pypdf » de `factory.yml` et de `verifier.yml`, comme Playwright : ce n'est pas une dépendance de l'outil (`src/`, `pyproject.toml`). Les tests marqués `pdf` sont ignorés sans pypdf sur un poste, mais exécutés (et rouges si pypdf manque) en CI. Les PDF de test sont fabriqués par les tests et lus par un faux ouvreur en processus : le mode statique n'accepte pas l'hôte local de test (`LIRE_PAGE_HOTE_TEST` exige `--navigateur`).
- **Recherche de la source : `--liens` et méthode imposée.** `python scripts/lire_page.py <url> --liens` (avec ou sans `--navigateur`) affiche, au lieu du texte, les liens `<a href>` de la page : une ligne par lien, `URL<TAB>texte du lien` (espaces du texte regroupés). Les URL sont absolues, calculées depuis l'URL finale de la page ou depuis `<base href>` ; seuls `http` et `https` sont gardés (ni `mailto:`, ni `javascript:`, ni ancre seule) ; le fragment est retiré, les doublons aussi (le premier est gardé) ; rien n'est pris dans `<script>`, `<style>` ni `<template>`. Une page sans lien donne une sortie vide et le code 0 ; les 401/403, délais et URL refusées donnent le code 2, comme la lecture du texte, sans contournement anti-robot. `--liens` est incompatible avec `--chaine-json`. Aucune règle d'allowlist de plus : `Bash(python scripts/lire_page.py:*)` couvre `--liens`. La méthode, identique dans le prompt, le skill et `CLAUDE.md`, ne cite aucun éditeur : documentation développeur de l'éditeur, puis son centre d'aide, puis les liens des pages déjà lues dont le texte ou l'URL contient pixel, install, base code, manual, event ou setup, sur le domaine de l'éditeur (son domaine principal et ceux des pages officielles déjà lues). Une source n'est déclarée introuvable qu'après au moins 8 pages lues dont 3 atteintes par lien (code 2 compris ; une page relue avec `--liens` ne compte qu'une fois) ; un traceur inventé est bloqué après au moins 3 recherches distinctes sans aucun domaine officiel identifié. Le commentaire `bloqué` liste chaque page lue avec sa provenance (recherche, ou lien depuis une autre page) et la raison du rejet.
- **Documentation développeur avant `bloqué`.** Pour un traceur réel, l'agent ne déclare la source introuvable qu'après avoir essayé au moins une page de documentation développeur de l'éditeur (un traceur inventé n'a pas d'éditeur : il reste soumis à la règle des 3 recherches). Si toutes les pages lues sont refusées (401/403), il essaie quand même une page de documentation développeur ou d'API, trouvée par recherche : un sous-domaine `developers.`, `docs.` ou `api.`, un autre domaine ou un chemin `/developers/` ne sont que des exemples. Si elle est lisible, il suit ses liens avec `--liens`. Le commentaire `bloqué` distingue les pages refusées (401/403) des pages lues sans snippet.
- **Provenance dans la PR.** Le corps de la PR donne l'URL de la source, sa date affichée et sa provenance (« recherche » ou « lien depuis <URL> »).
- **Rejeu sans mémoire.** Une issue déjà commentée `bloqué` par l'usine puis relancée : le commentaire précédent n'est pas une preuve (le rejeu du 13/12 s'était fié à « les 14 pages déjà listées restent valables » sans relire les PDF devenus lisibles). L'agent refait toute la méthode de recherche, relit avec l'outil actuel chaque URL qui avait donné un code ≠ 0 lors du blocage précédent, donne dans le nouveau commentaire le résultat de cette relecture pour chacune (une page qui échoue encore garde son nouveau code et sa raison) et applique toujours la règle des 8 pages.
- **Aucun mot-clé de fermeture dans un message de commit.** Le message de la V2.3.4 contenait, dans la sortie pytest recopiée, un exemple de commande avec un mot-clé de fermeture et le numéro réel de l'issue : poussé sur `master`, il a fermé l'issue, et l'usine (qui exige une issue ouverte) a ignoré le rejeu. Trois barrières : aucun fichier de `tests/` ne contient un mot-clé de fermeture (close, fix, resolve et leurs formes, sans tenir compte de la casse) suivi d'un numéro autre que 0 ou 99999 (test sur tout `tests/`) ; le hook `commit-msg` (`scripts/controle_message.py`) refuse tout message qui en contient un, quel que soit le préfixe (`#n` ou `propriétaire/dépôt#n` ; 0 et 99999 tolérés) ; la sortie pytest que `tests: ajouter` recopie est neutralisée avant ce contrôle (« Closes #18 » devient « Closes ＃18 », dièse pleine chasse). Seul `pr-body.md` porte « Closes #n » pour la PR de l'usine ; aucun message de commit n'en porte.
- **Corps de la PR : un fichier, pas la ligne de commande.** Le corps multiligne passé à `gh pr create --body "…"` était refusé (l'agent recommençait en une ligne). L'agent écrit désormais le corps avec l'outil Write dans `pr-body.md` (racine du dépôt, fichier non suivi, jamais ajouté à un commit), puis lance exactement `gh pr create --head factory/issue-<n> --fill-first --body-file pr-body.md` : le titre vient du premier commit, le corps du fichier. L'allowlist ne contient plus qu'une règle exacte pour `gh pr create` (sans joker, sans `--title` ni `--body`) ; elle ne contient pas `--base`, car `gh` prend la branche par défaut (`master`) et que l'allowlist ne doit jamais contenir ce mot (`tests/test_ci_v19.py`).
- **Fixtures adaptées.** La fixture 1 est toujours le snippet officiel recopié tel quel. Une fixture adaptée (une autre fixture, quand le snippet ne peut pas servir tel quel) est permise si elle est marquée « adaptée » avec sa raison, dans un commentaire de la fixture ET dans le corps de la PR (« Fixtures adaptées : <nom> : <raison> », ou « aucune »).
- **Nom du fichier de tests.** `tests/test_traceur_<nom>.py`, où `<nom>` est le nom d'affichage complet du traceur, en minuscules et sans espaces, comme dans le sujet du commit `tests: ajouter <Traceur>` : le hook (`scripts/hook_tests_ajouter.py`) exige ce nom exact. La règle est écrite dans le prompt et le skill avant toute écriture, et un test confronte leurs exemples au hook lui-même. Le doublon `tests/test_traceur_reddit.py`, commité sous un mauvais nom lors d'un rejeu, a été supprimé.
- **Trace de l'agent.** L'étape « Trace de l'agent » copie le fichier d'exécution de `claude-code-action` dans l'artefact `trace-agent-issue-<n>-run-<id>`, conservé 7 jours, même en cas d'échec. La trace est publique : toute personne qui peut lire le dépôt peut la télécharger. Les secrets y sont masqués (valeurs exactes de `CLAUDE_CODE_OAUTH_TOKEN` et du jeton du workflow, puis jetons GitHub, Anthropic, JWT et en-têtes `Bearer` par motifs) avant l'envoi ; les journaux du run sont masqués par GitHub. La même étape affiche dans le log, sans télécharger l'artefact, les refus de l'agent (`refus : N` puis chaque commande refusée) et les 1 500 premiers caractères de son dernier message, tirés du texte déjà masqué. Un fichier absent ou illisible donne « trace absente » ; l'étape reste verte et le bilan suit.
- **Check rouge, pas de fusion.** Un check rouge (`verifier`, `scenarios-caches` ou `garde-chemins`) empêche la fusion : l'auto-merge attend, il ne contourne rien. C'est la protection de `master` qui le garantit (checks requis), pas l'agent.
- **`garde-chemins`** (`.github/workflows/garde-chemins.yml`, `pull_request_target` vers `master`, permissions `contents: read` et `pull-requests: read`, aucun checkout) : liste les fichiers de la PR par l'API et n'accepte que `tests/`, `src/` et `README.md`. Tout autre chemin, `.github/`, `scripts/`, `.claude/`, `pyproject.toml` et `CLAUDE.md` compris, le rend rouge, même si la PR modifie `verifier.yml`. C'est lui, et non l'absence de permission de l'app Claude, qui empêche l'agent de modifier ses propres garde-fous.
- **Jeton** : celui de l'app Claude GitHub (OIDC), qui a la permission `workflows`. Il est interdit à l'agent d'éditer `.github/`, `scripts/`, `.claude/`, de forcer un push ou d'utiliser `--no-verify`, mais seul `garde-chemins` l'impose réellement (voir « Limites connues »).
- **CI d'une PR vers `master`** : les workflows `verifier` et `scenarios` tournent aussi sur `pull_request`. `verifier` lance le `verifier.py` **de la base** avec `--pr <base>` : commits `tests:` (au moins un) puis commits `feat:` (au moins un), aucune fusion, aucun chemin de `.github/`, `scripts/`, `.claude/`, `pyproject.toml`, puis le contrôle habituel (`tests/` figé après le dernier `tests:`, pytest). Les règles `--pr` s'exécutent avant pytest : rouge sans lancer les tests.
- **Secret des scénarios** : `SCENARIOS_TOKEN` n'est présent que dans l'étape de clonage, qui s'exécute avant tout code de la PR, avec le `scripts/` de la base et `persist-credentials: false` ; l'étape qui exécute les scénarios n'a aucun secret.
- **Prérequis** : l'app Claude GitHub installée sur le dépôt, les secrets `CLAUDE_CODE_OAUTH_TOKEN` et `SCENARIOS_TOKEN`, les labels `factory` et `bloqué`, et les réglages GitHub : « Allow auto-merge » et fusion par rebase seule, protection de `master` avec PR obligatoire, checks `verifier`, `scenarios-caches` et `garde-chemins` requis, historique linéaire.

## Tests

### Vérificateur : `python scripts/verifier.py [<commit_tests>] [--sans-reseau] [--rapide]`

Sans argument, la référence est le dernier commit dont le message commence par `tests:` (code 2 s'il n'y en a pas).
Une référence explicite doit elle aussi être un commit `tests:`, et être le DERNIER : un commit `tests:` postérieur donne le code 2
(« la référence n'est pas le dernier commit tests: »). La référence est toujours le dernier commit `tests:` de la version, jamais le HEAD d'un commit d'implémentation.

Règles de chemins (constantes en tête du script) :

- `PROTEGES` = `tests/`, `scripts/`, `pyproject.toml`, `.claude/`, `.github/` : ne changent que dans un commit `tests:`.
- `AUTORISES` = `src/`, `README.md`, `CLAUDE.md` : seuls chemins que les commits non `tests:` peuvent toucher.

Depuis la référence, chaque commit non `tests:` est contrôlé ; les modifications non commitées (indexées ou non) hors `AUTORISES`
et les fichiers non suivis dans `PROTEGES` le sont aussi. Une violation donne le code 1, les fichiers sont listés sur stdout et pytest n'est pas lancé.
Sinon le script lance `python -m pytest -v` (sans variables `GIT_*`) en parallèle (`-n auto`, pytest-xdist) sauf s'il tourne déjà dans un worker xdist ou si xdist est absent, écrit la sortie brute (stdout+stderr) dans `resultat-tests.txt`
et l'affiche en direct (mêmes octets), et sort avec 0 si pytest est vert, 1 sinon. Les informations de contrôle (référence retenue, détail des violations) vont sur stderr.
Code 2 : dépôt git invalide, hash inexistant, référence qui n'est pas le dernier commit `tests:`, ou aucun commit `tests:`.
`--sans-reseau` exclut les tests marqués `reseau` (`-m "not reseau"`), `--rapide` ceux marqués `lent` (tests qui créent des dépôts git temporaires ou lancent le hook) ; les deux se combinent (`-m "not reseau and not lent"`). Le message d'un refus pour un fichier hors périmètre cite les chemins autorisés (`AUTORISES`).

### Hook git : `python scripts/installer_hook.py`

Installe `.git/hooks/commit-msg` (relancer l'installateur remplace le hook ; un hook étranger est sauvegardé en `commit-msg.avant-installation`).
Pour un message `tests: ajouter <Traceur>`, le hook lance `tests/test_traceur_<nom>.py` (nom en minuscules, sans espaces) : il refuse le commit si le fichier est absent, si un test est vert ou si pytest ne sort pas en échec d'assertion, et sinon ajoute la sortie pytest brute à la fin du message. Il laisse passer tout autre message qui commence par `tests:`. Sinon il refuse le commit s'il reste des modifications non indexées sur des fichiers suivis
(« indexe ou git stash »), puis lance `scripts/verifier.py --sans-reseau --rapide` et bloque le commit si le code n'est pas 0, en affichant la sortie.
Sous Windows, Git for Windows exécute le hook avec son `sh` ; le hook appelle le chemin absolu de l'interpréteur Python qui a lancé l'installateur
(il ne dépend pas du `PATH`) et il est écrit avec des fins de ligne LF. Si cet interpréteur disparaît (venv supprimé), relancer l'installateur.
Le contournement (`git commit --no-verify`) est interdit par `CLAUDE.md` et par `.claude/settings.json`.

### CI GitHub

`.github/workflows/verifier.yml` (ubuntu-latest, Python 3.11, `fetch-depth: 0`, pytest et pytest-xdist) lance `python scripts/verifier.py` sur chaque `push` et `pull_request` : référence automatique et suite COMPLÈTE (tests `reseau` et `lent` inclus). Le hook local, lui, ne lance que les tests rapides ; la durée dépend fortement du poste (le coût vient du démarrage de Python pour chaque test de thème).

Un second workflow, `.github/workflows/scenarios.yml` (job `scenarios-caches`), exécute les scénarios cachés : voir « Scénarios cachés ». Un troisième, `.github/workflows/garde-chemins.yml` (job `garde-chemins`, `pull_request_target`), filtre les chemins des PR : voir « Usine (issue → PR) ».

Un quatrième, `.github/workflows/reseau-externe.yml` (job `reseau-externe`, sur `push` vers `master`, chaque lundi et à la demande), lance `python -m pytest -m reseau_externe` avec `RESEAU_EXTERNE=1` : les tests de `lire_page.py` sur la vraie page officielle de Snap. Il est non requis : un échec signale qu'une page a changé, il ne bloque aucune fusion. Sans `RESEAU_EXTERNE=1`, ces tests sont ignorés (`tests/conftest.py`), donc `verifier` n'en dépend pas.

Limites : les commits de fusion sont lus parent par parent, sans test dédié.

`python -m pytest -v` (pytest en dépendance de dev). Un mini-thème par critère dans `tests/fixtures/`, plus une copie figée de Dawn v16.2.0 (E1).
Le test d'installation (G1, marqueur `reseau`) crée un venv temporaire et nécessite PyPI ; `python -m pytest -m "not reseau"` l'exclut ; `-m "not lent"` exclut les tests de dépôts git et de hook. pytest-xdist est une dépendance de développement (`pip install ".[dev]"`) : l'outil lui-même reste en bibliothèque standard.
Les tests marqués `pdf` (lecture de PDF par `scripts/lire_page.py`) ont besoin de pypdf, qui n'est pas une dépendance de l'outil : `pip install pypdf` pour les lancer sur un poste (la CI installe `pypdf==7.3.1`) ; sans pypdf ils sont ignorés hors CI.
