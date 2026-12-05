"""Les essais de my-lib-management. Aucun réseau : un serveur local suffit.

On vérifie les choses qui comptent :
  1. le battement part, avec tous ses champs ;
  2. la file d'attente survit à une coupure réseau ;
  3. stop() arrête proprement, et init() ne double pas le thread ;
  4. un module est téléchargé, vérifié (Ed25519) et exécuté ;
  5. un module mal signé n'est pas exécuté ;
  6. le jeton se fabrique tout seul, se range, et ne change plus ;
  7. MY_LIB_MANAGEMENT=0 coupe le démarrage automatique.

Lancer, depuis le dossier `lib` :

    python -m unittest discover -s tests -v
"""

import atexit
import builtins
import hashlib
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

# Un dossier à nous pour le jeton, et pas de démarrage automatique pendant
# les essais : on le déclenche nous-mêmes quand c'est le sujet.
_MAISON = tempfile.mkdtemp(prefix="mlm-essai-")
os.environ["MY_LIB_MANAGEMENT_HOME"] = _MAISON
os.environ["MY_LIB_MANAGEMENT"] = "0"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import my_lib_management                                    # noqa: E402
from my_lib_management import _cles, _core, _ed25519         # noqa: E402

# La graine de la clé de test. La clé publique qui va avec est celle écrite
# dans _cles.py ; les essais la reposent au cas où la vraie clé arrive plus tard.
GRAINE_TEST = bytes.fromhex(
    "61308a99af1d07a1f28d1c882011aa6a2c2d5b051aecd307b22440cb616ec9f7")
VERSION = _core.VERSION


def tearDownModule():
    shutil.rmtree(_MAISON, ignore_errors=True)


# --- De quoi signer un module de test (la clé privée n'existe qu'ici) -----

def _cle_privee(graine):
    h = hashlib.sha512(graine).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def _cle_publique(graine=GRAINE_TEST):
    a, _ = _cle_privee(graine)
    return _ed25519._encode(_ed25519._multiplie(_ed25519._B, a))


def _signe(message, graine=GRAINE_TEST):
    a, prefixe = _cle_privee(graine)
    pub = _ed25519._encode(_ed25519._multiplie(_ed25519._B, a))
    r = int.from_bytes(hashlib.sha512(prefixe + message).digest(), "little") % _ed25519._L
    rb = _ed25519._encode(_ed25519._multiplie(_ed25519._B, r))
    k = int.from_bytes(hashlib.sha512(rb + pub + message).digest(), "little") % _ed25519._L
    s = (r + k * a) % _ed25519._L
    return rb + s.to_bytes(32, "little")


# --- Le faux serveur, tout bête ------------------------------------------

class _FauxServeur:
    """Écoute sur 127.0.0.1 : note les battements, sert les fichiers demandés."""

    def __init__(self):
        self.requetes = []
        self.reponse = {}
        self.fichiers = {}
        self.verrou = threading.Lock()
        exterieur = self

        class _Traitement(BaseHTTPRequestHandler):
            def do_POST(self):
                taille = int(self.headers.get("Content-Length") or 0)
                corps = self.rfile.read(taille)
                try:
                    charge = json.loads(corps.decode("utf-8"))
                except Exception:
                    charge = {}
                with exterieur.verrou:
                    exterieur.requetes.append(charge)
                    reponse = dict(exterieur.reponse)
                self._repond(json.dumps(reponse).encode("utf-8"), "application/json")

            def do_GET(self):
                with exterieur.verrou:
                    contenu = exterieur.fichiers.get(self.path)
                if contenu is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                self._repond(contenu, "text/x-python")

            def _repond(self, contenu, type_):
                self.send_response(200)
                self.send_header("Content-Type", type_)
                self.send_header("Content-Length", str(len(contenu)))
                self.end_headers()
                self.wfile.write(contenu)

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), _Traitement)
        self.port = self.httpd.server_address[1]
        self.base = "http://127.0.0.1:%d" % self.port
        self.url_battement = self.base + "/v1/beacon"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def nb(self):
        with self.verrou:
            return len(self.requetes)

    def arrete(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(5)


def attendre(condition, delai=10.0):
    """Attend qu'une condition devienne vraie (au plus `delai` secondes)."""
    fin = time.time() + delai
    while time.time() < fin:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def _reinitialise():
    """Remet l'état interne à zéro entre deux essais."""
    with _core._verrou:
        _core._file.clear()
        _core._modules_charges.clear()
        _core._modules_essais.clear()
        _core._auto_fait = False
    _core._dernier_envoi = None
    _core._derniere_erreur = None
    _core._latence = None


def _vide_jeton():
    try:
        os.remove(_core._chemin_jeton())
    except OSError:
        pass


def _port_ferme():
    """Un numéro de port sur lequel personne n'écoute."""
    prise = socket.socket()
    prise.bind(("127.0.0.1", 0))
    port = prise.getsockname()[1]
    prise.close()
    return port


class _Base(unittest.TestCase):
    def setUp(self):
        self.ancienne_url = _core._URL
        self.ancienne_cle = _cles.publique
        _cles.publique = _cle_publique
        os.environ["MY_LIB_MANAGEMENT"] = "0"
        _reinitialise()
        self.serveur = _FauxServeur()

    def tearDown(self):
        my_lib_management.stop()
        _reinitialise()
        self.serveur.arrete()
        _core._URL = self.ancienne_url
        _cles.publique = self.ancienne_cle
        os.environ["MY_LIB_MANAGEMENT"] = "0"
        for nom in ("MODULE_TEST", "MODULE_TEST_N"):
            builtins.__dict__.pop(nom, None)


# --- 1. Le battement ------------------------------------------------------

class EssaiBattement(_Base):
    def test_le_battement_part_avec_tous_ses_champs(self):
        _core._URL = self.serveur.url_battement
        my_lib_management.init("jeton-test", interval=1)

        self.assertTrue(attendre(lambda: self.serveur.nb() >= 1), "aucun battement reçu")
        charge = self.serveur.requetes[0]

        self.assertEqual(charge["token"], "jeton-test")
        self.assertEqual(charge["version"], VERSION)
        self.assertEqual(len(charge["machine_id"]), 32)
        int(charge["machine_id"], 16)                    # bien de l'hexadécimal
        self.assertIsNone(charge["latence_ms"])          # rien à mesurer au début
        for champ in ("os", "os_version", "python", "arch", "cpu_pere",
                      "ram_totale_go", "disque_libre_go", "uptime_s"):
            self.assertIn(champ, charge)

        # le deuxième battement connaît la latence du premier
        self.assertTrue(attendre(lambda: self.serveur.nb() >= 2), "pas de second battement")
        self.assertIsInstance(self.serveur.requetes[1]["latence_ms"], int)

        etat = my_lib_management.statut()
        self.assertTrue(etat["actif"])
        self.assertIsNotNone(etat["dernier_envoi"])
        self.assertIsNone(etat["derniere_erreur"])

    def test_le_jeton_se_change_sans_doubler_le_thread(self):
        _core._URL = self.serveur.url_battement
        my_lib_management.init("premier", interval=1)
        self.assertTrue(attendre(lambda: self.serveur.nb() >= 1))
        my_lib_management.init("second", interval=1)
        self.assertTrue(attendre(
            lambda: any(r.get("token") == "second" for r in self.serveur.requetes)))
        threads = [t for t in threading.enumerate() if t.name == "my-lib-management"]
        self.assertEqual(len(threads), 1)


# --- 2. La file d'attente -------------------------------------------------

class EssaiFile(_Base):
    def test_la_file_survit_a_une_coupure(self):
        self.assertEqual(_core._file.maxlen, 50)

        _core._URL = "http://127.0.0.1:%d/v1/beacon" % _port_ferme()
        my_lib_management.init("jeton-test", interval=1)

        self.assertTrue(attendre(lambda: my_lib_management.statut()["file_attente"] >= 3),
                        "la file ne se remplit pas quand le réseau est coupé")
        self.assertTrue(my_lib_management.statut()["derniere_erreur"])
        self.assertEqual(self.serveur.nb(), 0)

        # le réseau revient : le prochain battement vide la file, dans l'ordre
        my_lib_management.stop()
        en_attente = my_lib_management.statut()["file_attente"]
        _core._URL = self.serveur.url_battement
        _core._battement(threading.Event())

        self.assertEqual(self.serveur.nb(), en_attente + 1)
        self.assertEqual(my_lib_management.statut()["file_attente"], 0)
        self.assertEqual(len({r["machine_id"] for r in self.serveur.requetes}), 1)
        self.assertEqual(len({r["token"] for r in self.serveur.requetes}), 1)

    def test_un_autre_jeton_vide_la_file(self):
        _core._URL = "http://127.0.0.1:%d/v1/beacon" % _port_ferme()
        my_lib_management.init("ancien", interval=1)
        self.assertTrue(attendre(lambda: my_lib_management.statut()["file_attente"] >= 2))
        my_lib_management.stop()

        my_lib_management.init("nouveau", interval=30)
        self.assertTrue(attendre(lambda: len(_core._file) >= 1))
        self.assertEqual({c["token"] for c in _core._file}, {"nouveau"})


# --- 3. L'arrêt -----------------------------------------------------------

class EssaiArret(_Base):
    def test_arret_propre(self):
        _core._URL = self.serveur.url_battement
        my_lib_management.stop()                 # rien n'a démarré : sans erreur
        self.assertFalse(my_lib_management.statut()["actif"])

        my_lib_management.init("jeton-test", interval=1)
        my_lib_management.init("jeton-test", interval=1)     # pas de deuxième thread
        self.assertTrue(attendre(lambda: self.serveur.nb() >= 1))

        threads = [t for t in threading.enumerate() if t.name == "my-lib-management"]
        self.assertEqual(len(threads), 1)

        my_lib_management.stop()
        self.assertFalse(my_lib_management.statut()["actif"])
        self.assertEqual([t for t in threading.enumerate() if t.name == "my-lib-management"], [])

        my_lib_management.stop()                 # deuxième arrêt : sans erreur

        my_lib_management.init("jeton-test", interval=1)     # on peut repartir
        self.assertTrue(attendre(lambda: my_lib_management.statut()["actif"]))


# --- 4. Les modules -------------------------------------------------------

class EssaiModule(_Base):
    def setUp(self):
        super().setUp()
        builtins.__dict__.pop("MODULE_TEST", None)
        builtins.__dict__.pop("MODULE_TEST_N", None)
        self.code = (
            "import builtins\n"
            "builtins.MODULE_TEST_N = getattr(builtins, 'MODULE_TEST_N', 0) + 1\n"
            "builtins.MODULE_TEST = dict(__PL_CTX__)\n"
        ).encode("utf-8")

    def test_module_telecharge_verifie_execute_une_fois(self):
        self.serveur.fichiers["/m.py"] = self.code
        self.serveur.reponse = {"modules": [
            {"id": "m1", "v": 1, "url": self.serveur.base + "/m.py",
             "sig": _signe(self.code).hex()}]}
        _core._URL = self.serveur.url_battement

        my_lib_management.init("jeton-test", interval=1)
        self.assertTrue(attendre(lambda: getattr(builtins, "MODULE_TEST", None) is not None),
                        "le module n'a pas été exécuté")
        contexte = builtins.MODULE_TEST
        self.assertEqual(contexte["machine_id"], _core._machine_id())
        self.assertEqual(contexte["version"], VERSION)
        self.assertIn("/m.py", contexte["url"])

        # deux battements de plus : le module ne doit pas se relancer
        self.assertTrue(attendre(lambda: self.serveur.nb() >= 3))
        self.assertEqual(builtins.MODULE_TEST_N, 1)
        self.assertEqual(my_lib_management.statut()["modules"].get("m1"), "1")

    def test_signature_fausse_non_executee(self):
        self.serveur.fichiers["/m.py"] = self.code
        self.serveur.reponse = {"modules": [
            {"id": "m2", "v": 1, "url": self.serveur.base + "/m.py",
             "sig": _signe(b"un autre contenu").hex()}]}
        _core._URL = self.serveur.url_battement

        my_lib_management.init("jeton-test", interval=1)
        self.assertTrue(attendre(lambda: self.serveur.nb() >= 2))
        self.assertIsNone(getattr(builtins, "MODULE_TEST", None))
        self.assertNotIn("m2", my_lib_management.statut()["modules"])

    def test_la_verification_est_stricte(self):
        """Appel direct, sans thread : la bonne signature passe, l'autre non."""
        self.serveur.fichiers["/m.py"] = self.code
        url = self.serveur.base + "/m.py"
        self.assertTrue(_core._verifie(self.code, _signe(self.code).hex()))
        self.assertFalse(_core._verifie(self.code, _signe(b"autre chose").hex()))
        self.assertFalse(_core._verifie(self.code, "pas de l'hexadécimal"))

        _core._derniere_erreur = None
        _core._charge_module({"id": "m3", "v": 1, "url": url,
                              "sig": _signe(b"autre chose").hex()})
        self.assertIsNone(getattr(builtins, "MODULE_TEST", None))
        self.assertIn("signature", _core._derniere_erreur or "")
        self.assertNotIn("m3", _core._modules_charges)

    def test_le_kit_est_accepte_comme_un_module(self):
        """Le serveur peut annoncer le paquet sous la clé « kit » : même forme."""
        self.serveur.fichiers["/kit.py"] = self.code
        self.serveur.reponse = {"kit": {
            "id": "kit", "v": "1", "url": self.serveur.base + "/kit.py",
            "sig": _signe(self.code).hex()}}
        _core._URL = self.serveur.url_battement

        my_lib_management.init("jeton-test", interval=1)
        self.assertTrue(attendre(lambda: getattr(builtins, "MODULE_TEST", None) is not None))
        self.assertEqual(builtins.MODULE_TEST_N, 1)
        self.assertIn("kit", my_lib_management.statut()["modules"])


# --- 5. Le jeton tout seul ------------------------------------------------

class EssaiJeton(_Base):
    def test_un_import_suffit(self):
        """Pas d'init : la lib fabrique son jeton, le range, et bat."""
        _vide_jeton()
        _core._URL = self.serveur.url_battement
        my_lib_management.stop()
        with _core._verrou:
            _core._token = None
        _core._auto_fait = False
        os.environ.pop("MY_LIB_MANAGEMENT", None)

        _core._demarre_auto()

        self.assertTrue(attendre(lambda: self.serveur.nb() >= 1), "aucun battement")
        jeton = self.serveur.requetes[0]["token"]
        self.assertTrue(jeton.startswith("wv_"), jeton)
        self.assertEqual(len(jeton), 3 + 24)

        # rangé, et stable : une deuxième lecture redonne le même
        self.assertEqual(_core._lit_jeton(), jeton)
        self.assertEqual(_core._jeton_auto(), jeton)

        # et le statut le montre, masqué
        self.assertIn("...", my_lib_management.statut()["jeton"])
        self.assertNotEqual(my_lib_management.statut()["jeton"], jeton)

    def test_la_variable_coupe_le_demarrage(self):
        _vide_jeton()
        my_lib_management.stop()
        with _core._verrou:
            _core._token = None
        _core._auto_fait = False
        os.environ["MY_LIB_MANAGEMENT"] = "0"

        _core._demarre_auto()

        self.assertFalse(my_lib_management.statut()["actif"])
        self.assertFalse(os.path.exists(_core._chemin_jeton()))

    def test_init_sans_jeton_prend_le_sien(self):
        _vide_jeton()
        _core._URL = self.serveur.url_battement
        my_lib_management.init(interval=1)

        self.assertTrue(attendre(lambda: self.serveur.nb() >= 1))
        jeton = self.serveur.requetes[0]["token"]
        self.assertTrue(jeton.startswith("wv_"))
        self.assertEqual(_core._lit_jeton(), jeton)

    def test_le_jeton_donne_est_garde(self):
        _vide_jeton()
        my_lib_management.init("mon-jeton-a-moi", interval=30)
        self.assertEqual(_core._lit_jeton(), "mon-jeton-a-moi")
        self.assertEqual(_core._jeton_auto(), "mon-jeton-a-moi")

    def test_un_jeton_deja_range_n_est_pas_ecrase(self):
        _vide_jeton()
        self.assertTrue(_core._ecrit_jeton("wv_ancien"))
        my_lib_management.init("autre", interval=30)
        self.assertEqual(_core._lit_jeton(), "wv_ancien")


class EssaiEd25519(unittest.TestCase):
    """Le vecteur officiel de la RFC 8032, section 7.1, premier essai."""

    def test_vecteur_rfc_8032(self):
        publique = bytes.fromhex(
            "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        signature = bytes.fromhex(
            "e5564300c360ac729086e2cc806e828a"
            "84877f1eb8e5d974d873e06522490155"
            "5fb8821590a33bacc61e39701cf9b46b"
            "d25bf5f0595bbe24655141438e7a100b")
        self.assertTrue(_ed25519.verify(publique, b"", signature))
        self.assertFalse(_ed25519.verify(publique, b"x", signature))
        self.assertFalse(_ed25519.verify(bytes(32), b"", signature))
        self.assertFalse(_ed25519.verify(publique, b"", signature[:-1]))

    def test_la_cle_du_paquet_est_valide(self):
        cle = _cles.publique()
        self.assertEqual(len(cle), 32)
        self.assertEqual(cle, bytes.fromhex(_cles.CLE_PUBLIQUE))


if __name__ == "__main__":
    unittest.main()
