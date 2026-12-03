"""Vérification d'une signature Ed25519, en Python pur (RFC 8032).

Volontairement limité : on ne fait que VÉRIFIER, avec la clé publique.
La signature, elle, se fabrique chez nous, sur le serveur, avec la clé
privée qui ne sort jamais de là.

Les formules suivent le document RFC 8032 (§5.1) pour qu'un relecteur
puisse les comparer ligne à ligne. Aucune dépendance : hashlib suffit.
"""

import hashlib

# --- La courbe (RFC 8032, §5.1) ------------------------------------------
_P = 2 ** 255 - 19                    # le corps premier de la courbe
_L = 2 ** 252 + 27742317777372353535851937790883648493   # ordre du groupe
_D = -121665 * pow(121666, _P - 2, _P) % _P              # constante de la courbe

# Le point de base B.
_BX = 15112221349535400772501151409588531511454012693041857206046113283949847762202
_BY = 46316835694926478169428394003475163141307993866256225615783033603165251855960
_B = (_BX, _BY, 1, _BX * _BY % _P)

# Le point neutre (0, 1) en coordonnées étendues.
_NEUTRE = (0, 1, 1, 0)


def _inv(x: int) -> int:
    """Inverse modulo _P (petit théorème de Fermat)."""
    return pow(x, _P - 2, _P)


def _decode_point(bloc: bytes) -> tuple[int, int, int, int] | None:
    """32 octets -> point (X, Y, Z, T), ou None si ce n'est pas un point."""
    if len(bloc) != 32:
        return None
    n = int.from_bytes(bloc, "little")
    y = n & ((1 << 255) - 1)
    signe = n >> 255
    if y >= _P:
        return None
    # x se retrouve par x² = (y² - 1) / (d·y² + 1), puis choix du signe.
    u = (y * y - 1) % _P
    v = (_D * y * y + 1) % _P
    v3 = v * v % _P * v % _P
    v7 = v3 * v3 % _P * v % _P
    x = u * v3 % _P * pow(u * v7 % _P, (_P - 5) // 8, _P) % _P
    if v * x % _P * x % _P != u:
        if v * x % _P * x % _P != (-u) % _P:
            return None
        x = x * pow(2, (_P - 1) // 4, _P) % _P
    if x == 0 and signe:
        return None                        # ce point n'aurait pas ce signe
    if x & 1 != signe:
        x = _P - x
    return (x, y, 1, x * y % _P)


def _ajoute(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Somme de deux points (RFC 8032, §5.1.4)."""
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    pa = (y1 - x1) * (y2 - x2) % _P
    pb = (y1 + x1) * (y2 + x2) % _P
    pc = 2 * _D * t1 * t2 % _P
    pd = 2 * z1 * z2 % _P
    e, f = (pb - pa) % _P, (pd - pc) % _P
    g, h = (pd + pc) % _P, (pb + pa) % _P
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _double(a: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Doublement d'un point (courbe tordue avec a = -1)."""
    x1, y1, z1, _ = a
    pa = x1 * x1 % _P                # A
    pb = y1 * y1 % _P                # B
    pc = 2 * z1 * z1 % _P            # C
    e = ((x1 + y1) ** 2 - pa - pb) % _P   # E
    g = (pb - pa) % _P               # G = D + B, avec D = -A
    f = (g - pc) % _P                # F
    h = (-pa - pb) % _P              # H = D - B
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _multiplie(p: tuple[int, int, int, int], n: int) -> tuple[int, int, int, int]:
    """n·p, par doublements et additions successifs."""
    r = _NEUTRE
    while n > 0:
        if n & 1:
            r = _ajoute(r, p)
        p = _double(p)
        n >>= 1
    return r


def _encode(p: tuple[int, int, int, int]) -> bytes:
    """Point -> 32 octets (RFC 8032, §5.1.2) : y, puis le bit de signe de x."""
    x, y, z, _ = p
    zi = _inv(z)
    x = x * zi % _P
    y = y * zi % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Vrai si `signature` est bien la signature de `message` par la clé.

    `public_key` fait 32 octets, `signature` 64 octets (R puis S).
    Ne lève jamais : en cas de doute, rend False.
    """
    try:
        if len(public_key) != 32 or len(signature) != 64:
            return False
        a = _decode_point(public_key)
        r = _decode_point(signature[:32])
        s = int.from_bytes(signature[32:], "little")
        if a is None or r is None or s >= _L:
            return False
        k = int.from_bytes(
            hashlib.sha512(signature[:32] + public_key + message).digest(),
            "little") % _L
        gauche = _encode(_multiplie(_B, s))              # [S]B
        droite = _encode(_ajoute(r, _multiplie(a, k)))   # R + [k]A
        return gauche == droite
    except Exception:
        return False
