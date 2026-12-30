---
name: moteur-vocal-multi-client
description: Concevoir un moteur vocal interne, multi-client, isolé et sans frais par usage (dictée + appel interruptible, langues par registre). Utilise ce skill pour architecturer une brique vocale auto-hébergée.
---

# Fiche 13 — Construire un moteur vocal interne, multi-client et gratuit

**But :** la voix d'Ollobu — dictée + appel avec le compagnon — pour tous les clients, chacun isolé, sans frais par usage. (Sessions de référence : voix Ollobu, 27–28/12.)

1. **Choisir par comparaison franche** : présenter les options (Voicebox contre VoiceStudio), recommander, laisser Bernard décider ; moteur retenu : Voicebox.
2. **Architecture produit, pas ordinateur personnel** : tout tourne sur le serveur hébergé ; chaque client a son espace et son jeton révocable ; isolation totale entre clients.
3. **Cerveau confidentiel et local** : modèle local quantifié sur CPU (ex. 8B avec repli 4B si la latence d'appel est trop haute ; dans la session de référence : Qwen3 8B), pas de GPU hébergé ; pile CPU complète (modèle + petit Whisper + voix française) dimensionnée avant installation (~16 Go, serveur vérifié à ~32 Go libres).
4. **Deux usages dès le départ** : dictée voix→texte avec affichage en direct, et appel interruptible avec le compagnon ; transcription affichée pendant qu'on parle.
5. **Langues par registre** : langues suivies et langues prêtes séparées (français et chinois d'abord), phrases de test réelles exigées par langue annoncée.
6. **Auto-amélioration par niveaux, validation de Bernard pour le sensible** : niveaux 1–2 actifs (vocabulaire métier FR/CN appris), 3–4 préparés (affinage par langue, voix de client consentie).
7. **La voix du produit** : enregistrements propres, un fichier par texte lu (25 textes), possibilité d'une voix légèrement modifiée plutôt que la voix exacte.

**Pièges :** présenter des prix par usage pour une voix codée maison (Bernard l'a refusé : natif et gratuit) ; installer le moteur sur son PC « pour tester vite » ; annoncer une langue sans phrase de test réelle.

**Vérification :** tests du moteur verts en simulation ; latence réelle mesurée sur le serveur avant tout client ; enregistrements complets et consentements en règle. *(Installation réelle sur le serveur : à prouver — voir la file d'attente.)*
