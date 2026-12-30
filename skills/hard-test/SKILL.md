---
name: hard-test
description: Hard-tester une application bouton par bouton en conditions réelles, avec preuves et classement par gravité. Utilise ce skill pour trouver ce qui casse réellement avant ou après une livraison.
---

# Fiche 5 — Hard-tester une application, bouton par bouton

**But :** trouver ce qui casse en conditions réelles, pas en théorie. (Session de référence : Ollobu, 28/12.)

1. Parcourir chaque onglet, chaque bouton, chaque zone, en conditions réelles.
2. Noter chaque défaut avec sa preuve (capture, message exact), classé par gravité.
3. Épurer ce qui écrase l'usage (bandeaux d'alerte géants, cartes inutiles) au niveau des grands modèles.
4. Corriger par lots prioritaires, retester chaque correction, garder les échecs dans le rapport — y compris les préexistants sans rapport.

**Pièges :** tester seulement le chemin heureux ; annoncer « tout marche » sans la liste de ce qui a été réellement cliqué.

**Vérification :** liste des zones testées et des défauts corrigés/restants, avec les preuves.
