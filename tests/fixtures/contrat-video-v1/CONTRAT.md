# Contrat `video-v1`

Ce que l'interface des rapports (`analyseur-statique-theme-shopify`) transmet à `scanner-boutique video` pour fabriquer la
vidéo du rapport client. Le fichier est du JSON en UTF-8. Les nombres et les noms sont ceux de la version client du
rapport : la vidéo ne recalcule rien. Toutes les clés sont obligatoires, sauf `pages.ajout`, aucune autre n'est acceptée (une note interne
ne peut donc pas passer).

| Clé | Valeur |
|---|---|
| `schema` | `"video-v1"` |
| `boutique` | adresse affichée |
| `date` | date en toutes lettres (« 22 décembre 2026 ») |
| `fictif` | `true` : la vidéo porte « ESSAI, DONNÉES FICTIVES » |
| `verifications.theme` | `fait`, `partiel` (fichiers illisibles) ou `non_fait` |
| `verifications.avant` | `fait` ou `non_fait` : la visite avant l'accord |
| `verifications.refus` | `fait` ou `non_fait` ; `fait` exige `avant` à `fait` |
| `pages` | `null` sans visite, sinon `visitees` (nombre, au moins 1) et `non_visitees` (noms, en minuscules) ; `ajout` : `true` si un article a été ajouté au panier pendant la visite, sinon la clé est absente |
| `avant` | outils actifs avant l'accord (`nom`, `description`), les plus prioritaires d'abord ; sans visite, ceux que le thème prévoit |
| `apres_refus` | `null` si le refus n'a pas été testé, sinon `reviennent` (noms des outils qui déposent un cookie), `contactes` (nombre d'outils encore contactés, sans cookie) et `services` (nombre de services à identifier encore actifs) |
| `autres_a_corriger` | points à corriger absents de `avant` et de `reviennent` |
| `a_confirmer` | points à confirmer absents de `avant` |
| `bandeau_a_confirmer` | `true` si tous ces points sont des outils que le bandeau semble bloquer |
| `a_identifier` | services à identifier |

Les fichiers de ce dossier sont fictifs. Ils sont copiés à l'identique dans les deux dépôts ; leurs empreintes SHA-256 sont
vérifiées de chaque côté.
