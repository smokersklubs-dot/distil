# Fiche 3 — Migrer un CRM en production vers Coolify sans perdre de données

**But :** déplacer une application qui tourne hors Coolify vers Coolify, l'ancien système intact en secours. (Session de référence : SKLUBS OS, 29/12.)
1. Vérifier où tourne vraiment la production (ne pas croire les projets vides de Coolify).
2. Créer la nouvelle application dans Coolify, la déployer en test sur un domaine temporaire.
3. Sauvegarder la nouvelle base vide avant tout import (retour arrière vers l'état démo).
4. Importer les données réelles ; comparer les comptes table par table avec l'ancienne base (organisation, membres, comptes, clients, projets, devis…) : ils doivent être identiques, écarts expliqués un par un.
5. Redémarrer, vérifier la santé et l'écran de connexion ; aucun mot de passe touché.
6. Écrire le plan de bascule avec son retour arrière ; sauvegardes finales des **deux** bases + copie du routage actuel, intégrité vérifiée.
7. Ne basculer que sur le mot explicite de Bernard ; basculer sans les jetons optionnels manquants si l'application répond proprement sans eux ; garder l'ancien en secours.
**Pièges :** basculer avant les sauvegardes finales ; importer les anciennes sessions de connexion ; inventer un jeton manquant.
**Vérification :** comptes identiques des deux côtés ; dumps vérifiés (`pg_restore --list`) ; ancien système toujours en marche après chaque phase.
