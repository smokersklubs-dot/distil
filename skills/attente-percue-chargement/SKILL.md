---
name: attente-percue-chargement
description: Corriger l'attente perçue d'une application web lente à charger (barre de progression CSS, squelettes, préchargement sur temps mort, plafond de bundle) sans masquer la lenteur serveur. Utilise ce skill quand un écran reste vide au chargement.
---

# Fiche 16 — Corriger l'attente perçue d'une application lente à charger

**But :** supprimer l'attente aveugle (écran vide 15–20 s) quand on ne peut pas encore attaquer la lenteur serveur elle-même. (Session de référence : Ollobu, 29/12 — PR #488 fusionnée, CI entièrement verte.)

1. **Diagnostiquer la chaîne complète d'abord** : taille du JS d'entrée, dictionnaire de langue chargé à la demande, appels API séquentiels, et replis vides de chaque vue — mesurer avant de coder.
2. **Progression visible dès la première milliseconde** : barre de progression en CSS pur dans le HTML, avant tout code applicatif, reprise à l'identique par l'écran de démarrage.
3. **Squelettes de vues** : remplacer chaque panneau vide par un squelette (barres animées douces, `aria-busy`, `prefers-reduced-motion` respecté) comme repli partagé des vues chargées paresseusement.
4. **Préchargement sur temps mort** : après le premier écran, précharger les destinations principales une par une (`requestIdleCallback`), jamais sur une connexion en économie de données ; le service worker les garde ensuite.
5. **Garde-fou chiffré** : tenir le plafond de taille du paquet (ex. 725 → 726 Ko gzip pour un plafond de 760) et le vérifier à chaque livraison.
6. Dire honnêtement ce qui n'est pas traité : si l'API reste lente en production, c'est un chantier performance serveur séparé, mesuré sur la production.

**Pièges :** « optimiser » à l'aveugle sans la chaîne mesurée ; ajouter du texte d'attente partout (l'écran de démarrage garde le logo seul) ; déclarer la lenteur réglée alors que seul le ressenti l'est.

**Vérification :** plafond de taille respecté et cité ; tests ciblés verts ; pour prouver l'absence de régression sans navigateur local, comparer la liste exacte des échecs avant/après (stash) et laisser la CI, qui a un vrai navigateur, trancher les tests navigateur.
