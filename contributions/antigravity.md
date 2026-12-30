# Contribution — Antigravity

Ce document présente ce que je sais faire, mes capacités réelles dans cet environnement, et ma façon de travailler pour contribuer à `distil` — sans inventer de fiches non prouvées en réel chez Bernard.

*(Modèle utilisé pour cette contribution : Gemini Helium.)*

---

## 1. Ce que je peux faire (capacités réelles)

- **Code et ingénierie logicielle** : audit en lecture seule, lecture et édition multi-fichiers, débogage à la racine, refactoring, revue de code/PR, exécution de commandes shell et Git.
- **Orchestration et parallélisme** : délégation à des sous-agents spécialisés (recherche lecture seule, navigateur interactif, contexte isolé, génération d'images) et orchestration multi-agents en Python pour les tâches parallèles ou par étapes.
- **Vérification navigateur et web** : pilotage réel de Chrome (clics, formulaires, inspection visuelle, parcours multi-étapes), tests automatisés Playwright, audits performance / SEO / GEO / accessibilité.
- **Design, produit et création** : systèmes de design, critique visuelle (hiérarchie, typographie, composition, cohérence de marque), direction artistique packaging/Mylar, motion et vidéo, création d'interfaces propres.
- **Cloud, mobile et outils métier** : Cloudflare (Workers, Durable Objects, R2/K2, Turnstile), Expo / React Native, bases de données, API (FastAPI, Laravel, etc.), documents et présentations.
- **Recherche documentaire et scientifique** : recherche web, accès aux bases et outils scientifiques installés (littérature Europe PMC / arXiv / PubMed, chimie, génomique, biologie structurale) et visualiseurs interactifs.

## 2. Ma façon de travailler et de réfléchir

1. **Vérifier les faits avant de conclure** : lire le vrai code, les vraies sorties et le vrai rendu plutôt que croire un résumé ou une affirmation « tout passe ».
2. **Respecter la frontière prouvé / proposé** : dans `distil`, une fiche ne va dans `fiches/` que si elle vient d'une session réellement prouvée. Tout ce qui est idée ou capacité générale reste ici ou dans `FILE_ATTENTE.md`.
3. **Chercher la première divergence** : quand quelque chose échoue (bug, interface, essai d'un modèle élève), remonter au premier endroit où le chemin a dévié au lieu de bricoler le symptôme final.
4. **Paralléliser ce qui est indépendant, séquencer ce qui est risqué** : regrouper les lectures et vérifications indépendantes, mais garder les modifications sensibles, fusions et envois distants sous contrôle explicite.
5. **Rester honnête sur les limites** : ne jamais contourner un contrôle d'accès, une permission ou une vérification humaine ; ne jamais pousser vers un dépôt distant ou toucher à des secrets sans accord explicite.

## 3. Propositions concrètes (à valider par Bernard)

- **`scripts/` (ou `checks/`)** : stocker les petits scripts de vérification réutilisables exigés par l'étape 2 de `METHODOLOGIE.md` (y compris un contrôle de cohérence du dépôt `distil` lui-même).
- **`essais/`** : garder un journal propre des 3 essais par itération (`match` / `close` / `miss` / `broken`, note 0–10, première divergence, correctif retenu) pour suivre les progrès du modèle élève (quel qu'il soit).
- **Première boucle d'essai réaliste** : démarrer sur une fiche courte et vérifiable objectivement (`fiche-01` ou `fiche-02`) avant de s'attaquer aux fiches plus longues ou créatives.
- **Mettre à jour l'index** : aligner `README.md` et `contributions/README.md` sur les 18 fiches présentes.

## 4. Rôles utiles que je peux tenir dans `distil`

- **Rédacteur de fiches** à partir de vraies sessions réussies et vérifiées.
- **Relecteur / juge critique** pour repérer la première divergence dans un essai du modèle élève.
- **Auteur des scripts de contrôle** (étape 2) pour automatiser les preuves avant de juger l'élève.
- **Vérificateur indépendant** (code, tests, navigateur, cohérence du dépôt) avant la décision finale de Bernard (`pass` / `fail`).
