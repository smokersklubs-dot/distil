# Pré-tests et plans de qualification des onze domaines professionnels

4 cas synthétiques par fiche, 44 au total. Ils vérifient des décisions de
méthode et conditions d'arrêt. Le moteur compare 3 essais avec et sans fiche,
soit 264 réponses de modèle prévues, **pas encore exécutées**.

Exemple (Ollama local, modèle déjà installé) :

    python -m distil_engine import-candidates candidates/professionnels
    python -m distil_engine benchmark automatisations-api evaluations/professionnels/automatisations-api.json --model qwen3:8b

Le [plan de qualification métier](qualification-plan.json) décrit 11 missions
fictives, 33 variantes, les livrables attendus et les critères de passage.
Ce n'est pas un ensemble de références prouvées ni un runner d'artefacts.
Avant les essais, préparer une référence indépendante, vérifier qu'elle
passe ses propres critères et conserver état et résultats. Exécuter trois
essais dans des copies fraîches, examiner les artefacts et traces en
comparaison avec la référence. Les tests de compréhension ne peuvent pas
autoriser la publication de la compétence. Les actions réelles doivent être
isolées, sans secrets ni dépenses et avec accord explicite si nécessaire.

Tous les états des plans sont actuellement planned-not-run.
