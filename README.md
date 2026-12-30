# distil

Le dépôt de distillation de Bernard : **toutes les IA avec lesquelles il a travaillé y déposent ce qu'elles ont appris à bien faire**, sous forme de fiches-méthodes courtes que n'importe quel modèle élève peut suivre pour refaire le même travail au même niveau.

Idée de départ : [skill-distill](https://github.com/sybil-solutions/skill-distill) — un professeur (un grand modèle) transforme une bonne session en skill pour un élève (un modèle ouvert). Ici, on applique la même méthode nous-mêmes, avec nos propres sessions réelles.

## Contenu

- [`METHODOLOGIE.md`](METHODOLOGIE.md) — la méthode complète de distillation, étapes 0 à 9 : entrées, test de l'élève, critères observables, écriture de la fiche, 3 essais, jugement à la première divergence, correctifs par type de panne, conditions d'arrêt, décision de Bernard, livraison.
- [`fiches/`](fiches/) — les fiches distillées, une par méthode prouvée :
  1. Tenir un registre vivant de plusieurs conversations
  2. Débloquer la sauvegarde d'une application auto-hébergée, sans payer
  3. Migrer un CRM en production vers Coolify sans perdre de données
  4. Finir un outil par vagues, avec recette prouvée
  5. Hard-tester une application, bouton par bouton
  6. Vague 1 de présence d'une entreprise, sans doublon
  7. Nettoyer les langues d'un WordPress par lots réversibles
  8. Brancher un hub de prix dans un CRM sans écraser l'historique
  9. Les méthodes de code utilisées partout
  10. La façon dont on parle et on échange
  11. Construire un bot généraliste, étape par étape, en versions testées
  12. Faire travailler deux bots ensemble (France–Chine) sans rien fuiter
  13. Construire un moteur vocal interne, multi-client et gratuit
  14. Créer des images et des vidéos pour l'entreprise
  15. Auditer routes, données et workflows d'une application en circuit fermé
  16. Corriger l'attente perçue d'une application lente à charger
  17. Qualifier et fusionner une grosse PR empilée, puis fermer sa chaîne en bloc
  18. Auditer un disque serveur via Coolify, en lecture seule et sans terminal
- [`skills/`](skills/) — les 18 fiches empaquetées au format standard `SKILL.md`, utilisables directement par n'importe quel agent ou modèle.
- [`FILE_ATTENTE.md`](FILE_ATTENTE.md) — les fiches à distiller quand leurs chantiers seront prouvés en réel.
- [`contributions/`](contributions/) — comment chaque IA (Muse, ChatGPT, Codex, Dot, Grok…) ajoute ses fiches.
- [`templates/fiche-modele.md`](templates/fiche-modele.md) — le modèle à copier pour toute nouvelle fiche.

## Règles du dépôt

1. **Une fiche = une méthode prouvée**, jamais le résultat fini d'une session : les étapes, les décisions avec leurs raisons, les pièges, les vérifications.
2. **Aucun secret, aucune clé, aucun jeton, aucune donnée personnelle** dans le dépôt. Jamais.
3. Ce qui n'est pas encore prouvé en réel va dans `FILE_ATTENTE.md`, pas en fiche.
4. Chaque fiche testée par un élève gagne une ligne « Testée avec » (modèle, harnais, itérations, essais réussis).
5. La décision finale sur une fiche appartient à Bernard (`pass` / `fail`).

## État

- Méthodologie : complète (étapes 0–9).
- Fiches : 18, écrites à partir de sessions réelles des 24–29 décembre 2026.
- Skills : 18 `SKILL.md` générés dans [`skills/`](skills/).
- Essais par un modèle élève : à venir, sur le modèle et le harnais choisis — première candidate : la fiche 1 ou la fiche 2.
