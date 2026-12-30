---
name: methodes-de-code
description: Appliquer les méthodes de code communes à tous les projets (audit d'abord, isolation, vagues thématiques, recette complète, correction à la racine, doubles, additif, secrets hors code, inventaire honnête). Utilise ce skill sur tout chantier de développement.
---

# Fiche 9 — Les méthodes de code utilisées partout

**But :** la façon de coder qui a marché sur tous les projets (Ollobu, CRM, Pilotage SEO), à réutiliser telle quelle.

1. **Auditer avant de toucher** : lecture seule d'abord, état réel écrit (fichiers, commits, ce qui tourne en production) — le code et la production font foi, pas les vieux documents.
2. **Travailler en isolation quand c'est risqué** : copie ou branche séparée, sans données privées, sans clés, sans serveur de production ; scripts d'installation lus avant exécution.
3. **Avancer par vagues thématiques** : une vague = un sujet, une branche, un dépôt à la fois — jamais deux chantiers en parallèle sur le même code.
4. **Recette complète avant toute fusion** : tests, typecheck, lint, build réel (y compris l'assemblage des services, pas seulement l'application), migrations rejouées depuis zéro, tests navigateur quand il y a une interface. Fusion seulement si tout est vert ; un vert partiel = pas de fusion.
5. **Corriger à la racine** : un échec « capricieux » est un symptôme — chercher la vraie cause (ex. les 3 hachages synchrones derrière l'échec de timing) plutôt que relancer jusqu'à ce que ça passe.
6. **Prouver sur doubles avant le réel** : connecteurs et fournisseurs testés sur des doubles qui imitent leurs réponses (URL, en-têtes, erreurs), jamais d'appel réel ni de dépense sans l'accord et les clés de Bernard.
7. **Additif plutôt que destructif** : migrations qui ajoutent sans casser, branches conservées même quand on ferme leurs PR, sauvegardes vérifiées avant chaque étape irréversible, retour arrière toujours prêt.
8. **Secrets hors code et hors chat** : clés et jetons posés par Bernard dans Coolify ou le coffre ; le code ne contient que des noms de variables.
9. **Inventaire honnête à chaque livraison** : fait et prouvé / codé-testé / reste à faire, avec un pourcentage qui dit « côté code », jamais confondu avec la production.

**Pièges :** fusionner « parce que ça a l'air bon » ; présenter un test sur double comme un appel réel ; empiler des PR qui se marchent dessus ; laisser un garde-fou (CI incomplète) être contourné parce qu'on est pressé.

**Vérification :** chiffres exacts de la recette cités dans le rapport, empreintes des fichiers clés relues sur `main` après fusion, état GitHub revérifié (PR fusionnées/fermées, compte des ouvertes).
