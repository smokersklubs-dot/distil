---
name: hub-de-prix-dans-crm
description: Brancher un hub de prix privé serveur-à-serveur dans un CRM pour que les devis suivent les prix à jour sans écraser l'historique. Utilise ce skill pour toute intégration tarifaire CRM.
---

# Fiche 8 — Brancher un hub de prix dans un CRM sans écraser l'historique

**But :** des devis toujours aux prix du hub, sans jamais réécrire le passé. (Session de référence : tarifs.sklubs.com → SKLUBS OS, 28/12.)

1. Le hub expose une API privée serveur-à-serveur ; le CRM relit les prix au moment du devis, il ne les copie pas en dur.
2. Devis multi-lignes en une action, remise en % tracée, brouillon pré-rempli, validation humaine avant tout envoi.
3. Alerte si un prix du CRM diffère de celui du hub (> 0,5 %).
4. Le jeton d'accès est posé par Bernard dans Coolify/le coffre, jamais dans le chat ni le code.

**Pièges :** écraser un devis déjà émis ; inventer un prix absent du hub.

**Vérification :** catalogue du hub visible dans le CRM, synchro journalisée avec ses écarts.
