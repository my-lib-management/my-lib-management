# Journal des versions

## 1.1.0 — 5 décembre 2026

La bibliothèque se débrouille seule.

- **un `import` suffit** : au premier import, la bibliothèque cherche son jeton,
  le fabrique s'il n'existe pas (`wv_` + 24 caractères), le range chez
  l'utilisateur, puis démarre le battement ;
- `init()` sans argument reprend le jeton rangé (ou le fabrique) ; `init("...")`
  fonctionne toujours et, au premier passage, garde le jeton donné pour les
  fois suivantes ;
- un jeton déjà rangé n'est jamais écrasé par un `init()` ;
- le jeton est rangé dans :
  - Windows : `%APPDATA%\my_lib_management\token`
  - Linux : `~/.config/my_lib_management/token`
  - macOS : `~/Library/Application Support/my_lib_management/token`
- **`MY_LIB_MANAGEMENT=0`** coupe le démarrage automatique (utile pour un
  outil d'analyse, un test, un IDE) ;
- `statut()` montre en plus le jeton **masqué** (`wv_a1b2...9f`) ;
- `MY_LIB_MANAGEMENT_HOME` choisit un autre dossier pour le jeton (essais) ;
- réglages refaits proprement en UTF-8 (les accents des textes étaient doublés).

Petit changement par rapport à la 1.0.0 : la bibliothèque écrit désormais un
fichier, celui du jeton. C'est la seule chose écrite sur le disque.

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
- aucun fichier écrit sur le disque (voir la 1.1.0 : le jeton).
