---
name: sauvegarde-sans-payer
description: Débloquer la sauvegarde d'une application auto-hébergée (santé degraded/backup_old vers ok) avec un stockage S3 gratuit (Cloudflare R2) sans payer. Utilise ce skill quand une sauvegarde auto-hébergée est absente ou trop vieille.
---

# Fiche 2 — Débloquer la sauvegarde d'une application auto-hébergée, sans payer

**But :** passer une santé `degraded`/`backup_old` à `ok` avec une sauvegarde fraîche prouvée. (Session de référence : Ollobu, 28/12.)

1. Lire l'écran de santé : si `backup_old`, la dernière sauvegarde est trop vieille ou absente.
2. Aller dans Réglages → Compte : si la sauvegarde affiche « Pas configurée », aucun bouton ne peut partir — c'est là que ça se règle, pas ailleurs.
3. Choisir un stockage S3 gratuit : Cloudflare R2 (10 Go gratuits, sans carte). Créer un bucket privé dédié, dans la région proche.
4. Créer un jeton d'accès limité à ce seul bucket.
5. Dans l'application : saisir le stockage, **générer la clé de sauvegarde et l'enregistrer soi-même hors du serveur, sans quitter la page** (la première clé a été perdue parce que la page a été quittée avant l'enregistrement final).
6. Valider la clé → connecter → tester → enregistrer → lancer la première sauvegarde → attendre la fin → revérifier la santé.
7. Régler la sauvegarde nocturne (03 h 00) et la rétention (7 quotidiennes, 4 hebdomadaires).

**Pièges :** quitter la page avant l'enregistrement final ; faire passer une clé ou un jeton par le chat ; croire qu'un clic « Sauvegarder » suffit quand rien n'est configuré.

**Vérification :** santé revenue à `ok` ; taille et durée de la première sauvegarde notées (4,5 Go en 29 min 31 s pour Ollobu).
