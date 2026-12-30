---
name: construire-un-bot-en-versions
description: Construire un bot généraliste complet étape par étape, en versions numérotées et testées, sans jamais livrer une miniature. Utilise ce skill pour concevoir et livrer un agent IA de bout en bout.
---

# Fiche 11 — Construire un bot généraliste, étape par étape, en versions testées

**But :** passer de « comprendre comment marche un assistant » à un bot complet et généraliste, sans jamais livrer une miniature. (Sessions de référence : apprentissage et agent complet v1 → v13, décembre.)

1. **Apprendre d'abord, avec des schémas** : expliquer le fonctionnement en 7 étapes (une à la fois, attendre le « j'ai compris »), récapitulatif visuel/PDF à la fin de chaque bloc.
2. **Construire en versions numérotées** : chaque version ajoute une capacité réelle (orchestrateur + équipe de spécialistes, boucle d'outils multi-étapes, recherche web et lecture de pages, navigateur, génération de documents), testée avant livraison, livrable tangible à chaque fois (zip propre).
3. **Brancher le métier tôt** : un spécialiste du domaine de Bernard (packaging France–Chine) dès que le socle tient, avec ses livrables réels (devis PDF, maquettes simples — aperçu, jamais vendu comme fichier d'impression).
4. **Brancher le cerveau choisi par Bernard** : local d'abord (ex. Qwen via Ollama, ou tout autre modèle choisi), mode automatique (API si clé, sinon local, sinon démo), comptage appels/tokens/coût visible.
5. À chaque version : inventaire honnête de ce qui manque, dit avant qu'on le demande.

**Pièges :** livrer un jouet quand le complet est demandé ; promettre la perfection au lieu de la méthode (tests, mesures) ; installer sur l'ordinateur personnel ce qui doit vivre dans le produit hébergé.

**Vérification :** tests de la version verts depuis une extraction propre ; liste des capacités ajoutées et de celles qui manquent, relue par Bernard.
