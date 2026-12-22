# Contrat du fichier rapport.json (format rapport-v1)

Ce contrat est partagé entre l'analyseur de thème (ce dépôt) et le futur scanner de boutique (V3).
Les trois dossiers de cette fixture (`statique/`, `dynamique/`, `fusionne/`) en sont les exemples de référence :
le dépôt du scanner les recopie à l'identique et vérifie les mêmes empreintes SHA-256.

## Un dossier de rapport

Un rapport est un dossier qui contient `rapport.json` et les fichiers que ses sources désignent
(`analyse.json` pour la source statique, `scan.json` pour la source dynamique), tous dans ce même dossier.

## Racine de rapport.json

- `format` : toujours `rapport-v1`.
- `client`, `boutique`, `date` : des chaînes de caractères.
- `sources` : une liste non vide d'objets (les sources).

## Chaque source

- `type` : une chaîne non vide (`statique` ou `dynamique` ; tout autre type est reconnu comme « non pris en charge »).
- `version_outil` : une chaîne.
- `code_sortie` : un entier, 0, 1 ou 2 (ni texte, ni décimal, ni booléen).
- `fichier` : le nom d'un fichier du même dossier. Un nom simple : pas de `/`, pas de `\`, pas de `..`,
  pas de `:`, pas de chemin absolu.

## Champs propres à chaque type

- `statique` ajoute `theme` (chaîne).
- `dynamique` ajoute `url` (chaîne) et `pays` (chaîne, vide si non déclaré).

## Règles d'ensemble

- Au plus une source par type.
- L'ordre des sources n'a aucun sens : un lecteur retrouve chaque source par son type.
- Le code global d'un rapport est le pire des codes de ses sources : 2 l'emporte sur 1, qui l'emporte sur 0.
- Le contenu de `scan.json` n'est pas figé ici : l'analyseur vérifie seulement que c'est un objet JSON.
  Son affichage détaillé est prévu en V4. Le `scan.json` de référence n'est qu'un exemple de forme.

## Écriture des fichiers de référence

UTF-8 sans BOM, fins de ligne LF, JSON indenté de 2 espaces, un saut de ligne final.
Les octets sont identiques sous Windows et sous Linux.
