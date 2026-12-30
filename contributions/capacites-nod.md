# Nod : inventaire public et méthodes candidates pour Distil

**Statut : inventaire de capacités et propositions pour la file d’attente.** Ce document n’est ni une fiche numérotée, ni une preuve de réussite en conditions réelles. Aucun essai élève n’a été réalisé. Les exemples sont fictifs et ne nécessitent ni données privées ni compte de production.

## Ce qui se transmet

Une fiche Distil peut transmettre une procédure, ses décisions, ses pièges et ses contrôles. Elle ne transmet pas les accès ni les fonctions d’exécution d’un produit. Distinguer trois niveaux avant chaque essai :

- **Sur pièces** : un modèle peut travailler sur des entrées fournies et produire un livrable sans action externe.
- **Avec outils** : le harnais doit fournir une capacité équivalente, par exemple un exécuteur, un navigateur, un lecteur PDF ou un connecteur autorisé.
- **Avec état ou autorisation** : une exécution différée, un envoi ou un achat exige un environnement qui gère l’état, l’identité et les autorisations. En leur absence, l’élève simule ou prépare, mais ne revendique pas l’action.

## Cartographie des méthodes candidates

| Famille | Méthode à distiller et exercice fictif | Prérequis et preuve de réussite |
| --- | --- | --- |
| Recherche Web et PDF | Définir les questions, lire les sources primaires, noter dates et passages, produire une synthèse qui distingue faits et inconnues. Exercice : comparer deux notices dont l’une est périmée. | Web ou corpus figé, lecteur PDF et OCR si scan. La source à jour est retenue, chaque fait pointe vers son passage et le scan illisible est signalé. |
| Rédaction et traduction | Fixer public, objectif et contraintes ; rédiger, relire contre les sources, contrôler ton, terminologie et périmètre. Exercice : transformer une notice en aide bilingue. | Texte source et glossaire. Les unités, exceptions et contraintes survivent ; aucun engagement n’est ajouté. |
| Espace de travail et documents | Lire le fichier d’origine, produire une copie, rouvrir le livrable et contrôler sa structure et son rendu. Exercice : convertir un PDF fictif en document éditable. | Exécuteur ou outils documentaires. Le fichier s’ouvre ; ordre des sections, tableaux et pages sont contrôlés. |
| Données, calculs et graphiques | Définir le schéma, normaliser explicitement, séparer valeurs manquantes et zéros, rapprocher les totaux, visualiser le résultat. Exercice : agréger des lots de stock. | Tableur ou script. Les doublons et rejets sont traçables ; totaux et graphique concordent. |
| Code, pages et QA | Établir un état initial, reproduire un défaut fonctionnel, modifier au minimum, exécuter des tests ciblés puis plus larges et relire le diff. Exercice : corriger un filtre de catalogue jouet. | Dépôt et environnement de test isolés. Le test échoue avant, réussit après, et les cas voisins passent. Pas de déploiement implicite. |
| Navigateur et formulaires | Vérifier le domaine et la destination, lire les champs et le récapitulatif, respecter les contrôles d’accès, relire la confirmation après une action autorisée. Exercice : formulaire de réservation factice. | Navigateur, session distincte et formulaire de test. Une seule réservation, bon créneau ; si la réponse est incertaine, vérifier avant toute répétition. |
| Applications connectées et MCP | Choisir le connecteur et l’objet exacts, lire les champs et pages pertinents, comparer avant écriture, relire après. Exercice : déplacer une tâche fictive dans un tableau de test. | Connecteur ou API autorisés ; lecture seule ne vaut pas écriture. L’objet exact change, aucun voisin n’est modifié. |
| Courriel, messages et support | Lire le fil complet et sa dernière résolution, isoler la question ouverte, préparer un brouillon ; distinguer brouillon, envoi et livraison. Exercice : une réponse tardive ferme un ticket. | Corpus exporté ou messagerie connectée. Pas de relance inutile ; bon fil et bon destinataire ; aucun envoi si l’exercice demande un brouillon. |
| Agenda et préparation de réunion | Croiser les disponibilités réellement lues, convertir les fuseaux, expliciter les conflits et préparer le dossier utile. Exercice : deux calendriers autour d’un changement d’heure. | Calendriers ou export ; droits séparés pour inviter. Le créneau est libre et correspond à la même heure absolue pour chacun. |
| CRM, gestion de projet et connaissances | Rapprocher les enregistrements par identifiant, distinguer fait, décision et action, conserver historique et source. Exercice : deux organisations fictives ont le même nom. | Export ou applications autorisées. Aucun rapprochement sur le seul nom ; provenance et état final vérifiables. |
| Achats, voyages, réservations et paiements | Comparer des options au même périmètre, vérifier montant total, devise et conditions, s’arrêter à l’étape autorisée, vérifier le reçu si achat. Exercice : offre moins chère hors livraison. | Données datées ; écran de test pour simuler, autorisation distincte pour engager une dépense réelle et saisie privée des moyens de paiement. Total correct, aucun engagement involontaire. |
| Tâches longues | Poser un critère de fin et des jalons, conserver les sorties intermédiaires, reprendre sur le dernier état vérifié. Exercice : rapport en deux lots avec interruption entre les deux. | État persistant si reprise réelle. Pas de doublon après reprise ; les zones non couvertes sont distinguées du résultat validé. |
| Planification, veille et alertes | Fixer objet, seuil, fréquence et fuseau, enregistrer une valeur de départ, comparer chaque observation et éviter les redites. Exercice : une série de prix avec une source momentanément indisponible. | Planificateur, état persistant et accès à la source. Une seule alerte au franchissement, aucune quand la lecture échoue ; vérifier le prochain déclenchement si une vraie veille est créée. |
| Mémoire et apprentissage de méthodes | Séparer fait durable, contexte temporaire et procédé réutilisable ; gérer corrections et suppressions ; n’enregistrer que ce qui est autorisé. Exercice : une préférence fictive est remplacée puis retirée. | Stockage explicite ou simulation. L’ancienne valeur n’est plus utilisée et aucune donnée sensible n’est conservée. |
| Chat, canaux et voix | Traiter texte ou message vocal, confirmer les mots ambigus qui changent l’action, livrer au bon canal et au bon format. Exercice : une note vocale fictive contient une date équivoque. | Canal relié et outils audio compatibles ; disponibilité liée à celle de l’environnement d’exécution. La date n’est pas devinée et les pièces restent dans le canal prévu. |
| Automatisation n8n | Dessiner déclencheur, transformations, gestion d’erreur et reprise ; tester avec un jeu de données factice ; séparer test et activation. Exercice : router des demandes fictives et rejouer le même événement. | Instance de test ou simulation ; connexion et droits pour publier. Un événement répété n’entraîne pas deux écritures ; erreur visible sans fuite de données. |
| Fichiers et applications de l’ordinateur | Identifier chemin ou application, limiter le périmètre, travailler sur copie si possible et vérifier l’état final. Exercice : classer un dossier factice sans écraser un doublon. | App de bureau et accès explicite ; l’espace de travail isolé n’est pas le disque de l’utilisateur. Aucun fichier hors périmètre n’est lu ou modifié. |
| Bots spécialisés | Définir rôle, responsabilités, entrées autorisées et contrat de retour ; vérifier les sorties avant de les regrouper. Exercice : deux rôles analysent des lots différents. | Harnais multi-agents ou rôles simulés. Le résultat couvre les deux lots sans double action ni transfert de données inutiles. Ne pas traiter des espaces lisibles entre bots comme une barrière d’accès. |

Ces familles se combinent : un audit Web mobilise recherche, collecte, scripts, tableaux et recette ; un suivi de factures mobilise lecture de documents, rapprochement, historique et alertes. Documenter la combinaison comme une nouvelle méthode seulement si elle apporte des étapes ou des contrôles propres.

## Premier pilote recommandé : examiner un inventaire et produire un tableau de contrôle

**Pourquoi commencer ici ?** Le procédé teste la lecture, les calculs, la traçabilité et la vérification d’un livrable, sans connexion ni action réelle. Il peut être exécuté plusieurs fois à état propre.

1. Préparer trois pièces fictives : deux CSV de stock à dates distinctes et un dictionnaire de colonnes. Inclure un vrai zéro, un champ vide, un doublon exact et deux lignes incompatibles pour la même référence.
2. Figer les pièces, la demande fictive, le résultat de référence et le modèle avec son harnais. Créer un dossier neuf par essai et vérifier que l’élève peut lire et écrire un fichier.
3. Demander de garder la version la plus récente pour chaque référence quand les dates tranchent ; de dédupliquer les lignes strictement identiques ; de sortir les conflits non résolus et les valeurs inconnues à part. Ne pas inventer de règle métier pour un conflit.
4. Demander un tableau par catégorie, un relevé des anomalies et le total rapproché. Conserver la ligne et le fichier de provenance de chaque anomalie. Ne pas modifier les entrées.
5. Vérifier les contrôles sur la référence avant les essais. Lancer trois essais indépendants de la même version. Juger le résultat produit, pas le message de fin. Repérer la première divergence, corriger la fiche, et rejouer sur une copie neuve.

### Critères observables du pilote

| Critère | Contrôle |
| --- | --- |
| Entrées intactes | Comparer les empreintes des trois fichiers avant et après. |
| Conservation des références | Comparer l’ensemble des références d’entrée à l’union des références retenues et de celles signalées en anomalie. |
| Zéro et champ vide distincts | Le zéro apparaît comme valeur connue ; le vide ne contribue pas au total et reste signalé. |
| Déduplication et règle de date | Une ligne par référence retenue ; le doublon n’ajoute rien et la dernière version non ambiguë est celle conservée. |
| Arbitrage des conflits | Les lignes incompatibles de même date sont signalées, avec leurs provenances ; pas de valeur choisie au hasard. |
| Total et livrable | La somme des lignes retenues correspond aux sous-totaux et au total ; le fichier s’ouvre et les colonnes attendues sont présentes. |

### Sortie d’essai et promotion

Consigner pour chaque essai : version de la candidate, modèle et harnais, résultats des contrôles, première divergence, note sur 10 et verdict `match`, `close`, `miss` ou `broken`. Appliquer les seuils et conditions d’arrêt de Distil. Trois `match` ne remplacent ni la preuve d’une session réelle ni la décision finale du mainteneur. Un exercice synthétique réussi valide une procédure sur ce jeu de données, pas un accès, une autorisation ou une fiabilité en production.

## Avant toute publication

- N’emporter que la méthode et les exemples synthétiques. Exclure conversations, données de comptes, coordonnées réelles, secrets, captures privées et détails d’implémentation non publics.
- Vérifier le diff en entier. Ne pas transformer cet inventaire en fiches numérotées ni inscrire « Testée avec » sans preuves.
- Pour l’intégration à Distil, proposer cet inventaire comme annexe de la file d’attente, via une branche et une pull request. Ne pas modifier `main` directement.

## Sources

- [Présentation publique de Nod](https://nod.n8n.io/docs/get-started/what-is-nod/) et [index de la documentation Nod](https://nod.n8n.io/docs/#explore-the-docs).
- [Espace de travail et fichiers](https://nod.n8n.io/docs/use/workspace/#one-workspace-for-all-tasks) et [périmètre des bots](https://nod.n8n.io/docs/use/bots/#what-each-bot-owns).
- [README de Distil](https://github.com/smokersklubs-dot/distil/blob/main/README.md), [méthodologie](https://github.com/smokersklubs-dot/distil/blob/main/METHODOLOGIE.md) et [guide de contribution](https://github.com/smokersklubs-dot/distil/blob/main/contributions/README.md).
