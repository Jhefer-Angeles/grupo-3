# -*- coding: utf-8 -*-
"""
CAPA DE DATOS - conexión.
Abre la base de datos SQLite (guardada aparte, en la carpeta base_datos/),
crea las tablas desde esquema.sql y carga los datos iniciales.
"""
import os
import sqlite3

from config import RUTA_BD, RUTA_ESQUEMA, CODIFICACION
from errores import ErrorBD


class BaseDatos:
    def __init__(self, ruta=RUTA_BD, ruta_esquema=RUTA_ESQUEMA, sembrar=True):
        try:
            carpeta = os.path.dirname(ruta)
            if carpeta:
                os.makedirs(carpeta, exist_ok=True)
            with open(ruta_esquema, encoding=CODIFICACION) as f:
                esquema = f.read()
        except OSError as e:
            raise ErrorBD(f"No se encontró el esquema de la base de datos ({e}).")
        try:
            self.con = sqlite3.connect(ruta, timeout=5)
            self.con.row_factory = sqlite3.Row
            self.con.execute("PRAGMA foreign_keys = ON")
            self.con.executescript(esquema)
            self.con.commit()
        except sqlite3.Error as e:
            raise ErrorBD(f"No se pudo abrir la base de datos ({e}).")
        try:
            self._migrar()
        except sqlite3.Error as e:
            raise ErrorBD(f"No se pudo actualizar la base de datos ({e}).")
        if sembrar:
            from datos.semilla import sembrar_datos
            try:
                sembrar_datos(self.con)
            except sqlite3.Error as e:
                raise ErrorBD(f"No se pudieron cargar los datos iniciales ({e}).")

    def _migrar(self):
        """Agrega columnas nuevas si la base de datos se creó con una versión anterior."""
        nuevas = [("productos", "activo", "INTEGER NOT NULL DEFAULT 1"), ("ventas", "pedido_codigo", "TEXT")]
        for tabla, columna, tipo in nuevas:
            existentes = [f[1] for f in self.con.execute(f"PRAGMA table_info({tabla})")]
            if columna not in existentes:
                self.con.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}")
        self.con.commit()

    def cerrar(self):
        try:
            self.con.close()
        except sqlite3.Error:
            pass
