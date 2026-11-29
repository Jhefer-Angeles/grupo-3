# -*- coding: utf-8 -*-
"""
CAPA DE NEGOCIO - validaciones.
Cada función devuelve None si el dato es correcto o el mensaje de error si no lo es.
La interfaz las usa para avisar AL INSTANTE y los servicios las vuelven a usar antes de guardar.
"""
import re
import datetime as dt
import unicodedata

from config import (MAX_CAR, MAX_CANTIDAD, MIN_CLAVE, MAX_CLAVE, PREFIJOS_RUC, TIPO_NAT, TIPO_JUR, ESTADOS, DEPARTAMENTOS,
                    PRESENTACIONES)

LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"
RE_USUARIO = re.compile(r"[A-Za-z0-9_]*")
RE_USUARIO_FINAL = re.compile(r"[A-Za-z0-9_]{4,20}")
RE_NOMBRE = re.compile(r"[" + LETRAS + r"' -]*")
RE_TEXTO = re.compile(r"[" + LETRAS + r"0-9 .,#&/()'°-]*")
RE_DIGITOS = re.compile(r"[0-9]*")
RE_DECIMAL = re.compile(r"[0-9]*(\.[0-9]{0,2})?")
RE_CLAVE = re.compile(r"[\x21-\x7E]*")              # ASCII visible, sin espacios
RE_BUSQUEDA = re.compile(r"[" + LETRAS + r"0-9 -]*")

# modo de campo -> (lo que se permite mientras se escribe, mensaje inmediato)
MODOS = {
    "usuario": (RE_USUARIO, "Solo letras, números y guion bajo."),
    "clave": (RE_CLAVE, "La clave no admite espacios."),
    "digitos": (RE_DIGITOS, "Solo se permiten números."),
    "decimal": (RE_DECIMAL, "Solo números con máximo 2 decimales, por ejemplo 12.50."),
    "nombre": (RE_NOMBRE, "Solo letras y espacios."),
    "texto": (RE_TEXTO, "Carácter no permitido en este campo."),
    "busqueda": (RE_BUSQUEDA, "Busque solo con letras o números."),
}


def limpiar(valor):
    """Quita espacios sobrantes (inicio, fin y dobles)."""
    return " ".join(str(valor if valor is not None else "").split())


def normalizar(texto):
    """Minúsculas y sin tildes: 'Mateo', 'MATEO' y 'mateo' se comparan igual."""
    t = unicodedata.normalize("NFKD", str(texto if texto is not None else ""))
    return "".join(ch for ch in t if not unicodedata.combining(ch)).lower()


def compatible_inicio(texto, prefijos):
    """True si lo escrito hasta ahora todavía puede empezar con alguno de los prefijos."""
    if not texto:
        return True
    for p in prefijos:
        n = min(len(texto), len(p))
        if texto[:n] == p[:n]:
            return True
    return False


# ------------------------------------------------------------------ textos
def v_texto(valor, nombre, minimo, regex):
    v = limpiar(valor)
    if not v:
        return f"{nombre} es obligatorio."
    if len(v) < minimo:
        return f"{nombre} debe tener al menos {minimo} caracteres."
    if len(v) > MAX_CAR:
        return f"{nombre} admite máximo {MAX_CAR} caracteres."
    if not regex.fullmatch(v):
        return f"{nombre} contiene caracteres no permitidos."
    return None


def v_razon(valor):
    return v_texto(valor, "La razón social", 3, RE_TEXTO)


def v_nombre(valor):
    return v_texto(valor, "El nombre", 3, RE_NOMBRE)


def v_direccion(valor):
    return v_texto(valor, "La dirección", 5, RE_TEXTO)


def v_variedad(valor):
    return v_texto(valor, "La variedad", 3, RE_NOMBRE)


# ------------------------------------------------------------------ documentos y teléfono
def v_dni(valor):
    v = str(valor or "")
    if not v:
        return "El DNI es obligatorio."
    if not (RE_DIGITOS.fullmatch(v) and len(v) == 8):
        return "El DNI debe tener exactamente 8 dígitos."
    return None


def v_ruc(valor):
    v = str(valor or "")
    if not v:
        return "El RUC es obligatorio."
    if not (RE_DIGITOS.fullmatch(v) and len(v) == 11):
        return "El RUC debe tener exactamente 11 dígitos."
    if v[:2] not in PREFIJOS_RUC:
        return "El RUC debe empezar con 10, 15 o 20."
    return None


def v_telefono(valor):
    v = str(valor or "")
    if not v:
        return "El teléfono es obligatorio."
    if v[0] != "9":
        return "El teléfono debe empezar con 9."
    if not (RE_DIGITOS.fullmatch(v) and len(v) == 9):
        return "El teléfono debe tener exactamente 9 dígitos."
    return None


# ------------------------------------------------------------------ números
def v_cantidad(valor, maximo=MAX_CANTIDAD):
    v = limpiar(valor)
    if not v:
        return "La cantidad es obligatoria."
    if not RE_DIGITOS.fullmatch(v):
        return "La cantidad solo admite números."
    if not 1 <= int(v) <= maximo:
        return f"La cantidad debe estar entre 1 y {maximo}."
    return None


def v_precio(valor):
    v = limpiar(valor)
    if not v:
        return "El precio es obligatorio."
    if not RE_DECIMAL.fullmatch(v) or v == ".":
        return "Precio no válido, por ejemplo 12.50."
    if not 0.10 <= float(v) <= 9999.99:
        return "El precio debe estar entre S/ 0.10 y S/ 9999.99."
    return None


def v_stock(valor):
    v = limpiar(valor)
    if not v:
        return "El stock es obligatorio."
    if not RE_DIGITOS.fullmatch(v):
        return "El stock solo admite números."
    if not 0 <= int(v) <= 99999:
        return "El stock debe estar entre 0 y 99999."
    return None


# ------------------------------------------------------------------ catálogos y fechas
def v_departamento(valor):
    return None if valor in DEPARTAMENTOS else "Seleccione un departamento de la lista."


def v_presentacion(valor):
    return None if valor in PRESENTACIONES else "Seleccione una presentación de la lista."


def v_estado(valor):
    return None if valor in ESTADOS else "El estado no es válido."


def v_fecha(iso, original=None):
    if not iso:
        return "Seleccione la fecha de entrega en el calendario."
    try:
        f = dt.date.fromisoformat(iso)
    except (ValueError, TypeError):
        return "La fecha no es válida."
    if iso == original:                      # al editar se puede conservar la fecha que ya tenía
        return None
    hoy = dt.date.today()
    if f < hoy:
        return "La fecha de entrega no puede ser anterior a hoy."
    if f > hoy + dt.timedelta(days=365):
        return "La fecha de entrega no puede superar 1 año."
    return None


# ------------------------------------------------------------------ acceso
def v_usuario(valor):
    if not valor:
        return "El usuario es obligatorio."
    if not RE_USUARIO_FINAL.fullmatch(valor):
        return "El usuario debe tener de 4 a 20 letras, números o guion bajo."
    return None


def v_clave(valor):
    """Clave nueva: 8 a 20 caracteres, con letras, números y al menos un carácter especial."""
    valor = valor or ""
    if not MIN_CLAVE <= len(valor) <= MAX_CLAVE:
        return f"La clave debe tener entre {MIN_CLAVE} y {MAX_CLAVE} caracteres."
    if not RE_CLAVE.fullmatch(valor):
        return "La clave no admite espacios ni caracteres de control."
    if not re.search(r"[A-Za-z]", valor):
        return "La clave debe incluir al menos una letra."
    if not re.search(r"[0-9]", valor):
        return "La clave debe incluir al menos un número."
    if not re.search(r"[^A-Za-z0-9]", valor):
        return "La clave debe incluir un carácter especial, por ejemplo # $ % & @ ! *"
    return None


def v_clave_login(valor):
    if not valor:
        return "Ingrese su clave."
    if len(valor) > MAX_CLAVE or not RE_CLAVE.fullmatch(valor):
        return "Clave no válida."
    return None


# ------------------------------------------------------------------ registros completos
def validar_identidad(d):
    """Tipo de cliente + (razón social y RUC si es jurídica) + DNI + nombre."""
    if d.get("tipo") not in (TIPO_NAT, TIPO_JUR):
        return "El tipo de cliente no es válido."
    errores = []
    if d["tipo"] == TIPO_JUR:
        errores += [v_razon(d.get("razon_social")), v_ruc(d.get("ruc"))]
    errores += [v_dni(d.get("dni")), v_nombre(d.get("nombre"))]
    return next((e for e in errores if e), None)


def validar_cliente(d):
    return (validar_identidad(d) or v_telefono(d.get("telefono")) or v_direccion(d.get("direccion"))
            or v_departamento(d.get("departamento")))


def validar_datos_pedido(d, fecha_original=None):
    return (v_departamento(d.get("departamento")) or v_direccion(d.get("direccion"))
            or v_cantidad(str(d.get("cantidad", ""))) or v_fecha(d.get("fecha_entrega"), fecha_original)
            or v_estado(d.get("estado", "Pendiente"))
            or (None if d.get("producto_id") else "Seleccione un producto."))


def limpiar_cliente(d):
    """Devuelve una copia del cliente con los textos limpios y sin RUC si es persona natural."""
    jur = d.get("tipo") == TIPO_JUR
    return {"tipo": d.get("tipo"), "razon_social": limpiar(d.get("razon_social")) if jur else None,
            "ruc": d.get("ruc") if jur else None, "dni": d.get("dni"), "nombre": limpiar(d.get("nombre")),
            "telefono": d.get("telefono"), "direccion": limpiar(d.get("direccion")),
            "departamento": d.get("departamento")}


# ------------------------------------------------------------------ formatos de fecha
def fmt_fecha(iso):
    try:
        return dt.date.fromisoformat(str(iso)[:10]).strftime("%d/%m/%Y")
    except (ValueError, TypeError):
        return str(iso or "")


def fmt_fecha_hora(texto):
    try:
        return dt.datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except (ValueError, TypeError):
        return str(texto or "")
