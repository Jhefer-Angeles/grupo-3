# -*- coding: utf-8 -*-
"""Errores propios del sistema. Todas las capas los usan para avisar sin cerrar el programa."""


class ErrorNegocio(Exception):
    """Dato inválido o regla del negocio incumplida (el mensaje se muestra al usuario)."""


class ErrorPermiso(ErrorNegocio):
    """El usuario no tiene permiso para esa acción."""


class ErrorBD(Exception):
    """Problema con la base de datos (archivo dañado, bloqueado, etc.)."""
