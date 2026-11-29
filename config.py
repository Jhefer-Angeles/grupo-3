# -*- coding: utf-8 -*-
"""
CONFIGURACIÓN GENERAL (constantes compartidas por todas las capas).
Aquí se cambian los datos de la empresa, los límites y los catálogos sin tocar la lógica.
"""
import os

# ---------------------------------------------------------------- empresa (datos de ejemplo)
EMPRESA = {
    "razon_social": "CERVECERÍA CAJACHA S.A.C.",
    "nombre_comercial": "Cervecería Cajacha",
    "ruc": "20000000001",                      # reemplazar por el RUC real del negocio
    "direccion": "Jr. Del Comercio 245",
    "ciudad": "Cajamarca - Cajamarca - Cajamarca",
    "telefono": "976 000 000",
    "correo": "ventas@cajacha.pe",
    "serie_boleta": "B001",
}

# ---------------------------------------------------------------- rutas
CARPETA = os.path.dirname(os.path.abspath(__file__))
CARPETA_BD = os.path.join(CARPETA, "base_datos")          # la base de datos vive aparte
RUTA_BD = os.path.join(CARPETA_BD, "cajacha.db")
RUTA_ESQUEMA = os.path.join(CARPETA, "datos", "esquema.sql")
CARPETA_EXPORT = os.path.join(CARPETA, "exportaciones")

# ---------------------------------------------------------------- límites
CODIFICACION = "utf-8"
MAX_CAR = 100            # tope de caracteres en todos los campos de texto
MAX_ITEMS = 50           # líneas máximas en un carrito
MAX_CANTIDAD = 999
MIN_CLAVE, MAX_CLAVE = 8, 20
IGV = 0.18
MAX_INTENTOS = 3
BLOQUEO_SEG = 30
ITER_HASH = 150_000

# ---------------------------------------------------------------- roles y permisos
ROL_DUENO, ROL_TRABAJADOR, ROL_CLIENTE = "dueno", "trabajador", "cliente"
NOMBRE_ROL = {ROL_DUENO: "Dueño", ROL_TRABAJADOR: "Trabajador", ROL_CLIENTE: "Cliente"}

PERMISOS = {
    ROL_DUENO: {"ver_pedidos", "registrar_pedidos", "editar_pedidos", "eliminar_pedidos", "exportar_registro",
                "exportar_pedido", "ver_clientes", "ver_datos_completos", "gestionar_productos",
                "eliminar_productos", "vender", "ver_ventas", "gestionar_usuarios", "ver_arbol",
                "editar_clientes", "eliminar_clientes"},
    ROL_TRABAJADOR: {"ver_pedidos", "ver_clientes", "gestionar_productos", "vender"},
    ROL_CLIENTE: {"pedidos_propios"},
}

# ---------------------------------------------------------------- catálogos
TIPO_NAT, TIPO_JUR = "Natural", "Jurídica"
PREFIJOS_RUC = ("10", "15", "20")
ESTADOS = ("Pendiente", "Entregado", "Cancelado")

DEPARTAMENTOS = {
    "Amazonas": "AMA", "Áncash": "ANC", "Apurímac": "APU", "Arequipa": "ARE", "Ayacucho": "AYA",
    "Cajamarca": "CAJ", "Callao": "CAL", "Cusco": "CUS", "Huancavelica": "HUV", "Huánuco": "HUC",
    "Ica": "ICA", "Junín": "JUN", "La Libertad": "LAL", "Lambayeque": "LAM", "Lima": "LIM",
    "Loreto": "LOR", "Madre de Dios": "MDD", "Moquegua": "MOQ", "Pasco": "PAS", "Piura": "PIU",
    "Puno": "PUN", "San Martín": "SAM", "Tacna": "TAC", "Tumbes": "TUM", "Ucayali": "UCA",
}
DEPARTAMENTO_BASE = "Cajamarca"

# presentación -> contenido en mililitros
PRESENTACIONES = {"Botella": 750, "Lata": 650, "Vaso": 500, "Jarra": 1000, "Barril": 20000}
VARIEDADES = ("Rubia", "Roja", "Negra", "Trigo", "IPA")

# catálogo inicial: precio y stock por presentación + recargo por variedad
PRECIO_BASE = {"Botella": 12.00, "Lata": 9.50, "Vaso": 8.00, "Jarra": 15.00, "Barril": 220.00}
STOCK_BASE = {"Botella": 300, "Lata": 400, "Vaso": 200, "Jarra": 120, "Barril": 30}
RECARGO = {"Rubia": 0.0, "Roja": 1.0, "Negra": 1.0, "Trigo": 1.5, "IPA": 2.5}


def contenido_texto(ml):
    """750 -> '750 ml', 1000 -> '1 L', 20000 -> '20 L'."""
    ml = int(ml)
    return f"{ml // 1000} L" if ml >= 1000 and ml % 1000 == 0 else f"{ml} ml"
