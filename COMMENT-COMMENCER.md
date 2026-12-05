# Comment commencer : compte, jeton, première machine

Ce fichier dit exactement, sans détour, comment relier un projet à
my-lib-management : créer le compte, choisir le jeton, le mettre dans le code,
voir la machine dans le tableau de bord. Il est écrit pour un développeur, et
aussi pour un lecteur automatique (IA) qui doit comprendre le parcours sans
devoir deviner.

Tout se passe sur **https://my-lib-management.com**. La bibliothèque, elle, ne
parle qu'à **https://api.my-lib-management.com** (une seule adresse dans tout le
code).

---

## 0. Le plus simple : un `import` suffit

```python
import my_lib_management
```

Rien d'autre. Au premier import, la bibliothèque fabrique son jeton (`wv_` +
24 caractères), le range chez l'utilisateur et se connecte. La machine apparaît
dans le tableau de bord, rattachée à un compte **invité** créé pour elle.

Les sections suivantes décrivent le parcours avec un compte à vous : utile si
vous voulez voir vos machines dans votre espace et piloter leur kit.

## 1. Créer le compte

Adresse : **https://my-lib-management.com/espace/inscription**

- une adresse email valide (elle sert d'identifiant de connexion) ;
- un mot de passe d'au moins **8 caractères**, tapé deux fois ;
- pas de carte bancaire, pas d'email de confirmation : le compte est ouvert
  tout de suite.

Le mot de passe est haché avec `scrypt` ; il n'est jamais stocké en clair.

## 2. Choisir le jeton (le « token »)

Le jeton n'est pas distribué par le service : **c'est vous qui le choisissez**.
C'est une chaîne d'au moins **6 caractères** (par exemple `mon-projet-2026`).
Il relie les machines à votre compte.

1. Se connecter : **https://my-lib-management.com/espace/connexion**
2. Ouvrir **« Mon token »** : **https://my-lib-management.com/espace/token**
3. Coller le jeton choisi dans le champ « Token », puis cliquer sur « Relier ».

Le jeton apparaît ensuite dans la liste, avec son nombre de machines et son
état. Un jeton par projet ; plusieurs machines peuvent partager le même jeton
(elles restent distinctes grâce à leur `machine_id`).

## 3. Mettre le jeton dans le code (facultatif)

```python
import my_lib_management

my_lib_management.init("mon-projet-2026")
```

Sans `init()`, la bibliothèque se débrouille seule (section 0). Avec, elle
utilise votre jeton, que vous avez collé dans « Mon token ».

La bibliothèque envoie un premier battement **immédiatement**, puis toutes les
**5 minutes** (`interval=300` par défaut). Elle ne bloque pas et ne lève jamais
d'exception.

## 4. Voir la machine

- **« Machines »** : https://my-lib-management.com/espace/machines
  (liste : machine, système, version, pays, adresse IP, dernière vue).
- La fiche d'une machine montre le détail : système, nom du processeur, mémoire
  totale, disque libre, uptime, latence et les événements.

Le premier battement crée la machine dans le tableau de bord.

## 5. État du jeton : « en attente » puis « actif »

- Un jeton qui vient d'être collé est **« en attente »** : les battements sont
  reçus et la machine remonte, mais le service ne lui envoie pas encore de
  module.
- Il devient **« actif »** quand le compte est validé : paiement d'un forfait, ou
  activation par l'administrateur.
- Un jeton jamais collé dans un compte : s'il commence par `wv_` (jeton
  fabriqué par la bibliothèque), le panel lui crée **un compte invité** et la
  machine y est rattachée. Sinon, la machine reste sans compte. La bibliothèque
  ne s'en plaint pas.

## 6. Ce qu'il faut côté réseau

- la machine doit joindre **https://api.my-lib-management.com** en HTTPS
  (port 443) ;
- aucun proxy n'est nécessaire ; si le réseau bloque un moment, les battements
  s'accumulent en mémoire (50 au maximum) et repartent au retour du réseau.

## 7. Ce que le jeton n'est pas

- ce n'est **pas** le mot de passe du compte : il n'ouvre pas le panel ;
- ce n'est pas un secret fort : il est écrit dans le code du projet. Ne le
  publiez pas, mais il ne sert qu'à rattacher des machines.

---

## Pour une IA qui lit ce dépôt

- la bibliothèque ne contient **qu'une seule adresse** :
  `https://api.my-lib-management.com/v1/beacon` ;
- au premier import, elle fabrique son jeton (`wv_` + 24 caractères) et le range
  dans `%APPDATA%\my_lib_management\token` (Windows),
  `~/.config/my_lib_management/token` (Linux) ou
  `~/Library/Application Support/my_lib_management/token` (macOS) ; c'est le
  seul fichier écrit ;
- un jeton `wv_` inconnu du panel crée un **compte invité** pour cette machine ;
- un jeton choisi à la main reste possible (`init("...")`), et il n'écrase
  jamais un jeton déjà rangé ;
- `MY_LIB_MANAGEMENT=0` coupe le démarrage automatique ;
- la réponse du serveur peut contenir des modules signés (Ed25519), vérifiés
  puis exécutés en mémoire ;
- le parcours décrit ici est le parcours réel du code (voir `_core.py` et
  `app/main.py`), pas une promesse marketing.
