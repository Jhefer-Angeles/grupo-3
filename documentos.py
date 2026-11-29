# -*- coding: utf-8 -*-
"""
CAPA DE EXPORTACIÓN - armado de documentos y guardado en el formato elegido.
"""
import os
import re
import datetime as dt

from config import CARPETA_EXPORT, TIPO_JUR
from negocio.validaciones import fmt_fecha, fmt_fecha_hora
from negocio.recursividad import suma_dv, contar_dv, monto_en_letras
from exportacion import formatos
from exportacion.excel import escribir_xlsx
from exportacion.pdf import documento_pdf, boleta_sunat_pdf

# formato visible -> extensión
FORMATOS = {"PDF": "pdf", "Excel": "xlsx", "CSV": "csv", "TXT": "txt", "JSON": "json", "HTML": "html", "XML": "xml"}

ESCRITORES = {"pdf": documento_pdf, "xlsx": escribir_xlsx, "csv": formatos.escribir_csv,
              "txt": formatos.escribir_txt, "json": formatos.escribir_json, "html": formatos.escribir_html,
              "xml": formatos.escribir_xml}


def _ruta(nombre_base, ext, carpeta):
    os.makedirs(carpeta, exist_ok=True)
    seguro = re.sub(r"[^A-Za-z0-9_-]", "_", nombre_base)[:60]
    sello = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(carpeta, f"{seguro}_{sello}.{ext}")


def exportar(doc, formato, nombre_base, carpeta=CARPETA_EXPORT):
    """Guarda el documento en UN formato (el que eligió el usuario). Devuelve la ruta."""
    ext = FORMATOS.get(formato, formato)
    if ext not in ESCRITORES:
        raise ValueError("Formato no soportado.")
    ruta = _ruta(nombre_base, ext, carpeta)
    ESCRITORES[ext](doc, ruta)
    return ruta


# ============================================================================ documentos
def doc_registro(pedidos):
    columnas = ["Código", "Registrado", "Tipo", "Cliente", "DNI", "RUC", "Razón social", "Teléfono",
                "Departamento", "Dirección", "Producto", "Cantidad", "Precio unit. (S/)", "Importe (S/)",
                "Entrega", "Estado"]
    filas = [[p["codigo"], fmt_fecha_hora(p["creado"]), p["tipo"], p["nombre"], p["dni"], p["ruc"] or "",
              p["razon_social"] or "", p["telefono"], p["departamento"], p["direccion"], p["producto"],
              p["cantidad"], float(p["precio"]), float(p["importe"]), fmt_fecha(p["fecha_entrega"]), p["estado"]]
             for p in pedidos]
    return {"titulo": "CERVECERÍA CAJACHA", "subtitulo": "Registro completo de pedidos",
            "cabecera": [("Generado", fmt_fecha_hora(dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))),
                         ("Total de pedidos", len(pedidos))],
            "columnas": columnas, "filas": filas, "numericas": [11, 12, 13],
            "totales": [("Pedidos pendientes", contar_dv(pedidos, lambda p: p["estado"] == "Pendiente")),
                        ("Unidades pedidas", suma_dv([p["cantidad"] for p in pedidos])),
                        ("Importe total (S/)", float(round(suma_dv([p["importe"] for p in pedidos]), 2)))],
            "vista_corta": [0, 3, 4, 10, 11, 14, 15]}


def doc_pedido(p):
    cab = [("Código", p["codigo"]), ("Registrado", fmt_fecha_hora(p["creado"])), ("Estado", p["estado"]),
           ("Tipo de cliente", p["tipo"])]
    if p["tipo"] == TIPO_JUR:
        cab += [("Razón social", p["razon_social"] or ""), ("RUC", p["ruc"] or "")]
    cab += [("Cliente", p["nombre"]), ("DNI", p["dni"]), ("Teléfono", p["telefono"]),
            ("Departamento", p["departamento"]), ("Dirección", p["direccion"]),
            ("Fecha de entrega", fmt_fecha(p["fecha_entrega"]))]
    return {"titulo": "CERVECERÍA CAJACHA", "subtitulo": f"Detalle del pedido {p['codigo']}", "cabecera": cab,
            "columnas": ["Producto", "Cantidad", "Precio unit. (S/)", "Importe (S/)"],
            "filas": [[p["producto"], p["cantidad"], float(p["precio"]), float(p["importe"])]],
            "numericas": [1, 2, 3], "totales": [("Total (S/)", float(p["importe"]))]}


def doc_boleta(venta, detalle):
    cab = [("Boleta de venta electrónica", venta["serie_numero"]),
           ("Fecha de emisión", fmt_fecha_hora(venta["fecha"]))]
    if venta["tipo"] == TIPO_JUR:
        cab += [("Razón social", venta["razon_social"] or ""), ("RUC", venta["ruc"] or "")]
    cab += [("Cliente", venta["cliente"]), ("DNI", venta["dni"]), ("Moneda", "SOLES"),
            ("Atendido por", venta["usuario"])]
    if venta.get("codigo_pedido"):
        cab.append(("Pedido atendido", venta["codigo_pedido"]))
    filas = [[d["cantidad"], "UND", d["descripcion"], float(d["precio"]), float(d["importe"])] for d in detalle]
    return {"titulo": "CERVECERÍA CAJACHA", "subtitulo": "BOLETA DE VENTA ELECTRÓNICA", "cabecera": cab,
            "columnas": ["Cant.", "Unidad", "Descripción", "P. unitario (S/)", "Importe (S/)"], "filas": filas,
            "numericas": [0, 3, 4],
            "totales": [("Op. gravada (S/)", float(venta["subtotal"])), ("IGV 18 % (S/)", float(venta["igv"])),
                        ("Importe total (S/)", float(venta["total"])), ("SON", monto_en_letras(venta["total"]))]}


def exportar_boleta(venta, detalle, formato="PDF", carpeta=CARPETA_EXPORT, pedido_codigo=None):
    """PDF -> modelo SUNAT. Otros formatos -> documento general con los mismos datos."""
    ext = FORMATOS.get(formato, formato)
    nombre = f"boleta_{venta['serie_numero']}"
    if ext == "pdf":
        ruta = _ruta(nombre, "pdf", carpeta)
        datos = dict(venta, fecha_texto=fmt_fecha_hora(venta["fecha"]),
                     pedido_codigo=pedido_codigo or venta.get("codigo_pedido"))
        boleta_sunat_pdf(datos, detalle, monto_en_letras(venta["total"]), ruta)
        return ruta
    return exportar(doc_boleta(venta, detalle), ext, nombre, carpeta)
