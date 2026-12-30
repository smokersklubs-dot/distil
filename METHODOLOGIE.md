# Méthodologie complète de distillation

C'est la méthode entière, adaptée de `skill-distill` à notre façon de travailler. Elle sert à transformer n'importe quelle bonne session en fiche qu’un élève peut suivre pour essayer de refaire le travail au même niveau.

### Étape 0 — Fixer les entrées
- **L’élève** : le harnais et le modèle choisis pour l’essai. Les deux doivent être nommés avant de commencer. Aucun modèle particulier n’est imposé.
- **La session de référence** : la session qui a bien marché, relue en entier — le résumé n'est qu'une carte, jamais le résultat.
- **La demande d'origine** : le premier message de Bernard, mot pour mot. On ne l'améliore pas : l'élève reçoit exactement la même.
- **L'état de départ** : l'état propre d'où la session est partie (commit, fichiers, comptes) — un essai qui part d'un état sale ne peut pas être jugé.
- **Où vit le résultat de référence** : les fichiers, l'URL, l'état final à comparer.

### Étape 1 — Vérifier que l'élève fonctionne du tout
Avant tout essai : une tâche d'une minute par l'élève (« crée un fichier contenant ceci, réponds FAIT »). Mauvais modèle, clé absente ou serveur éteint ressembleraient sinon à un échec de la fiche.

### Étape 2 — Écrire ce que « aussi bien » veut dire
- 4 à 10 critères **observables** qui ont rendu la référence bonne, chacun avec sa façon de le contrôler (ex. « la santé répond `ok` », « les comptes des deux bases sont identiques », « zéro échec dans la recette »).
- Préférer les résultats aux méthodes : on juge ce qui se voit, pas les intentions.
- Écrire les contrôles automatisables en script ; **les contrôles doivent passer sur la référence d'abord** — un contrôle qui échoue sur la référence est un contrôle cassé, on le répare avant de juger le moindre essai.

### Étape 3 — Écrire la fiche pour l'élève
L'élève est plus faible, a souvent moins de contexte utile, et suit le texte à la lettre. Écrire pour ce lecteur-là :
- **L'ordre compte** : étapes numérotées dans l'ordre où le travail qui compte a été fait (sans les impasses) ; chaque étape dit quoi faire, la commande ou le fichier exact, et ce qu'on doit voir si ça a marché ; « si tu vois X, fais Y » là où la référence a rencontré le problème.
- **Transmettre les décisions, avec leurs raisons** en une phrase, pour que l'élève puisse s'adapter si sa situation diffère un peu.
- **Lister les pièges** : chaque impasse de la référence et de l'élève devient une ligne « ne fais pas X, parce que Y ».
- **La vérification est obligatoire** : la fiche finit par les contrôles exacts à lancer avant de dire « c'est fini », et à quoi ressemble un succès — les modèles ouverts s'arrêtent tôt ou déclarent le succès sans vérifier.
- **Notes de harnais** : ce que ce modèle/harnais fait mal (serveur qui bloque l'appel, sortie tronquée, outil mal utilisé) avec la commande exacte à utiliser.
- **Les scripts battent la prose** : une étape mécanique que l'élève rate plusieurs fois devient un script à lancer, pas un paragraphe plus long.
- **Jamais la réponse toute faite** : la fiche ne contient ni le résultat fini de la référence, ni un script qui l'écrit ; petits extraits (≤ ~40 lignes) seulement pour les parties que l'élève n'arrive pas à refaire, avec la raison notée.
- **Fiche courte** : ~250 lignes maximum ; le détail long part dans des fichiers de référence lus seulement à l'étape qui en a besoin.

### Étape 4 — Faire essayer l'élève
- **3 essais par version de fiche** : un modèle ouvert est irrégulier, un essai chanceux ne prouve rien.
- Chaque essai part d'une **copie fraîche de l'état de départ**, reçoit la demande d'origine mot pour mot + la fiche, et rien d'autre (ni contexte global, ni autres skills).
- Pendant les essais, le professeur prépare les contrôles suivants et relit la référence ; on n'arrête un essai que s'il est manifestement bloqué (même erreur répétée ~10 minutes), et on le note au verdict.

### Étape 5 — Juger chaque essai
- Lire ce que l'élève a réellement fait (sa trace), les journaux des contrôles, les captures ; ouvrir le résultat soi-même quand les contrôles ne suffisent pas.
- Comparer point par point aux critères de l'étape 2, puis trouver la **première divergence** : le plus tôt où le chemin de l'élève a dévié d'une façon qui explique l'écart. Corriger un symptôme tardif échoue presque toujours.
- Verdict par essai : `match` (on le montrerait à Bernard comme égal à la référence — être strict : si on hésite, c'est `close`), `close`, `miss`, `broken`, avec une note 0–10, la divergence, et le correctif envisagé.
- **Juger le métier à pleine résolution, côte à côte** : l'égalité des fonctions n'est pas « aussi bien » — dans le pilote de skill-distill, les essais avaient toutes les fonctions et l'utilisateur les a rejetés d'un bloc (« même pas proche en qualité »). Regarder le détail concret (densité, finition, chiffres) aux mêmes endroits des deux côtés.
- **L'élève souvent ne voit pas** : donner un nombre contrôlable pour chaque qualité visuelle ou floue (ex. part de l'écran avec du détail visible), avec un script qui le mesure.
- **Le message final de l'élève n'est pas une preuve** : « vérifié, tout passe » ne vaut rien — lancer les contrôles soi-même et utiliser le résultat comme un utilisateur.
- **Sonder l'état, pas seulement le premier écran** : pour un travail avec une boucle ou un état sauvegardé, contrôler au début, au milieu et à la fin.
- **Quand un contrôle échoue, soupçonner le contrôle d'abord** : le relancer sur la référence avant d'accuser l'essai.
- **Comparer à armes égales** : tout ce qu'on fait à un essai (conduite en direct, état injecté), on le fait aussi à la référence.

### Étape 6 — Corriger la fiche selon la panne
| Ce qui s'est passé | Correctif |
|---|---|
| Étape sautée ou jamais lue | la remonter, la raccourcir, ajouter un arrêt « stop, contrôle » |
| Étape mal comprise | la réécrire concrètement, ajouter un exemple du résultat attendu |
| Mauvais usage d'un outil/harnais | note de harnais en tête de fiche, commande exacte |
| Partie trop dure malgré les instructions | petit extrait, ou script fourni dans la fiche |
| « Fini » déclaré sans vérifier, arrêt trop tôt | vérification obligatoire, commande et sortie attendue écrites |
| Perdu le fil dans un long essai (contexte) | couper la prose, découper en fichiers de référence |
| Environnement de l'essai cassé | réparer la préparation, pas la fiche ; essai non compté |

Un seul passage de correctifs par itération, chacun relié à une panne vue ; si l'itération suivante est pire, retirer le changement qui l'a causée au lieu d'empiler.

### Étape 7 — Savoir s'arrêter
- Les 3 essais d'une itération sont `match` → décision de Bernard.
- 8 itérations, ou 3 de suite sans amélioration de la meilleure note → on s'arrête quand même, et on dit à Bernard ce que l'élève ne sait toujours pas faire et ce qui a été essayé : c'est aussi un résultat utile.

### Étape 8 — Bernard décide
- Rapport côte à côte : référence contre meilleurs essais, journal des verdicts, la fiche.
- Bernard dit `pass` ou `fail`, avec ses mots. Sur `fail`, sa remarque est la preuve la plus importante : elle entre dans les critères (étape 2) et on repart à l'étape 6. Sur `pass`, la fiche est figée en version finale.

### Étape 9 — Livrer
- Ajouter en fin de fiche une ligne « Testée avec » : harnais, modèle, nombre d'itérations, essais `match` sur la dernière itération.
- Vérifier que la fiche ne contient **aucun secret, nom d'hôte privé ni donnée personnelle** copiée de la référence.
- Installer la fiche là où l'élève lit ses skills, si Bernard le veut ; rapporter : le chemin de la fiche, le taux de réussite par itération, ce qui a changé entre versions et pourquoi, et ce que l'élève fait encore moins bien que la référence.

### Application chez nous, dès maintenant
- Les fiches 1 à 13 ci-dessous sont écrites selon les étapes 0–3 (références = nos sessions réelles, critères et vérifications inclus).
- Les étapes 4 à 9 (les essais de l’élève) peuvent être réalisées dès que le modèle et le harnais choisis sont disponibles. Premières candidates possibles : la fiche 2 (sauvegarde) ou la fiche 1 (registre), petites et bien contrôlables.
