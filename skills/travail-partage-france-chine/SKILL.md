---
name: travail-partage-france-chine
description: Faire travailler deux bots privés ensemble via un seul espace partagé explicite (règles automatique / demander / jamais), avec approbation et journal d'audit. Utilise ce skill pour toute collaboration inter-bots sans fuite de données.
---

# Fiche 12 — Faire travailler deux bots ensemble (France–Chine) sans rien fuiter

**But :** un espace de travail partagé entre le bot de Bernard et celui de sa partenaire, où chacun garde ses zones privées. (Session de référence : système de travail partagé, 24/12.)

1. Deux bots **privés** chacun, un seul espace **partagé** explicite entre eux.
2. Trois règles de partage, par type d'information : **automatique** (avancement, documents de travail communs), **demander** (toute sortie vers l'extérieur), **jamais** (marges, coûts internes, mots de passe, clés API).
3. Toute action sensible passe par une **approbation** tracée ; un **journal d'audit** garde qui a partagé quoi, quand.
4. Synchronisation protégée par **jeton révocable** ; les règles sont un design à faire valider par les deux partenaires, pas un accord présumé.
5. Expliquer le système en 7 étapes avant de le brancher en réel (hébergement HTTPS pour l'usage réel).

**Pièges :** partager « pour aller vite » hors des règles ; traiter la règle « jamais » comme négociable ; brancher le réel avant l'explication complète.

**Vérification :** tests du système de partage verts en simulation ; journal d'audit relu ; aucun élément « jamais » dans l'espace partagé.
