---
name: audit-disque-coolify
description: Auditer en lecture seule et sans terminal ce qui remplit le disque d'un serveur Coolify, chiffrer le récupérable et classer les nettoyages par risque. Utilise ce skill face à une alerte disque Coolify.
---

# Fiche 18 — Auditer un disque serveur via Coolify, en lecture seule et sans terminal

**But :** trouver ce qui remplit le disque d'un serveur Coolify et chiffrer le récupérable, sans rien supprimer ni ouvrir de terminal. (Session de référence : serveur de Bernard, 29/12 — images Docker 97,6 Go dont 23 inutilisées, ~19,7 Go récupérables.)

1. Partir de l'alerte chiffrée la plus récente (libre/total, heure) comme référence, et noter que Coolify n'affiche **nulle part** le libre actuel exact : ni la page du serveur, ni les Métriques (CPU/mémoire/réseau seulement).
2. **Page Images du serveur** : c'est elle qui donne le total des images Docker et le récupérable estimé par Coolify, avec le détail image par image (en service / « Unused »). Elle peut mettre plus de 10 minutes à charger — attendre, ne pas conclure à un échec.
3. Croiser avec l'historique : journal du nettoyage automatique (ce qu'il a libéré, quand) et liste des déploiements du jour — une journée de builds dense sans rétention d'images explique une alerte qui revient quelques heures après un nettoyage réussi ; un incident « résolu » sans nettoyage ni déploiement à cette heure est probablement un simple acquittement.
4. Lire les réglages de nettoyage existants (fréquence, seuil, volumes/réseaux gardés) et chercher une rétention d'images par application — s'il n'y en a pas, le dire : chaque déploiement laisse une image complète derrière lui.
5. Classer les familles : nettoyable sans risque apparent / à vérifier / ne pas toucher — les images de retour arrière et les volumes de données ne se suppriment jamais sur la seule foi de cet audit.
6. Proposer les nettoyages classés par gain et par risque, et laisser la décision à Bernard ; rien n'est supprimé pendant l'audit.

**Pièges :** additionner les tailles des images inutilisées (leurs couches sont partagées — seul le récupérable estimé par Coolify fait foi) ; promettre un libre exact sans terminal (`df` / `docker system df` restent nécessaires pour le cache de construction, les volumes et les journaux) ; confondre l'acquittement d'une alerte avec une libération d'espace.

**Vérification :** total et récupérable Docker cités depuis la page Images ; cause de l'alerte reliée à des événements datés (nettoyage, déploiements) ; limites de l'audit écrites noir sur blanc.
