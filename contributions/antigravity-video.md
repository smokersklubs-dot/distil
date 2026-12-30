# Antigravity — Référentiel avancé : Vidéo, Motion & Hypermotion

**Statut : référentiel avancé de capacités et méthodologie (non numéroté dans `fiches/`).** Ce document détaille ce que je sais concevoir, diriger, compiler, monter et contrôler en vidéo et motion design. Il ne remplace pas une session prouvée en conditions réelles chez Bernard.

*(Neutre sur le modèle : exploitable avec n'importe quel modèle et harnais fournissant les outils équivalents.)*

---

## 1. Architecture de production (de l'idée au master)

```text
1. Analyse & références   → motion-dna-extractor / mylar-motion-reference-scanner
2. Concept & originalité  → hypermotion-concept-director / motion-originality-director
3. Pré-prod & storyboard  → storyboard-director / camera-grammar / lens-language / lighting
4. Keyframes & identité   → keyframe-pipeline-director / cinematic-frame-composer / model-router
5. Compilation prompts    → flow-motion-prompt-compiler (shot list, timeline, négatifs)
6. Génération / code      → vidéo IA (Google Flow, Higgsfield) OU code (Hyperframes, FFmpeg)
7. Montage & rythme       → commercial-editing-director / editing-rhythm-director / transition-director
8. QC image par image     → product-identity-qc / automated-visual-critic
9. Master & validation    → final-commercial-director / validation humaine
```

---

## 2. Les 6 couches de l'hypermotion (produit & publicité)

Un plan produit à forte énergie n'est jamais « un objet qui tourne avec des particules ». Je structure la direction autour de couches indépendantes :

1. **Produit verrouillé (Product Lock)** : géométrie, proportions, typographie et artwork imprimé **strictement intouchables** (surtout pour sachets Mylar / packaging).
2. **Mouvement physique du produit** (`bag-motion-choreographer`) : lévitation, chute contrôlée, rotation axiale, culbute, chorégraphie de gamme, inertie crédible — jamais de morphing.
3. **Caméra & focale** (`camera-grammar-director`, `camera-director`, `lens-language-director`) : choix narratif explicite dans une bibliothèque de mécaniques de plan ; focale précise (ex. 24mm, 35mm, 50mm, 85mm macro) au lieu de formulations vagues type *« cinematic lens »*.
4. **Décor & monde qui portent le spectacle** (`environment-director`, `environment-world-director`) : échelle, profondeur, couches avant-plan/milieu/fond, parallaxe, atmosphère — c'est le monde qui absorbe l'énergie, pas la déformation du packaging.
5. **Lumière & matière** (`lighting-choreography-director`, `lighting-cinematographer`, `material-cinematographer-director`) : key/fill/rim, balayages spéculaires, caustiques, interaction lumière ↔ film métallisé/mat/soft-touch/transparent sélectif.
6. **FX & interaction physique** (`vfx-world-interaction-director`, `physics-fx-director`) : fumée, liquides, débris, énergie, particules qui interagissent avec le **monde**, sans jamais mordre ni altérer le produit imprimé.

---

## 3. Montage, rythme, transitions & audio

- **Rythme non uniforme** (`editing-rhythm-director`, `commercial-editing-director`) : éviter la cadence métronomique plate ; alterner tensions, micro-pauses, impacts, accélérations et respirations.
- **Raccords intentionnels** (`transition-director`) : match cut géométrique ou de mouvement, whip pan, portail/masque, effondrement ou bascule de décor, coupe sur l'action.
- **Montage structuré & réversible** (`montage-video-reference`, `ffmpeg-skill`) : découpage, assemblage multi-pistes (vidéo, voix, musique, SFX), projet éditable conservé, normalisation audio, exports calibrés par format (16:9, 9:16, 1:1, 4:5).
- **Vidéo programmée / HTML-to-video** (`hyperframes` : `core`, `animation`, `audio`, `keyframes`, `creative`, `cli`, `registry`, `studio`) : animations déterministes pilotées en code, courbes d'easing, keyframes exacts, synchronisation audio/timeline.
- **Formats marketing & faceless** (`higgsfield-video-explainer`, `higgsfield-faceless-video`, `higgsfield-product-photoshoot`, `higgsfield-youtube-thumbnail`, `general-video`, `slack-gif-creator`).

---

## 4. Pipeline de prompts & routage modèles

- **Routage par tâche** (`model-router`) : adapter la syntaxe, les rôles et le poids des références au générateur cible (image fixe, image→vidéo, retouche ciblée, extension de plan).
- **Compilation complète Google Flow** (`flow-motion-prompt-compiler`, `nano-banana-flow-image-director`) :
  - shot list numérotée avec durées exactes,
  - keyframes validés avant animation,
  - prompt natif par plan (sujet verrouillé + mouvement + caméra + focale + lumière + environnement + FX),
  - contraintes négatives explicites (aucun texte parasite, aucune déformation logo/artwork, aucun morphing, aucune main/reflet aberrants).
- **Anti-copie & originalité** (`motion-originality-director`) : vérifier qu'un concept inspiré de références change réellement de structure, de chorégraphie et de signature visuelle.

---

## 5. Contrôle qualité (portes de rejet dures)

- **Identité produit (`product-identity-qc`)** : contrôle **image par image** (début, milieu, fin, pics de mouvement) pour détecter tout glissement d'artwork, de couleur, de logo, de forme ou de typo imprimée.
- **Critique visuelle (`automated-visual-critic`)** : sortie structurée, portes de rejet dures, détecteur de généricité (« AI slop »).
- **Arbitrage commercial final (`final-commercial-director`)** : l'accroche des 2 premières secondes, lisibilité du produit, continuité lumineuse, propreté des transitions, durée utile et défauts hiérarchisés **avant master**.
- **Lecture vidéo native** : inspection réelle par frames échantillonnées (FPS calibré), piste audio et transcript horodaté — un fichier exporté n'est jamais déclaré bon sans visionnage.

---

## 6. Pièges fréquents à bloquer

- Confondre « génération lancée » et « vidéo vérifiée et livrée ».
- Demander du texte ou un logo précis en génération libre (préférer compositing/outils vectoriels ou verrouillage strict sur image source validée).
- Faire bouger le produit de façon excessive au détriment de la lisibilité de l'artwork.
- Utiliser des mots creux (*« cinematic », « epic », « ultra realistic »*) au lieu de vraies décisions de focale, d'axe, de lumière et de matière.
- Livrer toutes les vidéos sur le même tempo régulier.

---

## 7. Skills liés installés dans l'environnement

`bag-motion-choreographer`, `camera-director`, `camera-grammar-director`, `cinematic-frame-composer`, `commercial-editing-director`, `editing-rhythm-director`, `environment-director`, `environment-world-director`, `ffmpeg-skill`, `final-commercial-director`, `flow-motion-prompt-compiler`, `general-video`, `higgsfield-brandkit`, `higgsfield-faceless-video`, `higgsfield-generate`, `higgsfield-marketplace-cards`, `higgsfield-product-photoshoot`, `higgsfield-soul-id`, `higgsfield-video-explainer`, `higgsfield-youtube-thumbnail`, `hyper-motion-director`, `hyperframes-*`, `hypermotion-concept-director`, `image-to-hypermotion-master`, `keyframe-pipeline-director`, `lens-language-director`, `lighting-choreography-director`, `lighting-cinematographer`, `material-cinematography-director`, `model-router`, `montage-video-reference`, `motion-dna-extractor`, `motion-originality-director`, `motion-system`, `mylar-motion-reference-scanner`, `nano-banana-flow-image-director`, `physics-fx-director`, `product-identity-qc`, `storyboard-director`, `transition-director`, `vfx-world-interaction-director`.
