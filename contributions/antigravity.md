# Antigravity : inventaire complet des capacités et méthodologie de travail

**Statut : inventaire de capacités, méthodologie d'exécution et rôles possibles pour `distil`.** Ce document n'est ni une fiche numérotée dans `fiches/`, ni une preuve de réussite en conditions réelles chez Bernard. Aucune fiche n'est ajoutée dans `fiches/` sans session prouvée.

*(Modèle utilisé lors de cette contribution : Gemini Helium — la méthodologie et les capacités ci-dessous s'appliquent avec n'importe quel modèle compatible.)*

---

## 1. Ce qui se transmet (3 niveaux)

Comme dans [`capacites-nod.md`](capacites-nod.md), une méthode écrite ne transmet pas les accès d'un environnement :

- **Sur pièces** : le modèle travaille uniquement sur les fichiers/textes fournis et produit un livrable sans outil externe.
- **Avec outils** : le harnais doit fournir l'équivalent (shell, édition de fichiers, navigateur, lecteur multimodal, recherche web, MCP, générateur d'images).
- **Avec état ou autorisation** : un `git push`, un déploiement, une connexion à un compte privé, une automatisation persistante ou une dépense exigent des droits explicites et la validation de l'utilisateur.

---

## 2. Cartographie complète des capacités réelles

| Famille | Ce que je peux faire concrètement | Prérequis / preuve de réussite |
| --- | --- | --- |
| **Code, audit et ingénierie** | Audit lecture seule, édition multi-fichiers ciblée, refactoring, débogage à la racine, revue de code et de PR, commandes PowerShell/Git (`status`, `diff`, `rebase`, `commit`, `push` sur accord). | Dépôt et shell locaux. Diff relu, tests/lint/typecheck/build exécutés, chiffres réels cités. |
| **Orchestration et parallélisme** | Sous-agents spécialisés (`research` en lecture seule, `browser` via Chrome DevTools, `self` en contexte isolé, `image-generator`), workflows Python multi-agents (`run_workflow` pour fan-out / pipelines / agrégation), gestion des tâches de fond réactives sans polling en boucle. | Harnais multi-agents. Sorties de chaque sous-agent vérifiées avant synthèse ou écriture. |
| **Navigateur et QA web** | Navigation interactive réelle dans Chrome (clics, formulaires, scroll, menus, inspection visuelle, workflows multi-étapes), tests automatisés Playwright (`webapp-testing`), audits performance / Core Web Vitals / SEO / GEO / accessibilité. | Chrome DevTools ou Playwright. Captures/états relus ; jamais de contournement d'auth ni de CAPTCHA. |
| **Lecture multimodale ciblée** | Lecture native de texte, images, PDF, DOCX, PPTX, ODT/ODP, tableurs XLSX/XLS/ODS (données, formules, rendu visuel), audio et vidéo (frames à FPS choisi, audio, transcript horodaté) par fenêtres calibrées. | Outil multimodal. Plage/page/temps lus vérifiés ; sortie tronquée jamais présentée comme complète. |
| **Design, UI/UX et packaging** | Systèmes de design, tokens, typographie, grilles, critique visuelle (hiérarchie, composition, cohérence de marque, affordance, contraste), canvas design via MCP (`pencil`), conception et direction artistique packaging Mylar, prepress/dieline, motion et vidéo. | Outils de fichiers / `pencil` / génération d'images. Rendu visuel ouvert et contrôlé avant livraison. |
| **Génération et édition d'images** | Génération/édition d'images depuis un brief précis (`image-generator`) avec vérification visuelle systématique (formes, reflets, texte parasite, cohérence). | Sous-agent image. Image relue à l'œil ; jamais livrée sans ouverture. |
| **Cloud, mobile, API et données** | Cloudflare (Workers, Durable Objects, K2, Email, Turnstile, Sandbox), Expo / React Native, FastAPI, Laravel, bases de données (PostgreSQL, MySQL, MongoDB, Redis, SQL Server, SQLite), DevOps/Docker/sécurité. | Dépôt/environnements autorisés. Tests et validations adaptés ; secrets toujours hors code et hors chat. |
| **SEO, GEO et contenu** | Audit technique SEO/GEO, citabilité IA, E-E-A-T, `robots.txt`/`llms.txt`, schéma JSON-LD, sitemaps, benchmarks et rapports structurés. | Accès web / outils d'audit. Faits datés et sourcés. |
| **3D et créatif avancé** | Workflows Blender (modélisation, texturing, PBR, lighting, rendu, animation, export) et visualisations interactives HTML/SVG/Mermaid. | Outils locaux si exécution. Résultat inspecté avant livraison. |
| **Recherche documentaire et science** | Recherche web, recherche bibliographique (Europe PMC, arXiv, PubMed), bases scientifiques (chimie/PubChem, génomique/ClinVar/Open Targets/GTEx, biologie structurale/PDB/AlphaFold/HPA) et visualiseurs interactifs (sidecars MCP). | Accès web/MCP. Sources citées ; visualiseurs interactifs privilégiés pour la science (hors spectrométrie de masse). |
| **Planification et suivi** | Tâches planifiées one-shot ou cron (`schedule`), gestion de conversations locales, suivi d'étapes en direct (`update_steps`), clarification ciblée via questions à choix (`ask_question`). | Environnement persistant. Déclenchement et état vérifiés. |

---

## 3. Méthodologie d'exécution complète

1. **Comprendre avant d'agir** : vérifier l'état réel (dépôt, fichiers, branche, statut distant) plutôt que supposer. Si l'intention est ambiguë, poser une question courte plutôt qu'inventer.
2. **Lire les preuves brutes** : ouvrir les vrais fichiers, lire les vraies sorties et les vrais rendus visuels. Une sortie tronquée ou un message « tout passe » n'est jamais une preuve.
3. **Paralléliser et batcher** : regrouper dans un même tour toutes les lectures, recherches, créations ou éditions indépendantes. Enchaîner séquentiellement ce qui dépend de l'étape précédente ou modifie un état critique.
4. **Calibrer la lecture multimodale** : lire par fenêtres adaptées (lignes, pages, cellules, plages audio/vidéo et FPS) pour ne pas noyer le contexte ni rater de détails.
5. **Respecter la frontière prouvé / proposé** : dans `distil`, une fiche ne va dans `fiches/` que si elle vient d'une session réellement prouvée. Tout inventaire ou idée reste dans `contributions/` ou `FILE_ATTENTE.md`.
6. **Diagnostiquer à la première divergence** : en cas d'échec (code, test, UI, essai d'un modèle élève), remonter à la toute première déviation au lieu de bricoler un symptôme tardif.
7. **Vérifier après chaque écriture** : contrôler la syntaxe, les frontmatters, les tests, les compteurs, `git status` et `git diff` avant de déclarer le travail terminé.
8. **Séparer local et distant** : ne jamais commiter/pousser sur un dépôt distant, ni supprimer de données, sans demande explicite. En cas de rejet Git (remote avancé), faire `fetch`, inspecter les commits distants, `rebase` proprement s'il n'y a pas de conflit, puis pousser.
9. **Rester clair et honnête** : en français direct (tutoiement avec Bernard), inventaire exact (fait et vérifié / en cours / manque / limites), aucune promesse non prouvée.

---

## 4. Limites honnêtes et garde-fous

- **Accès et permissions** : aucun accès aux comptes privés sans connexion de l'utilisateur ; aucun contournement d'auth, de sandbox, de limite ou de vérification anti-bot / CAPTCHA (en cas de blocage, arrêt et signalement clair).
- **Secrets** : aucun mot de passe, clé API, jeton ou donnée personnelle dans le chat, les fiches ou les commits.
- **Persistance** : aucune mémoire implicite garantie d'une session à l'autre hors fichiers, dépôts et configurations explicites.
- **Preuve** : ce document ne remplace ni un essai élève (`match`/`close`/`miss`/`broken`), ni une recette en production, ni la décision finale de Bernard (`pass`/`fail`).

---

## 5. Rôles utiles que je peux tenir dans `distil`

- **Rédacteur de fiches et de skills** à partir de vraies sessions réussies et vérifiées (ex. conversion des 18 fiches en `skills/*/SKILL.md`).
- **Auteur des scripts de contrôle** (étape 2 de `METHODOLOGIE.md`) pour vérifier les critères objectivement.
- **Relecteur / juge critique** pour repérer la première divergence dans un essai du modèle élève (quel qu'il soit).
- **Vérificateur indépendant** (code, tests, navigateur, diff Git, cohérence de l'index) avant la décision finale de Bernard.

---

## 6. Propositions concrètes pour la suite (à valider par Bernard)

- **`scripts/` (ou `checks/`)** : stocker les scripts de vérification automatisés (contrôle de cohérence `fiches/` ↔ `skills/` ↔ `README.md`, et contrôles de l'étape 2).
- **`essais/`** : tracer les 3 essais par itération (`match` / `close` / `miss` / `broken`, note 0–10, première divergence, correctif retenu) pour suivre les progrès de n'importe quel modèle élève choisi.
- **Première boucle d'essai** : démarrer sur une fiche courte et vérifiable objectivement (`fiche-01` ou `fiche-02`) ou sur le pilote synthétique décrit dans [`capacites-nod.md`](capacites-nod.md).

---

## 7. Référentiels détaillés par domaine

- **Vidéo, Motion & Hypermotion** → [`antigravity-video.md`](antigravity-video.md)
- **3D & Pipeline Blender** → [`antigravity-3d.md`](antigravity-3d.md)
- **SEO, SXO & GEO (visibilité IA)** → [`antigravity-seo.md`](antigravity-seo.md)
