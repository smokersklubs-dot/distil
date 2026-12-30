# Contrôler une campagne DISTIL

## Pré-test des 28 compétences

Le plan fixe 13 fiches historiques, quatre fiches Gemini et onze fiches professionnelles. Le registre peut accueillir d’autres fiches. Le pré-test exige toujours les mêmes 95 situations, répétées trois fois avec et sans fiche. Une campagne donne donc 570 décisions à contrôler. Les réponses sans fiche servent de comparaison. Une erreur de modèle ou de format bloque le passage, y compris sur cette comparaison.

Les V9 et V10 utilisent Qwen3 14B. La V9 demande une décision provisoire puis le choix du libellé. La V10 reprend le protocole de décision directe de la V7 et précise deux procédures. L'agent doit distinguer droits demandés et droits accordés. L'interface attend un acte de confirmation distinct de l'ouverture de la boîte de dialogue.

Pour chaque version, conserver hors dépôt les 14 ZIP de GitHub Actions et le manifeste de l'API GitHub listant les artefacts du run. Utiliser un dossier distinct par campagne. Exemple de relecture V10 depuis la racine du dépôt avec les archives déjà téléchargées.

```bash
PYTHONPATH=. python3 scripts/verify_campaign_archives.py /tmp/distil-v10-zips /tmp/v10-manifest.json \
  --run-id 52507603857 --version 10 --commit 48d4ae81d4d28e3531fe2022b97f22b13987b350 \
  --out /tmp/controle-v10.json
```

Le programme contrôle la provenance déclarée, les empreintes des ZIP, les deux noms attendus par lot, les paramètres d'inférence, les empreintes des procédures et des cas, puis recalcule les décisions à partir des empreintes des choix. Il écrit le constat complet même si le seuil est manqué. Pour une campagne incomplète ou incohérente, il s'arrête sans produire de résultat agrégé. Une empreinte confirme l'intégrité de la donnée comparée. L'origine de l'inférence se contrôle également dans les journaux du run GitHub.

## Recette des livrables

Avant tout démarrage, le workflow vérifie le succès du run source sur la branche et le commit prévus. Il recalcule les 84 références structurées et vérifie les 28 rapports. Un même modèle sert pour le pré-test et la recette. Le moteur génère une réponse par situation, à partir de la fiche, des données fictives et d'un schéma de structure. Le corrigé reste séparé. Les réponses sont traitées comme des données. Les exécutants locaux utilisent des opérations prédéfinies.

Les sept lots doivent fournir chacun 12 reçus dans l'ordre attendu, avec leur journal. Pour chaque succès, le vérificateur exige les contrôles nommés du métier et les fichiers attendus. Il recalcule leurs empreintes, relit les sorties publiables, contrôle les CSV et rejoue l'audit HTTP local. Les six réponses rédactionnelles libres restent sur le runner temporaire. Leurs champs structurés sont contrôlables par empreinte. Une relecture humaine du texte suppose un nouvel essai confidentiel qui permette de le conserver.

La recette couvre entre autres des transactions SQLite, des restaurations après erreur, des corrections de configuration réversibles, des interactions Chromium et des médias d'essai produits localement. Les environnements Coolify et WordPress réels, la reconnaissance vocale, les appareils physiques, la qualité éditoriale et artistique et les avis humains restent des contrôles distincts. Aucune validation humaine n'est déduite des essais automatiques. Les essais ne provoquent aucun envoi commercial, aucune bascule, ni aucune modification en production.

## Seconde campagne métier

Le premier passage répartissait les 84 essais en sept lots. Le second conserve les mêmes entrées, références, schémas et critères, avec quatorze lots de six essais. Le client local attend au maximum 300 secondes par génération, exige un arrêt normal et enregistre la durée ainsi que le nombre de jetons. La température vaut zéro. Une tentative échouée reste un échec. Les précisions de méthode sont communes à toutes les variantes du même métier. Elles ne lisent ni les réponses attendues ni le numéro de l'essai. La vérification rétrospective du premier passage utilise sa référence de lancement d'origine, sans champ business_revision.

## Résultats vérifiés des pré-tests

| Campagne Qwen3 14B | Compétences | Sans fiche | Avec fiche | Erreurs de modèle ou de sortie |
| --- | ---: | ---: | ---: | ---: |
| [V9](https://github.com/smokersklubs-dot/distil/actions/runs/52502824374) | 25/28 | 243/285 | 273/285 | 10 |
| [V10](https://github.com/smokersklubs-dot/distil/actions/runs/52507603857) | 28/28 | 271/285 | 285/285 | 0 |

La V9 échoue sur Agents IA (11/12), Produit QA (7/12) et UI/UX (6/12). En V10, les trois passent séparément à 12/12. Seule la V10 fournit les rapports utilisés pour les campagnes métier. Les fichiers de preuve des deux versions conservent les erreurs.

Les [six contrôles d'infrastructure et les quatorze tests complémentaires](https://github.com/smokersklubs-dot/distil/actions/runs/52507854295) ont tous réussi. Le [premier passage métier](https://github.com/smokersklubs-dot/distil/actions/runs/52510903512) a terminé 61 inférences sur 84 demandes. On compte 42 réussites bornées, 19 autres échecs et 23 délais dépassés. Une erreur de délai est comptée comme échec.

## Troisième campagne métier

À partir des échecs déjà constatés sur les 13 premiers lots de la seconde campagne, certains domaines passent par une relecture systématique. Le premier appel reçoit la procédure et le cas. Le second appel relit le brouillon avec les données et le contrat, sans accéder au résultat attendu, aux contrôles ni au score du brouillon. Il a lieu pour toutes les variantes des domaines concernés, même si le premier résultat semble correct. Seul le résultat de la relecture fait foi. Les deux appels doivent se terminer normalement. Les rapports conservent leurs compteurs et les empreintes des brouillons.

Les 84 cas restent indépendants et sont tous relancés. Un échec du premier ou du second appel bloque le cas concerné. Les contrôles de droits précèdent toute application d'un plan d'import de tarifs. L'installation des outils multimédias est limitée aux lots qui doivent effectivement produire un fichier audio, image ou vidéo.

## Quatrième campagne métier

Les brouillons des domaines en relecture passent par des contrôles de cohérence avant le second appel à Qwen. Ceux-ci signalent par exemple une égalité comptable non vérifiée, une procédure de restauration sans création préalable ou une correction locale oubliée. Ils reçoivent uniquement les données d'entrée et le brouillon. Ils ne remplissent aucune cellule et ne voient ni les réponses attendues ni le résultat de la notation. Chaque réponse finale est toujours rédigée par Qwen puis soumise aux contrôles de la première campagne et aux vérifications de provenance.

Pour les nouveaux rapports, les champs imbriqués en écart sont identifiables après la notation. Les noms inconnus et les contenus libres ne sont jamais repris dans le diagnostic.

## Cinquième campagne métier

La comparaison des empreintes a identifié des régressions introduites après le premier appel. Cette version sépare donc la vérification d'un brouillon et sa réécriture. Une réécriture des textes monolingues, des diagnostics SEO et des choix de consentement est demandée uniquement si le contrôle local préalable signale une incohérence. Les textes bilingues restent relus systématiquement. Le modèle reçoit le détail de la devise dont l'équation est incohérente sans recevoir le taux attendu.

Ces décisions sont prises avant la comparaison au corrigé, à partir du cas courant et de la réponse venant d'être générée. Un contrôle préalable peut manquer une erreur. La notation finale reste alors en échec. Aucun résultat n'est repris d'une exécution précédente. Toutes les situations partent d'une nouvelle inférence et tous les fichiers exigés sont revérifiés. L'action retain ou rewrite est consignée pour chaque situation des domaines soumis à la relecture.
