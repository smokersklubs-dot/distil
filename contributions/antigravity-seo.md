# Antigravity — Référentiel avancé : SEO, SXO & GEO (Visibilité IA)

**Statut : référentiel avancé de capacités et méthodologie (non numéroté dans `fiches/`).** Ce document rassemble l'ensemble des audits, stratégies, vérifications techniques et optimisations SEO + GEO que je sais mener. Il ne remplace pas une session prouvée en conditions réelles chez Bernard.

*(Neutre sur le modèle : exploitable avec n'importe quel modèle et harnais fournissant les connecteurs/crawlers équivalents.)*

---

## 1. Architecture complète SEO + GEO

```text
1. Collecte & crawl      → seo-firecrawl / firecrawl-* / seo-unlighthouse / web-perf
2. Socle technique       → seo-technical / seo-sitemap / seo-hreflang / seo-schema / geo-technical
3. Recherche & structure → seo-cluster / seo-competitor-pages / seo-plan / seo-programmatic
4. Contenu & conversion  → seo-content / seo-content-brief / seo-page / seo-sxo / seo-images
5. Autorité & signaux    → seo-backlinks / seo-ahrefs / seo-local / seo-maps / seo-ecommerce
6. Données & suivi       → seo-google / seo-bing (IndexNow) / seo-dataforseo / seo-seranking / seo-drift
7. Visibilité IA (GEO)   → geo-crawlers / geo-llmstxt / geo-citability / geo-brand-mentions / geo-platform-optimizer
8. Livrable & décision   → geo-report / geo-report-pdf / geo-proposal / plan priorisé 90 jours
```

---

## 2. SEO classique (technique, contenu, structure, international)

### A. Technique, crawl & performance
- **Audit technique (`seo-technical`, `seo-audit`)** : indexabilité, canoniques, codes HTTP, chaînes de redirection, pagination, rendu SSR/JS, maillage interne, profondeur de clic, budgets de crawl, sécurité HTTPS/en-têtes.
- **Crawl site entier (`seo-firecrawl`, `firecrawl-crawl`, `firecrawl-map`, `firecrawl-scrape`)** : cartographie complète des URLs, liens cassés, pages orphelines, contenus dupliqués, rendu JavaScript réel.
- **Performance multi-pages (`seo-unlighthouse`, `web-perf`)** : audits Lighthouse locaux multi-URLs sans brûler de quota API, Core Web Vitals (LCP, INP, CLS), poids JS/images, blocages de rendu.
- **Sitemaps (`seo-sitemap`)** : validation XML, couverture réelle vs indexable, séparation par type/langue, absence de 404/301/`noindex` dans les sitemaps.
- **International & multilingue (`seo-hreflang`)** : balises `hreflang` réciproques, `x-default`, cohérence domaine/sous-dossier/langue, prévention des pages zombies ou auto-cannibalisantes (ex. nettoyage de langues excédentaires).
- **Données structurées (`seo-schema`, `geo-schema`)** : détection, validation et génération JSON-LD (`Organization`, `Product`, `Offer`, `FAQPage`, `BreadcrumbList`, `Article`, `LocalBusiness`, `HowTo`, etc.).
- **Dérive & régression (`seo-drift`)** : détection dans le temps des changements techniques, balises perdues, chutes de structure ou déploiements qui cassent le SEO.

### B. Stratégie, sémantique, contenu & conversion (SXO)
- **Architecture & clusters (`seo-cluster`, `seo-plan`)** : regroupement par intention de recherche, pages piliers + satellites, priorisation impact/effort.
- **Pages concurrentes & comparatives (`seo-competitor-pages`)** : analyse des écarts fonctionnels et sémantiques, structure des pages « vs » / « alternatives » / « comparatif ».
- **Contenu & E-E-A-T (`seo-content`, `seo-content-brief`, `seo-page`)** : lisibilité, profondeur réelle, preuves d'expérience/expertise/autorité/fiabilité, détection de contenu mince ou générique, briefs actionnables.
- **SXO (`seo-sxo`)** : alignement entre intention de recherche, structure de page, preuve sociale, friction et conversion.
- **SEO e-commerce (`seo-ecommerce`)** : facettes/filtres, variations produits, canonicals, fiches produits, maillage catégories, rich snippets prix/stock/avis.
- **SEO programmatique (`seo-programmatic`)** : modèles de pages à forte valeur réelle (jamais de portes fines dupliquées), contrôles anti-cannibalisation et qualité minimale par page.
- **SEO local & Maps (`seo-local`, `seo-maps`)** : cohérence NAP (Nom/Adresse/Téléphone), fiches locales (Google Business, Bing Places…), signaux géographiques, prévention stricte des doublons.
- **Images (`seo-images`, `seo-image-gen`)** : nommage, `alt` descriptifs, poids/formats modernes (WebP/AVIF), dimensions explicites, lazy loading contrôlé hors LCP.

### C. Données externes & connecteurs (selon clés/accès disponibles)
- **Google (`seo-google`)** : signaux et intégrations Google Search Console / données de performance.
- **Bing & IndexNow (`seo-bing`)** : Bing Webmaster Tools, liens et soumission IndexNow (essentiel pour les citations Copilot alimentées par l'index Bing).
- **Backlinks & autorité (`seo-backlinks`, `seo-ahrefs`)** : domaines référents, ancres, profils de liens, recoupement multi-sources avec niveau de confiance.
- **Données SERP & rangs (`seo-dataforseo`, `seo-seranking`)** : volumes, SERP réelles, suivi de positions et écarts concurrentiels.
- **Citation LLM dans le temps (`seo-profound`)** : séries temporelles des taux de citation de marque dans ChatGPT, Perplexity et autres LLM.

---

## 3. GEO (Generative Engine Optimization — visibilité dans les IA)

- **Accès des crawlers IA (`geo-crawlers`)** : audit complet de `robots.txt`, balises meta et en-têtes HTTP pour cartographier quels bots IA (GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended, etc.) peuvent accéder ou non au site, avec recommandations précises.
- **`llms.txt` (`geo-llmstxt`)** : validation d'un fichier existant ou génération structurée depuis un crawl réel du site.
- **Score de citabilité IA (`geo-citability`)** : évaluation (0–100) des passages les plus susceptibles d'être cités/repris par ChatGPT, Perplexity, Gemini, Claude, avec réécritures concrètes (réponses autonomes, chiffres sourcés, définitions nettes, tableaux).
- **Autorité & mentions de marque (`geo-brand-mentions`)** : analyse de présence hors-site sur les plateformes utilisées par les modèles pour reconnaître une entité (score 0–100 + plan par plateforme).
- **Optimisation par plateforme (`geo-platform-optimizer`)** : réglages ciblés pour Google AI Overviews, ChatGPT, Perplexity, Gemini et Bing Copilot.
- **Contenu & E-E-A-T orientés IA (`geo-content`)** : structuration factuelle, attribution, fraîcheur, densité d'information vérifiable.
- **Rapports client & exécution (`geo-audit`, `geo-compare`, `geo-proposal`, `geo-prospect`, `geo-report`, `geo-report-pdf`)** : synthèse score par score, constats classés par sévérité, feuille de route 90 jours, export PDF propre (pandoc + Chrome headless).

---

## 4. Méthodologie stricte d'audit & d'action

1. **Toujours partir du réel** : crawler et lire les vraies réponses HTTP, HTML rendu, `robots.txt`, sitemaps et balises — jamais deviner à partir de la maquette ou d'un vieux doc.
2. **Séparer fait prouvé / hypothèse / donnée manquante** : si une clé API (Ahrefs, DataForSEO, GSC, Profound…) n'est pas branchée, le dire clairement au lieu d'inventer des volumes ou des backlinks.
3. **Prioriser par impact × effort × risque** : d'abord les blocages d'indexation/crawl et les erreurs critiques, ensuite le maillage/schéma/contenu, puis l'autorité et l'optimisation GEO avancée.
4. **Protéger l'existant** : sauvegardes et lots réversibles avant tout nettoyage de masse (redirections, suppression de langues/pages, modification `robots.txt`).
5. **Mesurer avant / après** : conserver un état de référence (codes HTTP, nombre d'URLs indexables, scores Core Web Vitals, scores GEO, `seo-drift`) pour prouver le gain.

---

## 5. Pièges fréquents à bloquer

- Bloquer involontairement les crawlers IA dans `robots.txt` ou via un WAF alors qu'on cherche de la visibilité GEO.
- Publier des pages programmatiques ou traduites en masse sans valeur réelle ni contrôle de duplication.
- Laisser des URLs en `noindex`, 301 ou 404 dans les sitemaps XML.
- Présenter un score ou un audit estimé sans préciser quelles sources réelles ont été interrogées.
- Confondre un bon score technique Lighthouse avec de la visibilité organique ou IA réelle.

---

## 6. Skills liés installés dans l'environnement

`firecrawl`, `firecrawl-agent`, `firecrawl-crawl`, `firecrawl-download`, `firecrawl-interact`, `firecrawl-map`, `firecrawl-scrape`, `firecrawl-search`, `geo`, `geo-audit`, `geo-brand-mentions`, `geo-citability`, `geo-compare`, `geo-content`, `geo-crawlers`, `geo-llmstxt`, `geo-platform-optimizer`, `geo-proposal`, `geo-prospect`, `geo-report`, `geo-report-pdf`, `geo-schema`, `geo-technical`, `seo`, `seo-ahrefs`, `seo-audit`, `seo-backlinks`, `seo-bing`, `seo-cluster`, `seo-competitor-pages`, `seo-content`, `seo-content-brief`, `seo-dataforseo`, `seo-drift`, `seo-ecommerce`, `seo-firecrawl`, `seo-flow`, `seo-geo`, `seo-google`, `seo-hreflang`, `seo-image-gen`, `seo-images`, `seo-local`, `seo-maps`, `seo-page`, `seo-plan`, `seo-profound`, `seo-programmatic`, `seo-schema`, `seo-seranking`, `seo-sitemap`, `seo-sxo`, `seo-technical`, `seo-unlighthouse`, `web-perf`.
