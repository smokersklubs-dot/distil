---
name: qualifier-grosse-pr-empilee
description: Qualifier et fusionner une grosse PR empilée de réconciliation sans écraser le travail déjà fusionné, puis fermer proprement en bloc toutes les PR absorbées. Utilise ce skill avant toute fusion massive de PR.
---

# Fiche 17 — Qualifier et fusionner une grosse PR empilée, puis fermer sa chaîne en bloc

**But :** intégrer une très grosse PR de réconciliation sans écraser le travail déjà fusionné, puis fermer proprement toutes les PR qu'elle absorbe. (Session de référence : Ollobu PR #478, 29/12 — fusionnée dans `main` à `cf53ef5f`, 76 fermetures exécutées, 25 PR ouvertes restantes revérifiées.)

1. **Avant la fusion** : revérifier la tête de la PR, la CI **complètement** verte (tous les jobs conclus, pas seulement la majorité), `main` inchangé depuis le relevé, et l'état fusionnable propre. L'ordre de fusion vient de Bernard, explicitement.
2. Sortir la PR du mode brouillon, puis fusionner par commit de fusion (chaque écriture passe par sa carte d'approbation).
3. **Contrôle d'intégrité post-fusion, par lecture sur le nouveau `main`** : pour chaque travail antérieur à protéger, choisir un marqueur concret (une fonction, un fichier) et vérifier sa présence — aucun écrasement doit être constaté avant d'aller plus loin.
4. **Fermetures en bloc** : chaque PR absorbée reçoit d'abord un commentaire qui dit par quoi elle est absorbée et que sa branche est conservée, puis est fermée ; journaliser chaque fermeture.
5. Recompter les PR ouvertes par lecture et les classer (à retravailler / à qualifier) ; le bilan écrit sépare code livré, production et prêt clients — une fusion ne change que le premier.

**Pièges :** fusionner sur une CI encore en cours ; rejouer une écriture sur la seule foi du journal local après une interruption ou une erreur serveur — une erreur 500 peut cacher une fermeture réussie : **revérifier l'état réel avant de reprendre, ne jamais refermer ce qui est déjà fermé** ; présenter la condition de recette réelle comme remplie parce que la fusion a eu lieu (elle reste due, simplement déplacée après le déploiement).

**Vérification :** nouveau `main` relu après fusion ; marqueurs d'intégrité présents ; nombre de PR ouvertes revérifié par lecture ; bilan écrit avec les trois axes séparés.
