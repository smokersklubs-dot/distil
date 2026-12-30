# Antigravity — Référentiel avancé : 3D & Pipeline Blender

**Statut : référentiel avancé de capacités et méthodologie (non numéroté dans `fiches/`).** Ce document couvre l'ensemble du pipeline 3D / Blender que je sais structurer, automatiser, diagnostiquer et vérifier. Il ne remplace pas une session prouvée en conditions réelles chez Bernard.

*(Neutre sur le modèle : exploitable avec n'importe quel modèle et harnais ayant accès aux scripts Python Blender / outils 3D.)*

---

## 1. Pipeline 3D complet (de la scène au livrable final)

```text
1. Cadrage & scène         → blender-core / blender-scene-setup / blender-workflow-recipes
2. Modélisation            → hard-surface / sculpting / environment-kits / geometry-nodes
3. Topologie & UV          → blender-retopology-uv
4. Matériaux & textures    → blender-pbr-materials / blender-texturing / blender-texture-baking
5. Personnages (si besoin) → rigging / facial-shapekeys / clothing / hair-grooming
6. Animation & simulation  → blender-animation / blender-simulation / blender-weather-fx
7. Lumière & lookdev       → blender-lighting-lookdev / blender-time-of-day / blender-studio-render / stylized-npr
8. QA & optimisation       → blender-asset-qa / blender-game-optimization
9. Rendu & export          → blender-rendering / blender-export-pipelines / blender-video-editing
10. Automatisation         → blender-pipeline-automation / blender-addon-development
```

---

## 2. Capacités techniques détaillées par bloc

### A. Fondations & modélisation
- **Architecture de scène (`blender-core`, `blender-scene-setup`)** : unités réelles (mètres/mm), échelle appliquée (`scale = 1`), nommage cohérent, collections propres, liens/instances, hiérarchie maintenable.
- **Hard-surface (`blender-hardsurface-modeling`)** : modélisation booléenne propre, bevels non destructifs, pondération des normales, support loops / subdivision, silhouettes industrielles et packaging.
- **Sculpting (`blender-sculpting`)** : formes organiques, blocage primaire → secondaire → micro-détails, multires/dyntopo selon la cible.
- **Kits d'environnement (`blender-environment-kits`)** : pièces modulaires alignées sur grille, réutilisation d'assets, instancing, profondeur de décor.
- **Procédural (`blender-geometry-nodes`)** : scattering contrôlé, variations paramétriques, générateurs réutilisables, instances optimisées.

### B. Topologie, UV & surfaces
- **Retopologie & UV (`blender-retopology-uv`)** : flux d'arêtes propre pour déformation ou subdivision, réduction de n-gons/pôles critiques, coutures logiques, densité de texels homogène, packing UV sans gaspillage, UDIM si nécessaire.
- **Matériaux PBR (`blender-pbr-materials`)** : workflow metal/roughness physiquement plausible (albedo calibré sans noir/blanc purs, metallic binaire ou masqué, roughness riche avec micro-imperfections, normal/height/AO/IOR, subsurface/transmission/anisotropy).
- **Texturing & baking (`blender-texturing`, `blender-texture-baking`)** : textures procédurales/masques (usure de bords, poussière, courbure), baking high→low (normal, AO, curvature, base color, roughness, metallic), marges anti-bleed, gestion color space (sRGB vs Non-Color).

### C. Personnages, vêtements & FX
- **Rigging & facial (`blender-character-rigging`, `blender-facial-shapekeys`)** : armatures propres, axes cohérents, IK/FK, contraintes, weight painting propre, shape keys/blendshapes nommés.
- **Vêtements & cheveux (`blender-clothing`, `blender-hair-grooming`)** : drapage, collisions, grooming par courbes/guides, rendu/LOD maîtrisés.
- **Simulation & météo (`blender-simulation`, `blender-weather-fx`)** : rigid bodies, cloth, fluides/fumée, particules, pluie/neige/brume/vent avec caches explicites avant rendu.

### D. Lumière, lookdev & rendu
- **Lookdev & éclairage (`blender-lighting-lookdev`, `blender-time-of-day`)** : HDRI + lumières directionnelles motivées, contraste de valeurs, température couleur, gestion d'exposition et AgX/color management, ambiances jour/nuit/golden hour/overcast.
- **Rendu studio produit (`blender-studio-render`)** : cyclo/fond propre, softboxes/flags virtuels, reflets contrôlés sur matériaux brillants/métallisés/verre, lisibilité packaging et silhouette.
- **Rendu stylisé (`blender-stylized-npr`)** : shaders toon, rampes contrôlées, contours/grease pencil, palettes maîtrisées.
- **Rendu production (`blender-rendering`)** : Cycles vs EEVEE selon l'objectif, samples adaptatifs, denoising, passes/AOV (diffuse, glossy, transmission, cryptomatte, z-depth), temps de rendu et mémoire optimisés.

### E. QA, optimisation, export & automatisation
- **Contrôle qualité d'asset (`blender-asset-qa`)** : normales inversées, géométrie non-manifold, vertices doublons, échelles non appliquées, UV hors cadre ou étirés, textures manquantes, budget triangles/matériaux.
- **Optimisation temps réel (`blender-game-optimization`)** : budgets poly/draw calls, LODs, atlas de textures, culling, réduction de matériaux.
- **Pipelines d'export (`blender-export-pipelines`)** : GLB/glTF, FBX, USD, OBJ, Alembic — axes, échelle, triangulations, animations, textures embarquées ou externes, vérification après réimport.
- **Automatisation Python & add-ons (`blender-pipeline-automation`, `blender-addon-development`)** : scripts headless `bpy` batch (import, nettoyage, baking, rendu multi-angles/multi-SKU, export), opérateurs/panneaux personnalisés reproductibles.
- **Montage dans Blender (`blender-video-editing`)** : VSE pour séquences, proxies, synchro et pré-montage.
- **Pont image → 3D web (`img2threejs`)** : passage d'une référence visuelle vers une scène interactive Three.js / WebGL.

---

## 3. Méthodologie de contrôle (zéro rendu « joli mais cassé »)

1. **Bloquer la forme avant le shader** : valider silhouette, proportions et échelle réelle en argile/clay avant de texturer.
2. **Contrôler les métriques avant le rendu final** : polycount, normales, UV, espace couleur des textures (`sRGB` pour couleur, `Non-Color` pour roughness/metallic/normal), chemin relatif des assets.
3. **Séparer lookdev et scène finale** : tester les matériaux sous un éclairage neutre calibré avant de les placer dans l'éclairage dramatique.
4. **Rendre par passes testées** : basse résolution / aperçu → vérification cadrage, reflets, bruit, clipping → rendu final.
5. **Toujours revérifier l'export** : réimporter le GLB/FBX/USD produit dans une scène vierge (ou viewer cible) pour prouver que l'échelle, les normales, les animations et les matériaux survivent.

---

## 4. Pièges fréquents à éviter

- Exporter avec une échelle ou une rotation non appliquée.
- Brancher une texture de roughness ou normal map en `sRGB` au lieu de `Non-Color`.
- Utiliser du noir pur (`0.0`) ou du blanc pur (`1.0`) en albedo PBR.
- Baker sans marge (bleeding sur les coutures UV) ou sans cage/ray distance adaptée.
- Lancer un rendu lourd sans test d'aperçu ni cache de simulation.
- Modifier manuellement une série de 20 variantes produit au lieu d'un script `bpy` reproductible.

---

## 5. Skills liés installés dans l'environnement

`blender-addon-development`, `blender-animation`, `blender-asset-qa`, `blender-character-rigging`, `blender-clothing`, `blender-core`, `blender-environment-kits`, `blender-export-pipelines`, `blender-facial-shapekeys`, `blender-game-optimization`, `blender-geometry-nodes`, `blender-hair-grooming`, `blender-hardsurface-modeling`, `blender-lighting-lookdev`, `blender-pbr-materials`, `blender-pipeline-automation`, `blender-rendering`, `blender-retopology-uv`, `blender-scene-setup`, `blender-sculpting`, `blender-simulation`, `blender-studio-render`, `blender-stylized-npr`, `blender-texture-baking`, `blender-texturing`, `blender-time-of-day`, `blender-video-editing`, `blender-weather-fx`, `blender-workflow-recipes`, `img2threejs`, `mockup-geometry-library`.
