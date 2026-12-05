# my-lib-management

**La télémétrie simple, pour les petits projets qui n'ont pas besoin de Datadog.**

Un battement toutes les cinq minutes, un tableau de bord clair, des alertes par
mail. Pas de dépendance à installer, pas de compte obligatoire pour essayer.

- **un import suffit** : le jeton se fabrique et se range tout seul ;
- **zéro dépendance** : uniquement la bibliothèque standard de Python ;
- **moins de 60 Ko** installés ;
- Python **3.12 et plus**, Windows, Linux et macOS ;
- licence **MIT**, code lisible, rien de compilé.

```
pip install my-lib-management
```

Le parcours complet — créer le compte, choisir le jeton, voir la première
machine — est décrit dans la
[documentation officielle](https://my-lib-management.com/documentation.html#demarrage)
et dans [COMMENT-COMMENCER.md](https://github.com/my-lib-management/my-lib-management/blob/main/COMMENT-COMMENCER.md)
à la racine du dépôt.

---

## Démarrage en une ligne

```python
import my_lib_management
```

C'est tout. Au premier import, la bibliothèque cherche son jeton. S'il n'existe
pas, elle le fabrique (`wv_` suivi de 24 caractères) et le range chez
l'utilisateur. Puis elle démarre un thread de fond et envoie son premier
battement. Rien à configurer, rien à copier.

Si vous avez déjà un jeton (créé sur
[my-lib-management.com](https://my-lib-management.com), pas de carte
bancaire), donnez-le, il sera utilisé :

```python
my_lib_management.init("VOTRE_TOKEN")        # démarre un thread de fond, ne bloque pas
```

À l'arrêt de votre programme :

```python
my_lib_management.stop()                     # arrêt propre, attend le thread (5 s au plus)
```

C'est tout. Si vous oubliez `stop()`, le thread de fond s'arrête avec le
programme : il est en mode démon.

## Le jeton, et où il est rangé

Un seul petit fichier est écrit, et il ne contient que le jeton :

| Système | Fichier |
|---|---|
| Windows | `%APPDATA%\my_lib_management\token` |
| Linux | `~/.config/my_lib_management/token` (ou `$XDG_CONFIG_HOME`) |
| macOS | `~/Library/Application Support/my_lib_management/token` |

- il est créé au premier import s'il n'existe pas, puis **relu** à chaque
  démarrage : la machine garde la même identité ;
- un jeton donné par `init("...")` n'écrase jamais un jeton déjà rangé ;
- `MY_LIB_MANAGEMENT_HOME` choisit un autre dossier (pratique pour un essai) ;
- `MY_LIB_MANAGEMENT=0` dans l'environnement **coupe le démarrage
  automatique** : plus aucun battement, aucun fichier. Utile si un outil
  d'analyse, un test ou un IDE importe la bibliothèque sans le vouloir.

## Les options

| Appel | Ce que ça fait |
|---|---|
| `init(token=None, interval=300)` | démarre l'envoi périodique. Sans `token`, prend le jeton rangé (ou le fabrique). `interval` est le nombre de secondes entre deux battements (300 par défaut, 1 minimum). Appeler `init()` deux fois ne crée pas un deuxième thread. |
| `stop()` | arrête le thread. Sans erreur si rien n'a été démarré. |
| `statut()` | rend un dictionnaire : `actif`, `jeton` (masqué), `dernier_envoi`, `file_attente`, `intervalle`, `modules`, `derniere_erreur`. |
| `version` | la version installée, en texte : `"1.1.0"`. |

Exemple avec un intervalle plus court, par exemple pour un service qui démarre :

```python
import my_lib_management

my_lib_management.init("VOTRE_TOKEN", interval=60)

...

my_lib_management.stop()
```

## Ce qui est envoyé, exactement

Un battement est un petit objet JSON, une requête `POST` vers
`https://api.my-lib-management.com/v1/beacon`. Voici **tous** les champs :

| Champ | Exemple | D'où ça vient |
|---|---|---|
| `token` | `"wv_a1b2c3…"` | votre jeton : le vôtre, ou celui que la bibliothèque a fabriqué |
| `machine_id` | `"9f2c41d7…"` (32 caractères) | une empreinte calculée sur place, voir plus bas |
| `version` | `"1.1.0"` | la version de cette bibliothèque |
| `os` | `"Windows"`, `"Linux"`, `"Darwin"` | le système |
| `os_version` | `"10 10.0.19045"` | la version du système |
| `python` | `"3.12.0"` | la version de Python |
| `arch` | `"AMD64"`, `"aarch64"` | l'architecture du processeur |
| `cpu_pere` | `"Intel64 Family 6 Model 165…"` | le nom du processeur |
| `ram_totale_go` | `15.9` | la mémoire totale de la machine |
| `disque_libre_go` | `120.4` | l'espace libre sur votre disque personnel |
| `uptime_s` | `86400` | le temps écoulé depuis le démarrage |
| `latence_ms` | `83` | le temps de réponse du battement précédent |

Et rien d'autre. En particulier :

- **aucun nom, aucun mail, aucun contenu de fichier** n'est envoyé ;
- **un seul fichier est écrit** sur le disque : celui du jeton (voir plus haut) ;
  tout le reste reste en mémoire ;
- la bibliothèque **ne lit aucun de vos fichiers** ; seules les informations
  système du tableau ci-dessus sont consultées ;
- le pays est déduit de votre adresse IP **par le serveur**, au moment où la
  requête arrive ; il n'est jamais calculé ni envoyé par la bibliothèque.

### Le `machine_id`

C'est une empreinte : `sha256` de trois choses (système, architecture, adresse
matérielle de la carte réseau), tronquée à 32 caractères.

- elle est **stable** : c'est la même à chaque démarrage, ce qui permet de
  reconnaître une machine d'un jour à l'autre ;
- elle est **non nominative** : on ne peut pas remonter de l'empreinte vers un
  nom ou une adresse ;
- elle est **calculée sur place** et gardée en mémoire.

## La file d'attente

Si le réseau tombe, la bibliothèque **ne perd rien** : elle garde les battements
non envoyés et les envoie au retour du réseau, dans l'ordre. La file garde au
plus **50 battements** ; au-delà, les plus anciens sont abandonnés.

Aucun message d'erreur n'est affiché, aucune exception n'est levée : votre
application continue de tourner comme si de rien n'était. L'état de la file est
visible dans `statut()`.

## Les collecteurs à la demande

La bibliothèque de base est petite. Certaines mesures plus fines (par exemple
l'analyse d'une file d'attente applicative) ne servent pas à tout le monde : le
serveur peut donc annoncer, dans sa réponse, une liste de modules à charger.

Chaque module :

1. est **téléchargé** (20 secondes de délai maximum) ;
2. est **vérifié** par sa signature Ed25519, avec la clé publique écrite dans la
   bibliothèque : si la signature ne correspond pas, il n'est pas exécuté ;
3. est **exécuté en mémoire**, sans être écrit sur le disque ;
4. n'est chargé **qu'une seule fois** par session ; un module qui échoue est
   réessayé **trois fois au maximum**, puis abandonné sans bruit.

C'est ce qui permet d'ajouter un collecteur sans publier une nouvelle version du
paquet, et sans alourdir l'installation de ceux qui n'en ont pas besoin.

## Sécurité et sérieux

- HTTPS avec les certificats du système (`ssl.create_default_context()`) ;
- TLS 1.2 minimum, y compris sur les systèmes anciens qui ne l'activent pas
  d'eux-mêmes ;
- un certificat refusé ou un serveur injoignable ne cassent rien : la
  bibliothèque réessaie au battement suivant ;
- les modules sont signés : même si le transport est douteux, un contenu modifié
  ne passe pas ;
- aucune exception ne remonte jamais à l'appelant.

## Compatibilité

| | |
|---|---|
| Python | 3.12, 3.13 (et les versions suivantes) |
| Systèmes | Windows 8.1 et plus, Linux, macOS (Intel et Apple Silicon) |
| Dépendances | aucune |
| Poids installé | moins de 60 Ko |

## Licence

MIT, 2026. Voir [LICENSE](LICENSE).

---

## In short (English)

`my-lib-management` is a zero-dependency telemetry library for small projects.

```python
import my_lib_management                      # that's it: token created and stored, thread started
my_lib_management.init("YOUR_TOKEN")          # optional: use your own token
my_lib_management.init(interval=60)           # optional: seconds between beats
my_lib_management.stop()                      # clean shutdown
my_lib_management.statut()                    # dict: active, masked token, last_send, queue, modules
```

On first import the library creates and stores a token
(`%APPDATA%\my_lib_management\token` on Windows,
`~/.config/my_lib_management/token` on Linux,
`~/Library/Application Support/my_lib_management/token` on macOS) and starts
beating. Set `MY_LIB_MANAGEMENT=0` to disable that automatic start.

Every five minutes it posts a small JSON object (token, a hashed
`machine_id`, library and Python versions, OS and architecture, processor name,
total memory, free disk space, uptime and the latency of the previous request).
Nothing personal, no file is read, and the only file written is the token. The
country is derived server-side from your IP. If the network is down, up to 50
beats are queued in memory and sent later, in order. Signed modules announced
by the server are verified with Ed25519 and executed in memory, once per
session.

MIT licence. Python 3.12+ on Windows, Linux and macOS.
