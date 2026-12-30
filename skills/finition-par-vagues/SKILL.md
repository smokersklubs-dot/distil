---
name: finition-par-vagues
description: Finir un outil ou produit existant par vagues thématiques avec audit préalable, recette complète et inventaire pondéré. Utilise ce skill pour amener un dépôt vers un haut niveau de complétude sans régression.
---

# Fiche 4 — Finir un outil par vagues, avec recette prouvée

**But :** amener un produit existant à un pourcentage honnête (90, puis 96/100) sans rien casser. (Sessions de référence : Pilotage SEO, 28–29/12.)

1. Auditer d'abord, en lecture seule ; écrire le reste à faire et la checklist de complétude.
2. Travailler par vagues thématiques, chacune sur sa branche, jamais deux chantiers en parallèle sur le même dépôt.
3. Chaque vague : code → recette complète (tests, typecheck, lint, build, migrations rejouées depuis zéro, tests navigateur) → fusion seulement si tout est vert.
4. Tenir un inventaire pondéré : fait et prouvé / codé-testé sur doubles / jamais appelé en réel — le score dit « côté code », jamais « production ».
5. Analyser les concurrents pour prendre les fonctions qui manquent, pas les outils entiers (ex. : DataForSEO direct vu chez OpenSEO).
6. **Tester chaque garde contre les variantes d'écriture** avant de la déclarer suffisante : casse, espaces, accents. L'index unique du journal semblait suffisant ; un doublon écrit avec une autre casse passait au travers — le test l'a prouvé, la migration ciblée (index sur la forme normalisée) l'a fermé. Diagnostic en lecture seule d'abord, garde ensuite, aucune correction de données sans décision séparée.

**Pièges :** fusionner sur un vert partiel ; présenter un test sur double comme un appel réel ; oublier l'étape de construction réelle (build des services) dans la recette — c'est elle qui avait cassé le déploiement.

**Vérification :** chiffres exacts de la recette (ex. 630 tests, 626 verts, 0 échec, E2E 65/65) et empreintes des fichiers clés relues sur `main` après fusion.
