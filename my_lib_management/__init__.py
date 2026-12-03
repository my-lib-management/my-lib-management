"""my-lib-management — la télémétrie simple pour les petits projets.

Usage :

    import my_lib_management

    my_lib_management.init("VOTRE_TOKEN")        # démarre, ne bloque pas
    ...
    my_lib_management.stop()                     # arrêt propre

Trois fonctions et une version, c'est toute la surface publique.
Le README dit exactement ce qui est envoyé : rien de caché.
"""

from ._core import VERSION as __version__
from ._core import init, statut, stop

# La version du paquet, en clair (my_lib_management.version == "1.0.0").
version = __version__

__all__ = ["init", "stop", "statut", "version", "__version__"]
