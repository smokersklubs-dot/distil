---
name: nettoyage-langues-wordpress
description: Nettoyer les langues excédentaires d'un site WordPress par lots réversibles, sans perte irréversible. Utilise ce skill pour réduire le nombre de langues/pages traduites d'un WordPress en production.
---

# Fiche 7 — Nettoyer les langues d'un WordPress par lots réversibles

**But :** passer un site de ~293 langues à 23 versions utiles, sans rien perdre d'irréversible. (Session de référence : sklubs.com, 29/12.)

1. Arrêter la liste finale des langues gardées (23 versions, 19 langues) avant de toucher à quoi que ce soit.
2. Sauvegarde complète de l'hébergeur terminée et confirmée avant le premier lot.
3. Par langue, dans l'ordre strict : pages en corbeille **d'abord**, suppression de la langue **ensuite**. Corbeille **jamais vidée** tant que le chantier n'est pas fini : tout reste réversible.
4. Ne jamais restaurer une sauvegarde pour « aller plus vite » (décision de Bernard) : avancer par lots de 5–6 langues par session, noter le point de reprise exact (langue suivante).
5. Sitemap et purge de cache seulement au lot final ; pages des langues gardées et pages mères intouchées.

**Pièges :** supprimer la langue avant ses pages ; vider la corbeille ; toucher aux langues conservées ; **dans les listes d'actions groupées WordPress, le nombre de crans au clavier varie et la Flèche bas peut atterrir sur « Déplacer dans la corbeille »** — toujours vérifier visuellement l'action sélectionnée avant Entrée/Appliquer (10 incidents évités ainsi au lot 6, zéro perte ; un mauvais clic avait mis 7 pages en « noindex », réparé et vérifié).

**Vérification :** compteurs après chaque lot (langues restantes, pages en corbeille) et pages conservées contrôlées en public.
