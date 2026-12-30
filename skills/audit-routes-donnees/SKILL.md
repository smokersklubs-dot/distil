---
name: audit-routes-donnees
description: Auditer en circuit fermé les routes, écrans, données/migrations et workflows d'une application à partir du registre déclaratif. Utilise ce skill pour prouver qu'aucune route, donnée ou automatisation n'est perdue.
---

# Fiche 15 — Auditer routes, données et workflows d'une application en circuit fermé

**But :** prouver qu'aucune route n'est perdue, qu'aucune donnée ne se perd en route, et que chaque automatisation a un début et une fin. (Session de référence : SKLUBS OS, 29/12 — 51 écrans, 85 routes API, 22 workflows, verdict sain.)

1. Partir du **registre déclaratif** (liste des écrans + catalogue du menu + chaîne de rendu de la coquille) plutôt que de cliquer écran par écran : tout écran déclaré doit être relié au menu ou à une fiche de détail, et la chaîne doit se terminer par un écran générique (aucun écran blanc possible, adresse inconnue = 404 propre).
2. Inventorier les routes API une par une, passerelles comprises ; distinguer les anciennes portes **volontairement fermées** (réponse propre avec explication) des routes mortes.
3. Données : vérifier les migrations dans l'ordre, les absences **décidées et écrites dans le code** séparées des trous, les empreintes au démarrage, et comparer les comptes réels avant/après une migration (ils doivent être identiques).
4. Workflows : les classer en trois familles — registre descriptif, workflow réellement exécuté par l'application, modèles en attente de validation — pour ne jamais confondre « en pause au registre » et « arrêté en production » ; un registre créé mais non alimenté se signale comme branchement à finir, pas comme panne.
5. Classer les problèmes par gravité et dire ce qui n'a **pas** été ré-exécuté (lecture statique ≠ recette relancée).

**Pièges :** déclarer « tout marche » après un clic par écran ; traiter un modèle en attente de validation comme un orphelin ; confondre absence de preuve et perte de données.

**Vérification :** comptes avant/après identiques ; liste des routes avec leur statut ; problèmes classés, aucun de gravité haute laissé sans suite nommée.
