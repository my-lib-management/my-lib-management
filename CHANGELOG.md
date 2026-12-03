# Journal des versions

## 1.0.0 — 28 novembre 2026

Première version publique.

- `init(token, interval=300)` : démarre un thread de fond, sans bloquer ;
- `stop()` : arrêt propre, sans erreur si rien n'a démarré ;
- `statut()` : état en un dictionnaire (activé, dernier envoi, file d'attente) ;
- `version` : la version installée ;
- battement JSON toutes les `interval` secondes, avec 10 % d'aléa ;
- file d'attente en mémoire de 50 battements en cas de coupure réseau ;
- modules signés (Ed25519), vérifiés puis exécutés en mémoire, une fois par
  session, trois essais au maximum ;
- zéro dépendance, Python 3.12 et plus, Windows / Linux / macOS ;
- aucun fichier écrit sur le disque.
