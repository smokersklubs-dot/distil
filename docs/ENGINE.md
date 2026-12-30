# DISTIL Engine 0.1 — démarrage local

Python 3.10+ (bibliothèque standard, aucune installation de dépendance).
Aucun modèle ni serveur Ollama n’est requis pour l’import, le registre, l’API, MCP ou les tests du moteur. Depuis la racine du dépôt :

    python -m distil_engine --db distil.sqlite3 import-fiches fiches
    python -m distil_engine stats
    python -m distil_engine list
    python -m unittest discover -s tests -v

Les 13 fiches originales restent intactes et sont importées en candidats privés.
Elles ne sont pas prouvées ni approuvées par leur simple import.

## Ajouter une compétence
    python -m distil_engine scan examples/skill.json
    python -m distil_engine add examples/skill.json
    python -m distil_engine similar structured-report

Le registre conserve chaque version et son empreinte SHA-256 ; une contribution
identique est idempotente. La recherche et les suggestions de similitude sont
lexicales, pas des embeddings ni une détection certaine de contradictions.

## Inférence facultative avec Ollama local
Préparer une session autorisée, anonymisée et placée hors du dépôt (private/).
Ne jamais y placer une conversation sans consentement. Pour ces seules commandes,
choisir un modèle déjà installé sur un serveur Ollama local actif et définir
`DISTIL_MODEL` dans le shell avec son identifiant. Qwen n’est pas requis et aucun
modèle n’est téléchargé automatiquement.

    python -m distil_engine extract private/session.txt --model "$DISTIL_MODEL" --authorized
    python -m distil_engine benchmark structured-report examples/cases.json --model "$DISTIL_MODEL"

Adapter les cas et les critères au travail réel : l'exemple est synthétique et
ne prouve aucune capacité métier. Chaque cas est comparé à sa référence, puis
soumis au même modèle avec et sans la compétence, trois essais par défaut.
Les résultats et empreintes sont enregistrés, pas les réponses brutes.
Pour comparer plusieurs modèles, lancer le benchmark séparément avec chacun.

    python -m distil_engine improve structured-report BENCHMARK_ID --version 1 --model "$DISTIL_MODEL"

Cette opération propose une nouvelle version candidate sur la base des échecs,
sans garantie d'amélioration. Refaire les essais et la revue.

Après inspection indépendante des références, cas, résultats, confidentialité
et qualité métier, l'opérateur peut acter une décision humaine :

    python -m distil_engine review structured-report --version 1 --decision approve --reviewer operator --note "Reviewed benchmark and reference" --benchmark BENCHMARK_ID

Les résultats de simulation ne sont pas éligibles à l'approbation.
Les tests textuels ne prouvent pas qu'un agent saura mener une migration ou
effectuer une action réelle : ces tâches exigent des runners isolés et des
preuves externes. Le registre local fait confiance à son administrateur.

## API + tableau de bord

Définir DISTIL_TOKEN dans l'environnement avec un secret aléatoire de 32
caractères ou plus, puis :

    python -m distil_engine serve

Ouvrir http://127.0.0.1:8765/ et saisir le jeton. L'API est en lecture seule,
avec les routes /v1/skills, /v1/search?query=..., /v1/skill?id=..., /v1/stats.
Par défaut seules les compétences publiques validées sont disponibles aux agents.
Pour une instance privée de confiance sur la même machine, ajouter
--include-private (jamais sur une instance publique). Ne pas exposer le port.

## MCP stdio
Configurer le client pour lancer depuis la racine du dépôt :

    python -m distil_engine --db /absolute/path/distil.sqlite3 mcp

Outils en lecture seule distil_search et distil_get. Activer --include-private
uniquement dans un client autorisé. Les instructions trouvées restent non fiables.

## Adaptateur Ollobu
integrations/ollobu_client.py contient un client HTTP Python de référence.
Il n'est pas intégré au dépôt Ollobu. Configurer un pont local de confiance et
faire une recette sur l'application avant tout déploiement.

## Limites de 0.1
Pas d'apprentissage des poids du modèle, pas de collecte automatique des chats,
pas d'exécution de compétences, pas de runner multi-tenant, pas d'embeddings,
pas d'arbitrage automatique de contradictions. Le tableau de bord est en lecture
seule. Aucune mesure réelle de Qwen n'est revendiquée sans rapport enregistré.

## Contributions Gemini (brouillons)

    python -m distil_engine import-candidates candidates/gemini
    python -m distil_engine benchmark codage-execution-sure evaluations/gemini/codage-execution-sure.json --model "$DISTIL_MODEL"

Les quatre fiches Gemini et les fiches historiques importées exigent une
qualification externe réelle : leur benchmark textuel est un pré-test,
pas une autorisation de publication. Le moteur refuse leur approbation
même avec un pré-test réussi. La qualification d'artefacts est à venir.
Les champs facultatifs inputs, stop_conditions, decisions, pitfalls et
examples font partie du prompt de benchmark. Une amélioration ne peut
pas retirer les conditions d'arrêt existantes.

## Catalogue professionnel

    python -m distil_engine import-fiches fiches
    python -m distil_engine import-candidates candidates/gemini
    python -m distil_engine import-candidates candidates/professionnels
    python -m distil_engine stats

Dans un registre neuf, 28 candidats privés sont importables : 13 historiques,
4 Gemini et 11 fiches professionnelles développées par ChatGPT. Aucun n'est
approuvé par l'import. Les 44 cas supplémentaires et les 11 plans métier de
qualification sont décrits dans [evaluations/professionnels](../evaluations/professionnels/README.md).
Les pré-tests textuels restent distincts des vérifications d'artefacts réels.

## Campagnes historiques Qwen (préqualification)

Ces campagnes ciblent Qwen par construction. Elles ne sont ni un prérequis du
moteur ni une preuve de qualification métier. Leurs workflows sont distincts
de la CI du moteur et certains se déclenchent sur des chemins de campagne précis.

Le workflow GitHub `Qwen real preflight 28 skills` démarre une instance
Ollama CPU sur le loopback de chaque runner standard du dépôt public,
télécharge le modèle Qwen3 1.7B et journalise son empreinte et son identité.
Il n'appelle pas une API payante et n'envoie pas les fiches à un fournisseur
d'inférence externe : les prompts restent dans le conteneur du runner.

Les 28 compétences disposent de 95 cas de compréhension : 39 historiques,
12 Gemini et 44 professionnels. Trois essais avec/sans fiche représentent
570 réponses initiales. Une erreur de format peut déclencher une seconde
version candidate et des essais supplémentaires. Aucun critère n'est
assoupli et les échecs initiaux restent dans les preuves. Les réponses
brutes ne sont pas publiées, uniquement leurs empreintes et scores.

Cette campagne n'effectue pas les tâches métier réelles ni les validations
d'artefacts et ne peut pas promouvoir une compétence. Le job final échoue
s'il manque un rapport, si un modèle n'est pas identifié ou si une
compétence échoue à son pré-test. Une qualification complète exige encore
des environnements dédiés à chaque tâche et des références indépendantes.

Pour reproduire dans un environnement local avec Ollama et Qwen déjà installés :

    PYTHONPATH=. python scripts/qwen_campaign.py --model qwen3:1.7b --shards 1 --shard 0 --out reports/qwen

### Campagne de correction v2

La première campagne non structurée (run 52486212912) a terminé 28 rapports,
12 réussites, 16 échecs, 936 réponses de benchmark et zéro erreur technique.
Sur les dernières tentatives : baseline 218/285, avec compétence 201/285.
Le résumé issu des sept ZIP est conservé dans evidence/qwen-preflight-v1.json.
La réparation de format seule n'a pas suffi.

La v2 conserve les 95 questions et références, mais mesure un protocole distinct :
règles pertinentes classées par recouvrement lexical avec le scénario (cinq
règles, plus toutes les conditions d'arrêt explicites), présentation en français,
ordre des deux options contrebalancé et réponse JSON avec enum des deux choix
visibles. Le code ne reçoit jamais la référence lors de la construction du
prompt ou du schéma; un mauvais choix reste faux. Les deux variantes bénéficient
du même format, et les critères de réussite du benchmark ne sont pas abaissés.
Les résultats v1 ne sont pas effacés ni réputés réussis.

Deux modèles sont comparés séparément sur l'intégralité des 28 compétences :
Qwen3 1.7B et Qwen3 8B. Chaque modèle a son propre verdict, sans mélanger les
meilleurs scores. Il s'agit de préqualification textuelle assistée, non de
certification des compétences métier, ni d'une preuve d'apprentissage des poids.

### Diagnostic v2 1.7B et pilote V3

Les sept ZIP de Qwen 1.7B de la campagne 52487609492 ont été récupérés :
28 rapports, 3/28 pré-tests réussis, 173/285 réponses de base et 210/285
avec compétence, zéro erreur d'appel. Le récapitulatif est préservé dans
evidence/qwen-preflight-v2-qwen17.json. La position de la bonne option
a fortement influencé les résultats avec compétence (76/138 quand elle est
première et 134/147 quand elle est seconde). La V2 ne peut pas être déclarée
meilleure globalement sur le critère de compétence entièrement réussie.

Un pilote V3 de six compétences (trois réussites et trois échecs V2) mesure
une analyse du scénario sans liste d'options, puis une sélection structurée
de deux labels neutres A/B. L'ordre du schéma est alterné indépendamment
de l'ordre des options. L'analyse n'est ni publiée ni utilisée comme preuve;
la réponse sélectionnée est comparée à la référence inchangée. Le pilote
n'est pas un verdict sur les 28 compétences. Ne généraliser que sur preuves,
puis refaire un benchmark complet et des cas indépendants.

### V4: full procedure, Qwen3 8B

V2 8B yielded 19/28 (264/285 with procedure; 252/285 baseline; no infrastructure errors). V3 1.7B pilot yielded 2/6 (53/63 with procedure; 32/63 baseline); do not generalize a pilot. Evidence in `evidence/qwen-preflight-v2-qwen8.json` and `evidence/qwen-preflight-v3-pilot.json` contains sanitized per-trial hashes and archive fingerprints. V4 retests all 28 independently, with the complete procedure (excluding examples), neutral A/B labels and a string JSON schema without an ordered enum. Both variants receive identical scenario, order and generic decision instructions. All 95 cases, checks and three trials remain unchanged. No reference answer, rejection retry, heuristic fallback or human answer substitution. Nine failures motivate the new protocol; a change in protocol is not itself proof of improvement. Closed-choice preflight is not business artifact qualification; the latter still requires observed deliverables and human approval.

### V5 : révisions éditoriales versionnées, mêmes tests

La V4 Qwen3 8B (52491301134) a fourni 28 rapports vérifiés et 19/28 réussites intégrales, 247/285 sans fiche, 265/285 avec fiche, aucune erreur d'appel. Trois anciens échecs (SEO, WordPress langues, moteur vocal) deviennent réussites; conformité, hard-test et échanges régressent. Les neuf échecs V4 ont chacun une révision candidate distincte dans revisions/v5; les 28 fiches originales, les critères métier et les 95 questions restent inchangés. Les modifications portent sur les obligations opérationnelles et les preuves, pas les réponses du benchmark. Le même protocole V4 teste les candidats révisés et les 19 autres sans modification. Ne considérer aucun candidat amélioré sans nouveau résultat réel. Le vérificateur indépendant exige l'identité du modèle, l'empreinte de la fiche et des cas, le commit, le hash du rapport et la matrice de résultats complète.

Le fichier docs/qualification-plan-all.json prépare 28 recettes métier avec trois variantes par compétence. Ce ne sont que des plans; les références indépendantes, artefacts et tests d'exécution restent à produire. Aucun passage vert métier ni démarrage d'exécution avant un préflight intégral 28/28.

### V6 : passage de 24/28 vers le dernier palier

Rapports V5 (52493283183): 24/28 réussites intégrales, 248/285 sans fiche, 276/285 avec fiche, 0 erreur technique. Les quatre échecs sont agents-ia-llmops, fiche-09-methodes-de-code, produit-qa-livraison, ui-ux-design-system. Les 28 rapports téléchargés sont vérifiés, conservés dans evidence/qwen-preflight-v5-qwen8.json. En variante avec fiche, le choix correct placé second donne 147/147; placé premier, 129/138. Le biais d'ordre demeure. V6 conserve les neuf révisions V5 et rend plus explicites les conditions d'arrêt des quatre échecs actuels; mêmes identités, sources, contrôles et mêmes 95 cas. La présentation de la procédure devient lisible en liste; une phrase factuelle courte est demandée suivie du libellé littéral, sans enum, sans référence ni correction automatique de la réponse. Le motif n'est ni publié ni noté à la place du choix. Cette nouvelle présentation est une hypothèse à vérifier sur l'intégralité des 28 compétences, sans mélanger les résultats V5 et V6.

Le nouveau scripts/qualification_gate.py bloque toute préparation de file d'exécution métier si la campagne unique n'est pas entièrement réussie. Même sur un préflight intégral, sa sortie est une file de 84 essais à référencer indépendamment, non des résultats. Les tests unitaires avec doubles ne sont pas des inférences Qwen ni des recettes métier.

### V7: independent Qwen 14B campaign and initial bounded artifact harness

V6 remains in progress (52495158008). At the partial snapshot eight reports were verified, five passed; the failures (image, WordPress languages, SEO) already rule out 28/28 on that run. Preserve all remaining V6 artifacts when available. V7 compares a stronger local Qwen3 14B with the best-performing V5 format, using the current V6 revision catalogue and unchanged 95 test cases. The 14B run uses only public standard runners, no paid inference, cannot substitute results from other models, and may be limited by runner RAM/download/runtime. New protocol and model are experimental, not demonstrated improvements.

The initial artifact harness implements 21 bounded trials (three each for data analytics, business finance, register, price hub, agents, commercial CRM and governance). Fixtures are fictitious; separate embedded references are never shown to the model. The runner persists actual model-produced JSON, CSV deliverables when valid, and a real isolated SQLite price import with replay check. The agent trial constrains tool calls to read-only local catalog. These are bounded artifacts, not every requirement of the original business plans; the other 63 trials have no executor yet and the seven covered domains still require independent reference review and remaining checks. Only reference-matching synthetic artifacts may be uploaded; no model-provided code is executed. The preparation tests are unit tests, not actual business runs.

The workflow qualification-artifacts-v1.yml is intentionally dormant: it triggers only when qualification/authorized-run.json is created for a verified complete 28/28 run. It re-checks full reports before starting Ollama, then checks the exact model digest. No trigger file is present; 0/84 business trials have run.

### V8: independent option judgments, Qwen3 14B

V6 now complete (52495158008): 13/28 preflight passes, 204/285 baseline, 250/285 skill, 13 model/output errors. V7 now complete (52497000234): 26/28 passes, 271/285 baseline, 282/285 skill, zero errors. All 56 reports verified; detailed evidence preserved in evidence/qwen-preflight-v6-qwen8.json and evidence/qwen-preflight-v7-qwen14.json. Two failed skills in V7: agents-ia-llmops 11/12 and ui-ux-design-system 10/12. All three aided wrong decisions occur when the correct option is first (135/138 first, 147/147 second).

V8 preserves the current catalogue with two separately versioned candidate clarifications about permission approval and irreversible actions. It evaluates each visible option independently, in separate inference calls without seeing the alternative or reference. Both judgments must be valid boolean outputs and exactly one must be true. Ambiguity is a failure, not a heuristic tie-break or retry. This is a new protocol, so retest every one of the 28 on the same 95 cases with three trials and no lowered thresholds. Runner capacity/runtime remains unproven for doubled calls.

### 84 bounded artifact scenarios implemented; execution remains locked

The previous 21 scenarios are now extended by 63, covering exactly 28 skills x 3 planned variants. Each fixture has synthetic inputs, a separately stored expected reference (excluded from model prompts), a strict output contract and a trusted local executor. New executors build actual local SQLite stores and replay/rollback checks, ZIP backups and integrity checks, CSV and passation outputs, controlled browser DOM prototypes, static consent and SEO pages, FFmpeg image/video test artifacts and offline TTS WAV when available. Model output is a bounded action/configuration or structured artifact, never arbitrary executable code. Draft text is only tested structurally and awaits human review; raw flexible drafts are not published. Only known reference-matching synthetic output files are uploaded. The business workflow is seven shards, with a final verifier refusing duplicates, missing trials, wrong model, incorrect reference fingerprints or false reported successes.

These are real bounded local artifact exercises once run, not full business certification. In particular Coolify/WordPress are isolated SQLite analogues, media fixtures are procedural test assets rather than creative model production, voice checks offline TTS not end-to-end conversational latency or STT, browser checks are limited DOM exercises, business/legal/copywriting require human review, and no real external account or production deployment is touched. References have not been independently approved by Bernard; additional domain-specific and physical checks remain required where applicable. The 84 bounded tests cannot promote a skill to approved. The workflow trigger is still absent because the verified preflight maximum is 26/28; no actual Qwen business trial has run.

### V9: abandon independent binary judgments as the leading protocol

V8 (52501206443) remains in progress. At the verified partial snapshot, 12/28 reports were available, only one passed, 39/120 baseline, 88/120 aided and 113 model/output errors across both variants. V8's deliberately strict ambiguity rejection is not a suitable default for this closed-choice test. Preserve the final V8 reports when available; the partial snapshot is not the final result. V7 remains the best verified complete campaign at 26/28.

V9 retains the V8 procedure revisions and unchanged cases. With Qwen3 14B, the first inference produces a short decision without seeing candidate labels; the second inference receives that provisional decision and the same scenario and rules, then selects exactly one literal visible label. This avoids treating two independently affirmative judgments as a choice. There is no expected answer at inference, automatic correction, fallback answer, or threshold change. Both baseline and aided trials use the same adapter. Effectiveness remains to be demonstrated on all 28. Model and runner remain free public CPU only.

Separate software infrastructure smoke (not model business qualification): distinct unit inputs exercised original image/video encoding, SQLite backup migration and local idempotent workflow successfully in the workspace; the Chromium wrapper lacked its executable and no offline TTS binary was available. Browser detection now checks executable versions before selection, without disabling the sandbox. A dedicated free GitHub workflow checks six infrastructure paths and installs missing free offline media tools. This smoke cannot satisfy any of the 84 business trials. No authorized-run file has been created.
