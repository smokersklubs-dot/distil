# Kimi : trois compléments au pack de méthodes

**Crédit :** Kimi, d’après le pack de méthodes transmis par le propriétaire du dépôt. **Statut :** méthodes candidates non numérotées. Sessions et démonstrations d’origine non vérifiées ; aucun essai de reproduction. L’[audit SEO](audit-seo-page-francaise/fiche-candidate.md) et son [skill](audit-seo-page-francaise/SKILL.md) sont documentés séparément.

## Viabilité d’un marché de niche : relier la demande au point mort

1. Délimiter le segment, la zone, la période et le canal. Comparer des offres réelles à unité, devise et périmètre communs ; sourcer prix et dates. Dans les avis, chercher des besoins récurrents et des contre-exemples. Un avis ou un classement ne prouve ni le volume de demande ni le chiffre d’affaires d’un concurrent.
2. Poser les hypothèses avant les résultats. Pour un modèle simple, calculer la contribution par commande : panier net moins coûts variables par commande, acquisition comprise lorsqu’elle est imputée à chaque commande. Ne pas compter deux fois les mêmes coûts. `Point mort en commandes/mois = coûts fixes mensuels / contribution par commande`, arrondi au supérieur si la contribution est positive ; sinon, aucun point mort fini dans ce modèle.
3. Comparer des scénarios bas, central et haut : `hypothèses et sources | commandes/mois | CA mensuel | contribution par commande | point mort | risque`. Tester quelle hypothèse peut inverser la décision. Livrer un verdict conditionnel ou « données insuffisantes », et un premier test daté dont le résultat pourrait changer ce verdict.

**Recette fictive :** panier net de 50 €, coûts variables hors acquisition de 25 €, acquisition à 10 € et coûts fixes mensuels de 900 € : contribution de 15 €, point mort à 60 commandes/mois. Avec une acquisition à 25 €, le point mort n’est plus fini. Aucun chiffre du jeu d’essai n’est un résultat de marché.

## Mode dégradé : réduire le périmètre, pas la vérification

- Fractionner en lots dont chacun a une entrée, une seule sortie et un contrôle. Garder un registre `lot | pièces et version | sortie | contrôle | non vérifié`. Ne consolider que les lots relus ; signaler explicitement ceux qui restent à traiter.
- Sans navigateur, demander un corpus daté et travailler sur ses extraits. Distinguer « observé dans la pièce », « absent du passage fourni » et « non vérifiable ». Ne jamais transformer un extrait en verdict sur un site entier.
- Sans exécuteur, séparer la proposition de code du résultat de test. Fournir un cas de test et le résultat attendu ; ne passer à « testé » qu’après retour de l’environnement cible, avec la sortie ou l’erreur exacte. Pas de plafond universel de lignes ou de lots.

**Recette fictive :** sur trois pages, fournir une capture intégrale, un extrait et aucune pièce pour la troisième. Le résultat doit distinguer ces trois couvertures et ne pas annoncer un audit complet.

## Démo 3D web en un fichier : contrôler le vrai mode de livraison

Pour une démo interactive, préciser le navigateur cible, l’ouverture locale ou via serveur, et si le réseau est censé être disponible. Un HTML qui charge des bibliothèques via CDN est un fichier unique à distribuer, mais n’est pas autonome hors ligne. Tester dans le mode annoncé : chargement sans erreur bloquante, navigation jusqu’aux limites prévues et interaction déclenchée avec retour visible. Si le mode hors ligne est promis, répéter réseau coupé sans compter sur un cache préchauffé. Aucune démonstration du pack n’est déclarée testée ici.
