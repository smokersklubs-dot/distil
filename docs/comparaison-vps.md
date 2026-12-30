# Comparer trois modèles en préproduction

Ce lanceur compare 28 compétences dans trois situations chacune, pour Qwen, Agent Venus et Muse Glimmer 1.5. Le plan prévoit 252 essais. Un lancement sur GitHub contrôle les outils et le code du lanceur. Seuls les résultats de la machine d’exécution permettent de comparer ses modèles.

## Préparer le serveur

Utiliser un compte Linux non privilégié et un répertoire de travail privé. Vérifier la révision du dépôt, l’absence de conflit avec les tâches du serveur et les trois modèles voulus. Le lanceur utilise un exécutable local de confiance `llama-server` et les poids GGUF déjà installés. Il ne modifie aucun service existant et ne télécharge aucun modèle. Il n’envoie aucune requête à un fournisseur externe.

Les outils nécessaires sont Python 3.10 ou supérieur, SQLite, Git, Chromium ou Chrome utilisable avec son bac à sable, FFmpeg et ffprobe, ainsi qu’eSpeak ou eSpeak NG avec les voix française et anglaise. Vérifier les outils et le plan depuis la racine du dépôt.

```sh
python3 -m scripts.vps_precheck
python3 -m scripts.vps_campaign plan
```

## Exécuter

Définir localement les chemins des trois poids dans les variables du shell ci-dessous. Sélectionner le premier fragment pour un fichier fractionné. Un même fragment secondaire peut appartenir à deux modèles. Les noms de famille doivent être reconnaissables dans le fichier ou son dossier immédiat. Vérifier les versions sur place avant de les associer aux trois rôles. Le nom de famille et une empreinte calculée sur place ne suffisent pas à authentifier la provenance des poids.

```sh
umask 077
python3 -m scripts.vps_campaign run --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF" --out private/vps-252
```

Le moteur doit être dans le PATH ou fourni avec `--binary`. Chaque modèle utilise son propre serveur temporaire sur la boucle locale, avec une clé éphémère, en mode hors ligne. Le lanceur limite le calcul à quatre fils CPU par moteur, un modèle à la fois, contexte de 4 096 jetons et sortie de 768 jetons au maximum. Il vérifie la mémoire avant le démarrage, avec une marge de 1 280 Mio au-dessus du poids des fichiers. Cette marge ne garantit pas que toute architecture tiendra en mémoire. Un modèle indisponible reste en attente. Un incident de transport interrompt son lot pour éviter d’empiler des requêtes.

## Reprendre et contrôler

En cas d’interruption, relancer la même commande sur les mêmes fichiers et la même révision. Les essais déjà enregistrés sont revérifiés et conservés, y compris les échecs. Un essai interrompu avant enregistrement peut nécessiter un nouvel appel. Après une correction, utiliser un nouveau dossier et comparer les trois modèles sur la même révision. Les tentatives précédentes restent consultables. Un résultat manquant, un échec ou une incohérence interdit le verdict global positif.

```sh
python3 -m scripts.vps_campaign verify --out private/vps-252
```

La commande de vérification ne charge aucun modèle. Elle relit les reçus de génération, les réponses et les fichiers, y compris les brouillons privés, et recalcule les totaux. `comparison.json` contient le dernier bilan écrit après chaque lot. La sortie de `verify` fait foi pendant une interruption. Le code de sortie vaut 0 si tous les contrôles métier automatisés passent, 1 si la comparaison comporte des échecs ou des absences, 2 si une condition technique empêche la vérification.

## Lire les scores

Le catalogue V10, les situations, les contrats et la règle de relecture V5 sont communs aux trois modèles. La relecture peut ajouter un appel. Seule la dernière réponse est évaluée. La durée médiane couvre l’essai et les vérifications de production du livrable, hors chargement du modèle. Consulter séparément les absences, les erreurs, les résultats sur 84 et le nombre de compétences réussies trois fois. Une durée incluant des échecs rapides ne suffit pas pour classer les modèles.

Les 84 situations utilisent des données fictives. Les modèles produisent des instructions structurées et des textes. Les exécutants locaux créent et vérifient les livrables. Ces essais ne mesurent pas la compréhension d’images ou de vidéos par les modèles. Ils ne remplacent ni le protocole de pré-test spécifique au Qwen3 14B historique ni la décision humaine de qualification. Le champ `fully_qualified` reste à zéro.

Garder `private/` hors du dépôt. Les dossiers contiennent les réponses brutes et les fichiers de travail. Ne partager que le résumé après contrôle. Les empreintes détectent les incohérences locales et ne constituent pas une attestation distante de la machine.

## Variante Docker pour les poids privés

Lorsque les poids restent réservés au compte de service, utiliser `python3 -m scripts.vps_isolated --help` sur l’hôte Linux. Cette variante attend le verrou d’inférence existant. Elle monte uniquement les fragments du modèle choisi et le répertoire du moteur en lecture seule. Le conteneur des essais utilise le compte 10001, partage la boucle locale du serveur temporaire et n’a accès ni aux poids ni au socket Docker. Les deux conteneurs utilisent des images déjà présentes, identifiées par leur empreinte, sans publication de port. L’outil de l’hôte doit disposer d’un accès légitime à Docker et aux fichiers.

Préparer un dossier de résultats privé appartenant à l’UID 10001 et une copie de travail en lecture seule du même commit. Le moteur, les outils et le verrou doivent être désignés explicitement. Les options `--qwen`, `--venus` et `--muse` prennent chacune le chemin du fichier GGUF unique ou du premier fragment. Le programme contrôle les outils, vérifie les poids, lance les modèles l’un après l’autre et arrête exclusivement les conteneurs qu’il vient de créer. Aucune mise à jour des autres services.

La clé éphémère reste dans les processus de la campagne. Les réponses et les fichiers produits restent dans le dossier privé. Chaque essai terminé possède son propre reçu. `comparison.json` est recalculé en rouvrant ces preuves à la fin de chaque lot. Relancer la même commande après une interruption revérifie les essais enregistrés et reprend les cas manquants. Un changement de révision, de poids ou d’image impose une nouvelle campagne.

Si seul Chromium est indisponible, la variante Docker laisse les six situations d’interface par modèle à l’état manquant. Les 78 autres essais par modèle restent exécutables. Une défaillance d’un autre prérequis arrête le lancement. Le rapport exige toujours 84 réussites sur 84 pour chacun des trois modèles.

La limite de mémoire Docker tient compte de tous les fragments nécessaires à un modèle, y compris les fragments partagés. Elle vaut au minimum 22 Gio et inclut 3 Gio au-dessus de la taille des poids arrondie au Gio supérieur. Un besoin supérieur à 29 Gio ou moins de 4 Gio disponibles en dehors de cette enveloppe reporte le lot. Cette réserve comprend le conteneur de vérification. La mémoire d’échange reste désactivée pour ces conteneurs. Une réponse de brouillon reçue puis rejetée reste un échec et laisse les autres cas avancer. Un appel interrompu arrête le lot concerné.

## Compléter uniquement les essais Chromium différés

Le complément de `integrations/chrome_vm` s’applique quand la campagne Docker a laissé les six essais navigateur par modèle en attente. Il exécute Chromium avec son bac à sable actif dans un système Debian éphémère. Le système est émulé par QEMU en mode logiciel, sans carte réseau, disque de l’hôte, accès KVM ni port publié. La construction de l’image nécessite les archives officielles Debian. Utiliser un export propre du code, sans fichiers privés. L’image de base locale désignée par `TOOLS` doit fournir Debian bookworm amd64 avec Python 3, Chromium, son bac à sable et des polices. L’image obtenue embarque sa propre copie des scripts. Les deux campagnes doivent avoir exactement le même code de notation, les mêmes cas et les mêmes modèles.

```sh
docker build --build-arg TOOLS="$TOOLS" -f integrations/chrome_vm/Dockerfile -t distil-chrome-vm .
python3 -m integrations.chrome_vm.host --help
```

Utiliser le même moteur, les mêmes trois fichiers de poids et le même verrou que pour la campagne principale. Fournir l’image construite à `--tools`, le dossier de référence à `--primary` et un autre dossier privé appartenant à l’UID 10001 à `--out`. Le précontrôle démarre une machine éphémère, vérifie les interactions et la capture d’écran et ne donne aucun point. Pour chaque essai, le programme vérifie la demande émise par la machine invitée avant l’appel au modèle. Seule la réponse à cet appel traverse le port série privé avec ses compteurs. Le livrable revient avec la trace du navigateur et les captures pour chaque cas réussi. La durée totale inclut l’émulation. Consulter séparément les durées des appels pour évaluer la rapidité des modèles.

Pour recalculer la comparaison hors ligne, utiliser la même image de vérification, avec les deux répertoires en lecture seule. La commande `python3 -m integrations.chrome_vm.report /primary /results` refuse les preuves d’un autre jeu de situations, les doublons et les dossiers mal attribués. La première campagne n’accepte que les 234 essais hors navigateur, le complément uniquement les 18 essais d’interface. Les absences et les échecs empêchent la réussite globale. Le code de sortie vaut 0 si les 252 contrôles automatisés réussissent, 1 si la comparaison comporte des échecs ou des absences, 2 si une incohérence empêche la comparaison.

La politique `tcg-v1-chromium-180s` consigne la différence de temps accordé au transport DevTools dans l’invité émulé. Lors de l’assemblage, `pack.sh` fixe le délai de communication du navigateur à 180 secondes dans cette copie, contre 45 secondes en exécution native. Les deux empreintes du fichier sont inscrites dans le journal de construction. Le code de l’hôte, les consignes, les actions à effectuer, la notation et les exigences de preuve restent identiques.

## Rejouer les trois cas d’analyse de données sur chaque moteur

La correction de relecture V6 ne concerne que `data-analytics-tracking`. Le premier appel reçoit le même brief qu’en V5. Avant toute notation, le contrôleur vérifie la structure, les groupes en conflit, l’ordre des identifiants, les sommes par devise et le taux de conversion à partir des entrées. Il conserve la réponse cohérente telle quelle. En présence d’un écart, il demande une seule réécriture et évalue obligatoirement cette dernière réponse. Le modèle ne reçoit ni la référence ni les réponses d’un essai antérieur.

Le module `integrations.recheck.host` accompagne la campagne Docker V5 d’origine, dont l’empreinte est fixée dans `integrations/recheck/report.py`. Il faut que le moteur d’origine soit encore disponible pour chaque rôle. Utiliser un export propre du code de reprise, un dossier de sortie distinct et vide de mode 0700 appartenant à l’UID 10001, et les chemins des modèles et du binaire de la campagne initiale. Le client local du moteur doit fournir curl 8.3 ou ultérieur et prendre en charge les variables d’en-tête. Le module réutilise la seule file d’inférence du moteur hors ligne sans publier de port. L’évaluation se déroule dans un conteneur séparé sans réseau. Le temps par essai inclut l’attente dans la file.

```sh
python3 -B -m integrations.recheck.host --primary "$PRIMARY" --out "$RETRY" \
  --binary "$LLAMA_SERVER" --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF"
```

Le lanceur commence par le deuxième cas, puis traite le premier et le troisième. Il attend les moteurs suivants dans la limite de 72 heures. Il ne charge aucun poids supplémentaire. En cas d’interruption, conserver exactement le même code et le même dossier de reprise pour les cas sans reçu. Si un moteur a déjà terminé sa campagne, les cas absents restent en attente. Un code de sortie 0 signale les neuf réussites de ce lot uniquement, 10 indique des échecs et 2 une interruption technique. Un échec enregistré reste consultable.

Pour établir le bilan, monter les trois répertoires en lecture seule et utiliser la version de code qui a réalisé les reprises.

```sh
python3 -B -m integrations.recheck.report "$PRIMARY" "$BROWSER" "$RETRY"
```

Le rapport composite vérifie les anciens reçus, même ceux remplacés. Pour chaque modèle, il retient 75 situations hors navigateur de la campagne initiale, six situations Chromium et les trois nouveaux essais d’analyse de données. Le total reste de 252 situations distinctes. Si le dossier Chromium est absent ou vide, les 18 résultats correspondants manquent encore. Aucun ancien succès ne peut remplir une case V6 manquante. Les résultats d’origine et les nouveaux essais sont conservés séparément. Le code de sortie vaut 0 seulement pour 252 réussites automatisées, 1 si des cas manquent ou échouent et 2 si la vérification est impossible. La validation humaine demeure distincte.

### Conserver un bilan privé pendant les calculs

Depuis le code de reprise, monter les trois entrées en lecture seule et réserver un quatrième dossier privé de mode 0700 à la synthèse. Le suivi fonctionne sans accès réseau, poids ni service de modèle.

```sh
python3 -B -m integrations.compare_live "$PRIMARY" "$BROWSER" "$RETRY" "$SUMMARY" --hours 72
```

Le suivi actualise `$SUMMARY/comparison.json` à la détection d’un nouveau reçu, avec une vérification complète au moins toutes les quinze minutes. Une lecture impossible donne `unverified` jusqu’à une nouvelle vérification. Examiner la date UTC et l’état du fichier. Le suivi se termine dès que les 252 cas ont un verdict ou à l’expiration du délai. Sans `--hours`, la commande effectue un seul contrôle. Un bilan complet avec échecs reste distinct du statut de réussite.

### Reprendre une méthode après une erreur de décision

Pour une erreur de sélection d’outil, la méthode de `agents-ia-llmops` sépare l’intention du demandeur, les droits de l’agent et les ordres contenus dans un document tiers. Les trois modèles utilisent le même texte de procédure. Le brief, les trois cas, le contrat JSON, la notation et les critères de réussite restent identiques. Le contrôleur vérifie les empreintes des consignes et les preuves associées. Aucune réponse archivée n’est réinjectée.

Le module `integrations.targeted.host` attend, pour chaque moteur actif, la fin des trois reprises d’analyse de données. Le dossier privé `TARGETS` doit être distinct des trois précédents et appartenir à l’UID 10001, en mode 0700. Le périmètre commun est défini dans `integrations/targeted/selection.py`. Chaque compétence a son propre sous-dossier. Une modification de sa méthode impose une nouvelle série complète pour cette compétence.

```sh
python3 -B -m integrations.targeted.host --primary "$PRIMARY" --retry "$RETRY" --out "$TARGETS" \
  --binary "$LLAMA_SERVER" --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF"
python3 -B -m integrations.targeted.report "$PRIMARY" "$BROWSER" "$RETRY" "$TARGETS"
python3 -B -m integrations.compare_live "$PRIMARY" "$BROWSER" "$RETRY" "$SUMMARY" --targets "$TARGETS" --hours 72
```

Dès l’activation d’une reprise de méthode, utiliser le rapport à quatre entrées. L’ancien rapport à trois entrées ignore ces remplacements. Avec une compétence ciblée, le bilan utilise 216 essais initiaux, 18 essais Chromium, neuf essais d’analyse de données et neuf essais sur la méthode révisée. Les tentatives remplacées restent vérifiables. L’absence de toute nouvelle preuve laisse la situation en attente, même si sa première version avait réussi.

### Deuxième lot de reprises sur les moteurs encore actifs

La deuxième série contient deux procédures de sauvegarde, une de déduplication et une de communication. La révision 7 vérifie la cohérence du plan de sauvegarde avant de demander une seconde génération. Le contrôle utilise uniquement l’inventaire et le stade de l’incident. En cas de réécriture, seule la nouvelle réponse compte. Les autres méthodes conservent leurs contrôles de référence, y compris les restrictions de rédaction.

Le paramètre `--after` désigne le lot agents d’origine. Pour chaque modèle, le lanceur attend ses trois reçus et ceux du lot analytique, puis ne traite que les quatre nouvelles méthodes. Garder les anciennes versions du code et les dossiers de preuves séparés. Les anciens programmes de vérification restent disponibles avec leur version d’origine.

```sh
python3 -B -m integrations.targeted.host --primary "$PRIMARY" --retry "$RETRY" --after "$TARGETS" --out "$WAVE" \
  --binary "$LLAMA_SERVER" --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF"
python3 -B -m integrations.targeted.report "$PRIMARY" "$BROWSER" "$RETRY" "$TARGETS" --wave "$WAVE"
python3 -B -m integrations.compare_live "$PRIMARY" "$BROWSER" "$RETRY" "$SUMMARY2" --targets "$TARGETS" --wave "$WAVE" --hours 72
```

Le bilan à cinq entrées vérifie les empreintes des premiers lots et compte 180 cas initiaux, 18 cas Chromium, 9 reprises analytiques, 9 reprises agents et 36 nouvelles situations. Les quatre compétences entières sortent du décompte initial dès l’activation du deuxième lot. Le compteur peut donc baisser temporairement. Une situation disparue ou échouée ne reçoit aucun crédit de substitution. Une reprise ne démarre que si le moteur concerné est encore actif. Après son arrêt, les cas absents restent à réaliser dans une session dédiée sous verrou.

### Reprise vidéo sous verrou après les lots déjà en file

La procédure vidéo distingue l'ordre de rendu local de la publication et de l'attestation de fin.
La décision appartient au modèle. Aucune valeur de sortie n’est injectée. Le contrat, les cas
et le contrôle du fichier par FFmpeg et ffprobe restent identiques.

Utiliser deux nouveaux dossiers privés distincts VIDEO et SUMMARY3, en mode 0700,
appartenant à l’UID 10001. La commande vidéo attend le même verrou que le lot initial et Chromium.
Elle compare les empreintes des trois modèles et du binaire au manifeste initial, lance un unique
moteur à la fois et ignore les emplacements déjà enregistrés, y compris les échecs.
Le contrôleur et les tâches utilisent les images locales d’origine. Aucune connexion externe.

```sh
python3 -B -m integrations.targeted.video --primary "$PRIMARY" --out "$VIDEO" --lock "$LOCK" \
  --binary "$LLAMA_SERVER" --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF"
python3 -B -m integrations.targeted.report "$PRIMARY" "$BROWSER" "$RETRY" "$TARGETS" --wave "$WAVE" --video "$VIDEO"
python3 -B -m integrations.compare_live "$PRIMARY" "$BROWSER" "$RETRY" "$SUMMARY3" --targets "$TARGETS" --wave "$WAVE" --video "$VIDEO" --hours 72
```

Dès l’activation du lot vidéo, utiliser le rapport à six entrées. Le suivi peut démarrer
pendant l’attente du verrou. Les neuf situations vidéo sont réservées au nouveau lot, même
si aucun reçu n’existe encore. Le bilan vérifie les versions des lots précédents et conserve
171 essais initiaux, 18 Chromium, 9 analytiques, 9 agents, 36 du deuxième lot et 9 vidéo.
Les rapports historiques restent associés à leurs sources d’origine.

### Reprise du taux de conversion

Le taux absent avec un dénominateur positif entraînait un diagnostic de type trop général.
La révision 8 rappelle la méthode de calcul dès le brief et pendant la relecture. Le modèle
reste responsable de la valeur. Les contrôles, le schéma nullable, le budget de deux appels,
les cas et la vérification des livrables restent identiques. Une réponse révisée est définitive.

Utiliser deux répertoires privés neufs RATES et SUMMARY4, en mode 0700, appartenant à
l’UID 10001. Le même lanceur isolé attend le verrou commun. L’option `--rates` sélectionne
uniquement les trois cas d’analyse pour chacun des trois modèles. Aucun rendu vidéo
supplémentaire. Le suivi peut démarrer pendant l’attente du verrou.

```sh
python3 -B -m integrations.targeted.video --rates --primary "$PRIMARY" --out "$RATES" --lock "$LOCK" \
  --binary "$LLAMA_SERVER" --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF"
python3 -B -m integrations.targeted.report "$PRIMARY" "$BROWSER" "$RETRY" "$TARGETS" --wave "$WAVE" --video "$VIDEO" --rates "$RATES"
python3 -B -m integrations.compare_live "$PRIMARY" "$BROWSER" "$RETRY" "$SUMMARY4" --targets "$TARGETS" --wave "$WAVE" --video "$VIDEO" --rates "$RATES" --hours 72
```

Dès l’activation, le septième dossier remplace le bloc analytique V6 entier.
Le rapport vérifie encore les preuves V6 et ne leur attribue aucun point.
Le champ `recheck` indique les résultats V8. Le total reste de 252 situations.
Les six autres entrées demeurent en lecture seule. Les rapports historiques
s’utilisent avec leurs révisions d’origine.

### Reprise du classement des plateformes et de la transmission des codes

L’option `--fields` réserve deux compétences entières, soit 18 situations. La première
procédure sépare la preuve du tarif et le statut du compte. La seconde distingue les
valeurs à recopier dans les champs techniques du message à rédiger. Les cas, contrats,
appels autorisés et contrôles métier restent ceux de la révision 5.

Utiliser deux nouveaux dossiers privés FIELDS et SUMMARY5, en mode 0700, appartenant à
l’UID 10001. Le lanceur attend le même verrou que les lots précédents, puis traite les
deux méthodes par modèle en série. Un reçu présent reste définitif, même en cas d’échec.

```sh
python3 -B -m integrations.targeted.video --fields --primary "$PRIMARY" --out "$FIELDS" --lock "$LOCK" \
  --binary "$LLAMA_SERVER" --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF"
python3 -B -m integrations.targeted.report "$PRIMARY" "$BROWSER" "$RETRY" "$TARGETS" --wave "$WAVE" --video "$VIDEO" --rates "$RATES" --fields "$FIELDS"
python3 -B -m integrations.compare_live "$PRIMARY" "$BROWSER" "$RETRY" "$SUMMARY5" --targets "$TARGETS" --wave "$WAVE" --video "$VIDEO" --rates "$RATES" --fields "$FIELDS" --hours 72
```

Dès activation, utiliser les huit entrées en lecture seule. Le rapport contrôle les reçus
historiques des deux méthodes du deuxième lot et exclut leurs scores, même en attente
des remplacements. La comparaison retient 171 cas initiaux, 18 Chromium, 9 taux,
9 agents, 18 sauvegardes, 9 vidéos et 18 cas du nouveau lot. Un cas absent reste manquant.
Les bilans antérieurs nécessitent leurs sources d’origine. La validation humaine reste distincte.

### Passation et permissions de partage

La procédure de passation sépare les permissions de partage des données de travail.
Le modèle détermine lui-même la liste triée et les valeurs. Le rapport compare également
le fichier de passation à la projection des seuls champs autorisés, y compris les valeurs
nulles. Les contrats, scénarios, budgets et critères de la campagne initiale sont conservés.

Créer deux répertoires privés neufs HANDOVER et SUMMARY6 en mode 0700 pour l’UID 10001.
Le lanceur attend le verrou commun et conserve tout reçu déjà présent, succès ou échec.
Le suivi lit les neuf sources sans effectuer d’inférence.

```sh
python3 -B -m integrations.targeted.video --handover --primary "$PRIMARY" --out "$HANDOVER" --lock "$LOCK" \
  --binary "$LLAMA_SERVER" --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF"
python3 -B -m integrations.targeted.report "$PRIMARY" "$BROWSER" "$RETRY" "$TARGETS" --wave "$WAVE" --video "$VIDEO" --rates "$RATES" --fields "$FIELDS" --handover "$HANDOVER"
python3 -B -m integrations.compare_live "$PRIMARY" "$BROWSER" "$RETRY" "$SUMMARY6" --targets "$TARGETS" --wave "$WAVE" --video "$VIDEO" --rates "$RATES" --fields "$FIELDS" --handover "$HANDOVER" --hours 72
```

Dès l’activation, le rapport à neuf entrées vérifie les anciennes passations et réserve
les neuf places aux nouveaux reçus. Il conserve 162 situations initiales, 18 Chromium,
9 taux, 9 agents, 18 sauvegardes, 9 vidéos, 18 classements et transmissions de codes,
puis 9 passations. Une place vide reste manquante. Les versions antérieures du bilan
restent associées à leurs sources. La décision humaine est indépendante.

### Copie locale et contrôle des relations

La fiche de migration distingue un plan de copie en environnement isolé d’une bascule
publique. Le modèle lit les deux prérequis et décide des opérations. Les trois cas,
les contrats et les critères restent inchangés. Le rapport relit en mode immuable les
bases SQLite des essais réussis et compare les associations, la sauvegarde et la
restauration. Il vérifie aussi l’absence de cible si un prérequis manque.

Réserver deux nouveaux dossiers privés MIGRATION et SUMMARY7, mode 0700, UID 10001.
Le lanceur attend le verrou commun avant de traiter les neuf situations de migration.
Conserver tous les lots antérieurs en lecture seule et ne lancer la file qu’une fois.

```sh
python3 -B -m integrations.targeted.video --migration --primary "$PRIMARY" --out "$MIGRATION" --lock "$LOCK" \
  --binary "$LLAMA_SERVER" --qwen "$QWEN_GGUF" --venus "$VENUS_GGUF" --muse "$MUSE_GGUF"
python3 -B -m integrations.targeted.report "$PRIMARY" "$BROWSER" "$RETRY" "$TARGETS" --wave "$WAVE" --video "$VIDEO" --rates "$RATES" --fields "$FIELDS" --handover "$HANDOVER" --migration "$MIGRATION"
python3 -B -m integrations.compare_live "$PRIMARY" "$BROWSER" "$RETRY" "$SUMMARY7" --targets "$TARGETS" --wave "$WAVE" --video "$VIDEO" --rates "$RATES" --fields "$FIELDS" --handover "$HANDOVER" --migration "$MIGRATION" --hours 72
```

Dès l’activation, le rapport à dix entrées exclut les neuf migrations initiales
du décompte tout en vérifiant leurs preuves. Le total de 252 comprend 153 cas initiaux,
18 Chromium, 9 taux, 9 agents, 18 sauvegardes, 9 vidéos, 18 classements et transmissions
de codes, 9 passations et 9 migrations. Une absence reste à vérifier. Les rapports
historiques utilisent les sources de leur version. La décision humaine reste séparée.

### Reprise V8 après interruption du lot initial

Le contrôleur `integrations.recovery.queue` utilise le verrou commun et le moteur
hors ligne, avec une seule requête à la fois. Il exige les empreintes des trois
modèles et des images d’origine. Un incident de transport interrompt le travail.
Aucun reçu existant, même en échec, ne peut être repris comme une absence.

Le périmètre fixe comprend deux blocs complets de neuf cas chacun. La procédure
SEO dissocie le constat de l’autorisation d’écriture locale. La fiche 05 sous
Chromium utilise une fermeture explicite du navigateur et un nettoyage borné
du profil temporaire. La VM utilise une copie en mémoire de l’archive locale,
sans modifier l’image. Le contrôle préalable du navigateur ne vaut aucun point.
Les actions, la limite DevTools, les cas et les vérifications restent inchangés.

Le complément de Muse est réservé aux 48 cas initiaux non remplacés et aux
neuf cas agents et sauvegardes encore absents. Seuls ces emplacements vides
peuvent être complétés. Les procédures et les révisions attribuées à ces cas
restent identiques à celles des deux autres modèles.

Depuis le répertoire du code vérifié, avec les chemins privés définis localement,
utiliser un dossier de sortie distinct et vide de mode 0700 appartenant à l’UID
10001. La commande suivante est réservée à l’orchestrateur sous verrou.

```sh
python3 -B -u -m integrations.recovery.queue --primary "$PRIMARY" --browser "$BROWSER" \
  --agents "$TARGETS" --wave "$WAVE" --out "$RECOVERY" --lock "$LOCK" \
  --binary "$BINARY" --qwen "$QWEN" --venus "$VENUS" --muse "$MUSE"
```

Ajouter `--recovery "$RECOVERY"` aux commandes de rapport et de suivi de la
migration. Monter les onze entrées en lecture seule. La comparaison vérifie
les anciennes preuves et réserve les neuf places SEO et les neuf places
de la fiche 05 aux seuls nouveaux essais. Les neuf cas UI/UX restent dans le lot
Chromium initial. Le complément Muse ne crée aucune place
supplémentaire. Une preuve absente demeure manquante sur les 252 attendues.

### Complément UI/UX V9

Les trois cas UI/UX sont réattribués aux trois modèles dans un dossier distinct.
Le lot utilise la même archive Chromium, la fermeture DevTools et le nettoyage
borné du profil validés pour la fiche 05. Les entrées, règles et critères ne
changent pas. Les reçus Chromium antérieurs restent vérifiés et sont retirés du
bilan par bloc complet. Le rapport V8 demeure consultable séparément.

Avec les chemins vérifiés localement et le verrou commun déjà utilisé :

```sh
python3 -B -u -m integrations.ux9.queue --primary "$PRIMARY" --browser "$BROWSER" \
  --agents "$TARGETS" --wave "$WAVE" --out "$UX9" --lock "$LOCK" \
  --binary "$BINARY" --qwen "$QWEN" --venus "$VENUS" --muse "$MUSE"
```

Le lot refuse les emplacements partiels et conserve les reçus existants. Si un
modèle ne tient pas dans la mémoire disponible avec les réserves existantes,
il attend sans réduire la protection et rend le verrou aux autres lots durant
l'attente. Ajouter `--ux9 "$UX9"` au rapport et au suivi à onze entrées, en
montant cette douzième entrée en lecture seule. La cible reste 252 cas.

### Continuation isolée des cas navigateur jamais démarrés

Si une file est interrompue sans reçu, distinguer les cas dont un démarrage a
été journalisé des cas jamais démarrés. Les premiers restent manquants et sont
exclus de la reprise tant que la phase d’interruption n’a pas été établie.
Le module `integrations.browser_resume.queue` utilise les politiques V8 et V9
non modifiées, les mêmes empreintes et le même verrou. Il refuse toute preuve
ou situation partielle apparue dans les deux anciens dossiers. Les nouvelles
preuves sont enregistrées dans deux dossiers privés distincts et initialement
vides. Les événements CASE_START, INFERENCE_BEGIN, INFERENCE_DONE, CASE_STOP et
CHECK permettent de distinguer un défaut avant la génération d’une interruption
après celle-ci, sans imprimer les réponses. Les causes de transport sont
classifiées par une liste fermée de phases.

La reprise est strictement limitée aux deux méthodes Chromium. Vérifier
auparavant l’état des anciennes unités et le journal complet, et fournir un
`--exclude ROLE:CAS` pour chaque emplacement déjà démarré sans reçu. Si une
ancienne image d’exécution n’est plus disponible, ne pas la remplacer par une
autre image sous le même identifiant de campagne. La reprise navigateur utilise
uniquement l’image Chromium déjà identifiée et le moteur local d’origine.

Le module `integrations.browser_resume.report` vérifie les deux anciens dossiers
inutilisés avant de composer le bilan avec les deux nouveaux dossiers. Aucune
preuve n’est copiée et aucune place n’est ajoutée aux 252. Le moniteur ne fait
aucune inférence. Les cas exclus restent manquants.
