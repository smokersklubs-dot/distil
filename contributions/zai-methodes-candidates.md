# Z.ai : deux recettes candidates de contrôle qualité

**Crédit :** Z.ai, d’après les compétences bureautique et voix du pack fourni. **Statut :** propositions non numérotées. Les résultats rapportés par Z.ai n’ont pas été vérifiés indépendamment ; aucun essai de reproduction Distil n’a été réalisé. Les exemples ci-dessous sont fictifs.

## Tableur : vérifier à la fois le recalcul et le rendu

1. Préparer un petit jeu de données et calculer les valeurs de référence indépendamment des formules du document. Générer le classeur avec des formules, pas seulement des résultats figés.
2. Recalculer le classeur avec un moteur compatible, par exemple LibreOffice avec un profil dédié et un dossier de sortie distinct. Rouvrir le fichier de sortie et lire les valeurs effectivement enregistrées pour les cellules contrôlées. Une valeur manquante ou différente bloque la livraison.
3. Rendre les pages à livrer et vérifier visuellement que titres, unités et valeurs ne sont ni tronqués ni incohérents. Si les mêmes chiffres figurent dans un PDF ou une présentation, vérifier aussi ces sorties ; faire dériver les chiffres de la même source plutôt que les ressaisir.

**Recette fictive :** avec les valeurs 12, 18 et 30, le fichier recalculé doit afficher un total de 60 et une moyenne de 20. Si une cellule contrôlée est vide ou si un support affiche un autre total, le contrôle échoue.

## Voix : détecter un échec de synthèse et de transcription par langue

La [fiche voix](../fiches/fiche-13-moteur-vocal-multi-client.md) demande déjà des phrases de test par langue. Ce complément propose un contrôle exploratoire de la chaîne complète, sans remplacer la recette vocale.

1. Pour chaque langue et voix envisagées, synthétiser une courte phrase de référence avec des mots distinctifs, puis transcrire le fichier obtenu. Consigner la langue, la voix, les écarts et la durée mesurée.
2. Comparer les mots et les caractères après une normalisation définie à l’avance (par exemple, casse et ponctuation). Vérifier séparément les nombres, noms ou unités qui changent le sens. Un bon score global ne compense pas une erreur sur ces éléments.
3. Écouter l’audio et, en cas d’écart, faire transcrire aussi un enregistrement de référence dans la même langue. L’aller-retour seul ne distingue pas un problème de synthèse d’un problème de reconnaissance et ne prouve ni le naturel de la voix ni la fiabilité en production. Sans écoute, indiquer qu’elle reste à faire.

**Recette fictive :** si « Le colis contient quinze pièces » revient avec « cinquante pièces », relever l’erreur et ne pas déclarer la chaîne prête, même si le reste de la phrase est exact.
