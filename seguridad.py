# -*- coding: utf-8 -*-
"""
CAPA DE NEGOCIO - seguridad.
Claves con PBKDF2-SHA256 + sal aleatoria, comparación en tiempo constante, sesión y permisos por rol.
"""
import os
import hmac
import hashlib

from config import ITER_HASH, CODIFICACION, PERMISOS, NOMBRE_ROL
from errores import ErrorPermiso


def hashear_clave(clave, sal=None):
    sal = sal if sal is not None else os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(CODIFICACION), sal, ITER_HASH)
    return sal.hex(), h.hex()


def verificar_clave(clave, sal_hex, hash_hex):
    try:
        _, h = hashear_clave(clave, bytes.fromhex(sal_hex))
    except ValueError:
        return False
    return hmac.compare_digest(h, hash_hex)


class Sesion:
    """Quién está usando el sistema y con qué rol."""

    def __init__(self, usuario_id, usuario, rol, cliente_id=None):
        self.usuario_id, self.usuario, self.rol, self.cliente_id = usuario_id, usuario, rol, cliente_id

    @property
    def nombre_rol(self):
        return NOMBRE_ROL.get(self.rol, self.rol)

    def puede(self, permiso):
        return permiso in PERMISOS.get(self.rol, set())


def requiere(sesion, permiso):
    """Corta la operación si el rol no tiene el permiso (se valida también en la capa de negocio)."""
    if sesion is None or not sesion.puede(permiso):
        raise ErrorPermiso("No tiene permiso para realizar esta acción.")


def enmascarar(texto, visibles=3):
    """'987654321' -> '******321' (para que el trabajador no vea los datos completos)."""
    t = str(texto or "")
    if len(t) <= visibles:
        return t
    return "*" * (len(t) - visibles) + t[-visibles:]
