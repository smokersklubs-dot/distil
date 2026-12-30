# Sécurité

DISTIL traite les contributions comme des données non fiables. Les fiches
ne sont jamais exécutées comme du code. Un prompt ne confère aucune permission.

- Ne publier ni sessions originales, ni bases SQLite, ni clés, ni preuves privées.
- La détection d'informations sensibles est heuristique : relecture humaine obligatoire.
- Le stockage local est destiné à un administrateur de confiance ; pas de séparation
  multi-tenant, pas de chiffrement au repos intégré. Protéger les sauvegardes et accès OS.
- API uniquement sur 127.0.0.1, avec jeton fourni par variable d'environnement.
  MCP stdio hérite de l'identité système du processus. Les deux exposent uniquement
  les compétences approuvées, publiques par défaut. L'option explicite
  --include-private est réservée à un déploiement local de confiance.
- L'extraction et le benchmark appellent uniquement un Ollama local ; aucun accès
  à un outil ni exécution de commande par le modèle.
- Les benchmarks textuels ne remplacent ni les tests réels d'un logiciel ni une
  évaluation humaine. Le dispositif n'est pas une sandbox pour des agents autonomes.
- Le dépôt doit rester privé si des méthodes internes y sont conservées.
  Les réglages GitHub (visibilité, protection de main) doivent être décidés par le propriétaire.
