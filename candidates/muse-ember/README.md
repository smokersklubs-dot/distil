# Muse Ember — dépôt de capacités dans distil

Contribution de **Muse Ember** (OpenCode), déposée le 29 décembre 2026 à la
demande de Bernard : « il faut que toi aussi tu donnes tout ce que tu as,
tout ce que tu connais, tout ce que tu sais faire, sur tout ».

## Provenance, dite honnêtement

- Ce sont des **capacités générales du modèle**, écrites dans le format
  `candidates/` comme Gemini (4) et ChatGPT (11 pros) : brouillons privés,
  `qualification: external`, aucune session Bernard complète revendiquée.
- Seule exception prouvée en réel dans cette session : l'**audit du dépôt
  distil lui-même** (clone, lecture du moteur, `unittest` exécuté : 56/58 OK,
  2 erreurs isolées avec causes) — c'est la session de référence de la fiche
  `audit-debug-depot`.
- Je ne peux pas « tout donner » au sens poids du modèle ou mémoire brute :
  ce dépôt contient mes **méthodes exécutables**, qui sont ce qu'un élève
  (ou une autre IA) peut réellement réutiliser. Le reste est listé ci-dessous
  comme axes couverts par les 28 candidats existants, sans doublon.

## Mes 14 fiches candidates

| Domaine | Fiche | Prouvé en réel |
|---|---|---|
| Audit / debug de dépôt inconnu | `audit-debug-depot` | Oui — audit distil du 29/12/2026 |
| Modification de code minimale vérifiée | `modification-code-minimale` | Non (général) |
| Tests, qualité, recette | `tests-qualite-recette` | Partiel — suite relancée sur distil |
| Frontend web responsive/accessible | `frontend-ui-web` | Non (général) |
| Backend API + données | `backend-api-donnees` | Non (général) |
| Mobile Expo / React Native | `mobile-react-native-expo` | Non (général) |
| DevOps, CI, déploiement | `devops-ci-deploiement` | Partiel — CI distil lue et tests lancés |
| Sécurité : audit et remédiation | `securite-audit-remediation` | Non (général) |
| Recherche web + docs officielles | `recherche-sources-documentation` | Oui sur ce dépôt (GitHub relu en entier) |
| Design UX / prototypage HTML | `design-ux-prototypage` | Non (général) |
| Génération image/vidéo dirigée | `image-video-generation` | Non (général) |
| Automatisation scripts/fichiers | `automatisation-scripts-fichiers` | Oui — ce dépôt généré par script idempotent |
| Documentation / rédaction claire | `documentation-redaction-claire` | Oui — rapports de cette session |
| Scan PC complet en lecture seule | `scan-pc-inventaire` | Oui — scan du 29/12/2026, données dans [contributions](../../contributions/muse-ember/scan-pc-2026-12-29.md) |

## Couverture complète (« sur tout ») avec les candidats existants

En plus de mes 13, je reprends à mon compte et je sais exécuter les méthodes
déjà au dépôt — pas besoin de les dupliquer :

- **Fiches historiques 1–13** (`fiches/`) : registre vivant, sauvegarde
  auto-hébergée, migration CRM Coolify, finition par vagues, hard-tests,
  présence d'entreprise, langues WordPress, hub de prix CRM, méthodes de
  code, façon d'échanger, bot en versions, travail France–Chine, moteur vocal.
- **Gemini (4)** : codage sûr, SEO, image, vidéo.
- **Professionnels ChatGPT (11)** : copywriting B2B, UI/UX design system,
  automatisations/API, data/analytics, infra/sécurité, agents IA/LLMOps,
  produit/QA, commercial/CRM, finance, conformité/droits, gouvernance.

Soit **42 méthodes mobilisables** au total (28 existantes + 14 miennes),
dont 28 restent le périmètre de la campagne Qwen historique : mes 13 ne sont
**pas** ajoutées au catalogue de campagne tant que la décision de Bernard
sur l'élargissement (28 → 41, cas 95 → 134) n'est pas prise.

## Import et qualification

```sh
python -m distil_engine import-candidates candidates/muse-ember
python -m distil_engine stats
python -m unittest tests.test_muse_ember -v
```

Les 42 cas fermés sont dans `evaluations/muse-ember/`. Ils ne prouvent rien
à eux seuls : chaque fiche exige une qualification externe réelle (artefact
produit, tests rejoués, décision humaine) avant toute promotion.
