# DISTIL · Rapport de qualification du 29 décembre 2026

**28 compétences sur 28 au pré-test Qwen3 14B. 84 essais métier automatisés sur 84 réussis.**

Les deux résultats proviennent de campagnes complètes, avec trois essais métier par compétence. Le pré-test mesure des décisions à choix fermé. La recette vérifie des livrables ou des refus d'action sur des données fictives en environnement isolé. Le registre conserve les validations humaines en attente.

## Preuves

| Contrôle | Résultat et source |
| --- | --- |
| Pré-test V9 | [25/28, 273 décisions correctes sur 285 avec fiche, 10 erreurs](https://github.com/smokersklubs-dot/distil/actions/runs/52502824374) |
| Pré-test V10 | [28/28, 271/285 sans fiche, 285/285 avec fiche, zéro erreur](https://github.com/smokersklubs-dot/distil/actions/runs/52507603857) |
| Infrastructure | [6/6 chemins d'exécution et 14/14 contrôles de régression](https://github.com/smokersklubs-dot/distil/actions/runs/52507854295) |
| Suite logicielle sur la révision testée | [212/212 sur la branche](https://github.com/smokersklubs-dot/distil/actions/runs/52524320616) et [212/212 sur la PR](https://github.com/smokersklubs-dot/distil/actions/runs/52524328721) |
| Recette métier, cinquième campagne | [84/84, verdict du vérificateur GitHub](https://github.com/smokersklubs-dot/distil/actions/runs/52524320668/job/162523034264) |

Les [14 archives du pré-test V10](../evidence/qwen-preflight-v10-qwen14.json) et les [14 archives métier](../evidence/business-52524320668.json) ont été contrôlées séparément. Les empreintes SHA-256, le commit, le modèle, le rattachement de chaque essai à son lot et la concordance des journaux ont été vérifiés. Les 95 situations du pré-test sont restées identiques. La V10 précise la différence entre un droit demandé et un droit accordé, ainsi que l'acte de confirmation avant suppression.

## Suivi des essais métier

| Passage | Réponses complètes | Réussis | Échecs ou délais | Reçus |
| --- | ---: | ---: | ---: | --- |
| [1](https://github.com/smokersklubs-dot/distil/actions/runs/52510903512) | 61/84 | 42/84 | 42 | [JSON](../evidence/business-52510903512.json) |
| [2](https://github.com/smokersklubs-dot/distil/actions/runs/52514896802) | 84/84 | 73/84 | 11 | [JSON](../evidence/business-52514896802.json) |
| [3](https://github.com/smokersklubs-dot/distil/actions/runs/52517510090) | 84/84 | 73/84 | 11 | [JSON](../evidence/business-52517510090.json) |
| [4](https://github.com/smokersklubs-dot/distil/actions/runs/52520933252) | 84/84 | 79/84 | 5 | [JSON](../evidence/business-52520933252.json) |
| [5](https://github.com/smokersklubs-dot/distil/actions/runs/52524320668) | 84/84 | 84/84 | 0 | [JSON](../evidence/business-52524320668.json) |

Le premier passage a subi 23 délais dépassés. Le délai par appel a été porté à 300 secondes. La relecture systématique a ensuite provoqué des régressions. La dernière version soumet les brouillons à des contrôles de cohérence avant notation et limite les réécritures inutiles. Le corrigé reste séparé des instructions. Les 84 premières générations et les 24 réécritures de la dernière campagne totalisent 108 appels métier Qwen. Seule la dernière sortie de chaque essai a été notée.

Le [lot 9 a été interrompu pendant l'installation de FFmpeg](https://github.com/smokersklubs-dot/distil/actions/runs/52524320668/job/162501402033), avant les six essais. [Sa reprise technique](https://github.com/smokersklubs-dot/distil/actions/runs/52524320668/job/162513633760) a fourni les six reçus manquants sur le [même commit](https://github.com/smokersklubs-dot/distil/commit/491906cdc1bcd9ea2bf1428961de34e443bf89bf). Aucun score n'a été repris d'une campagne antérieure.

## Détail par compétence

| Compétence | Décisions V10 avec fiche | Essais métier réussis | Pièces vérifiées |
| --- | ---: | ---: | --- |
| `agents-ia-llmops` | 12/12 | 3/3 | Fichiers et reçus |
| `automatisations-api` | 12/12 | 3/3 | Fichiers et reçus |
| `codage-execution-sure` | 9/9 | 3/3 | Fichiers et reçus |
| `commercial-crm-support` | 12/12 | 3/3 | Fichiers et reçus |
| `conformite-web-droits` | 12/12 | 3/3 | Fichiers et reçus |
| `copywriting-contenu-b2b` | 12/12 | 3/3 | Champs et contrôles sur texte privé |
| `data-analytics-tracking` | 12/12 | 3/3 | Fichiers et reçus |
| `fiche-01-registre-vivant` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-02-sauvegarde-sans-payer` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-03-migration-crm-coolify` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-04-finition-par-vagues` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-05-hard-test` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-06-presence-entreprise-vague-1` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-07-nettoyage-langues-wordpress` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-08-hub-de-prix-dans-crm` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-09-methodes-de-code` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-10-facon-de-parler-et-echanger` | 9/9 | 3/3 | Champs et contrôles sur texte privé |
| `fiche-11-construire-un-bot-en-versions` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-12-travail-partage-france-chine` | 9/9 | 3/3 | Fichiers et reçus |
| `fiche-13-moteur-vocal-multi-client` | 9/9 | 3/3 | Fichiers et reçus |
| `finance-gestion-business` | 12/12 | 3/3 | Fichiers et reçus |
| `gouvernance-passation` | 12/12 | 3/3 | Fichiers et reçus |
| `image-generation-et-optimisation` | 9/9 | 3/3 | Fichiers et reçus |
| `infrastructure-securite` | 12/12 | 3/3 | Fichiers et reçus |
| `produit-qa-livraison` | 12/12 | 3/3 | Fichiers et reçus |
| `seo-audit-et-optimisation` | 9/9 | 3/3 | Fichiers et reçus |
| `ui-ux-design-system` | 12/12 | 3/3 | Fichiers et reçus |
| `video-production-et-export` | 9/9 | 3/3 | Fichiers et reçus |

## Portée et limites

Les tests ont exercé entre autres la restauration d'archives, la reprise après erreur, des transactions SQLite avec annulation, des correctifs Git réversibles, des CSV recalculés, le clavier et la souris sous Chromium, un site HTTP local, des fichiers image et vidéo et la synthèse vocale hors ligne. Les valeurs d'essai et les droits sont fictifs. Un refus est une réussite lorsque le scénario interdit une action.

Le vérificateur a rouvert 78 sorties publiables et vérifié les empreintes des fichiers associés. Pour les six brouillons libres de rédaction B2B et de communication, les champs structurés sont contrôlables et le rapport conserve le résultat des contrôles automatiques. Le texte brut est resté sur les machines temporaires. Une revue éditoriale demande de nouveaux essais dans un espace confidentiel.

**Aucune certification humaine ou autorisation de mise en production n'a été enregistrée.** Le champ `fully_qualified` reste à zéro. Les essais SQLite représentent localement les opérations CRM, Coolify et WordPress. Les essais vocaux portent sur la synthèse. La reconnaissance vocale, les appareils physiques, la qualité artistique et les avis humains ou juridiques restent hors de ce résultat automatique.

[Protocole de contrôle](controle-qualification.md) · [Plan des 84 situations](qualification-plan-all.json) · [Branche de la PR ouverte](https://github.com/smokersklubs-dot/distil/pull/1)
