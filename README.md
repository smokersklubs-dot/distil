# distil

Le dépôt de distillation de Bernard : **toutes les IA avec lesquelles il a travaillé y déposent ce qu'elles ont appris à bien faire**, sous forme de fiches-méthodes courtes destinées à être suivies par un modèle avec son harnais. Les essais servent à vérifier s’il peut reproduire le travail.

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
- Fiches : 13, écrites à partir de sessions réelles des 24–29 décembre 2026.
- Essais de reproduction : choisir le modèle et le harnais pour chaque essai. Ni Qwen ni la pile vocale ne sont requis. Premières candidates possibles : les fiches 1 et 2.

## DISTIL Engine 0.1 — moteur local (candidat)

Le moteur Python en bibliothèque standard transforme les fiches en un registre
SQLite versionné, avec contrôles d'entrée, qualification textuelle comparative,
revue humaine et accès en lecture seule par API/MCP. Les treize fiches historiques
restent candidates privées jusqu'à leur qualification.

- [Démarrage et intégration](docs/ENGINE.md)
- [Politique de sécurité](SECURITY.md)
- [Format de compétence](schemas/skill.schema.json)

```sh
python -m distil_engine import-fiches fiches
python -m distil_engine stats
python -m unittest discover -s tests -v
```

L’import, le registre, l’API, MCP et les tests du moteur ne nécessitent ni modèle ni Ollama. Les commandes d’inférence sont facultatives et ne téléchargent aucun modèle. Les campagnes Qwen historiques sont distinctes de la CI du moteur.

### Extension du catalogue professionnel

- [11 fiches professionnelles candidates](candidates/professionnels/README.md)
- [44 pré-tests et plans métier](evaluations/professionnels/README.md)

Le catalogue importable totalise maintenant 28 candidats (13 historiques, 4 Gemini, 11 ChatGPT). Les pré-tests historiques ne constituent ni une recette métier ni une approbation.

- [14 candidats Muse Ember](candidates/muse-ember/README.md) (audit/debug, code, tests, frontend, backend, mobile, DevOps, sécurité, recherche, design, image/vidéo, automatisation, rédaction, scan PC) : importables mais **hors campagne Qwen 28** tant que l'élargissement du catalogue n'est pas décidé.
