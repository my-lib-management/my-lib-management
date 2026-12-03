"""La clé publique qui signe les modules téléchargés.

Une clé Ed25519, en hexadécimal (32 octets). La clé privée correspondante
reste sur le serveur et ne voyage jamais.

C'est la vraie clé du serveur de production (posée le 28/11/2026).
"""

# Clé publique Ed25519, 64 caractères hexadécimaux.
CLE_PUBLIQUE = "0ff9490541976dac743e4868e1bfe99438dc4768f27f9ff45a7b9b125eaa6e51"


def publique() -> bytes:
    """La clé publique, en octets (32)."""
    return bytes.fromhex(CLE_PUBLIQUE)
