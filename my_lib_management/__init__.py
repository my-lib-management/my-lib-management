"""my-lib-management — la télémétrie simple pour les petits projets.

Usage :

    import my_lib_management                  # et c'est tout

    my_lib_management.init("VOTRE_TOKEN")     # facultatif : démarre, ne bloque pas
    ...
    my_lib_management.stop()                  # arrêt propre

Un simple import suffit : la bibliothèque cherche son jeton, le fabrique
s'il n'existe pas, le range chez l'utilisateur et se connecte. `init()`
reste là pour ceux qui ont leur propre jeton.

Pour couper le démarrage automatique (un outil d'analyse, un test) :
mettre MY_LIB_MANAGEMENT=0 dans l'environnement.

Le README dit exactement ce qui est envoyé : rien de caché.
"""

from ._core import VERSION as __version__
from ._core import _demarre_auto, init, statut, stop

# La version du paquet, en clair (my_lib_management.version == "1.1.0").
version = __version__

# Le démarrage tout seul, au premier import. Ne lève jamais rien.
_demarre_auto()

__all__ = ["init", "stop", "statut", "version", "__version__"]
