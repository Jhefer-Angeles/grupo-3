# -*- coding: utf-8 -*-
"""
CAPA DE EXPORTACIÓN - formatos de texto (TXT, CSV, JSON, HTML, XML).
Todos reciben el mismo 'documento' (diccionario) y lo escriben en UTF-8.
"""
import csv
import json
import html
import xml.etree.ElementTree as ET

from config import CODIFICACION


def celda(valor):
    """Formato de una celda para mostrar: decimales con 2 cifras."""
    if isinstance(valor, float):
        return f"{valor:.2f}"
    return "" if valor is None else str(valor)


def texto_plano(doc, ancho=110, tope=28):
    cols = doc["columnas"]
    idx = doc.get("vista_corta") or list(range(len(cols)))

    def corto(x):
        s = celda(x)
        return s if len(s) <= tope else s[:tope - 1] + "."

    enc = [cols[i] for i in idx]
    filas = [[corto(f[i]) for i in idx] for f in doc["filas"]]
    anchos = [max([len(enc[j])] + [len(f[j]) for f in filas]) for j in range(len(enc))]
    lin = [doc["titulo"].center(ancho), str(doc.get("subtitulo", "")).center(ancho), "=" * ancho]
    lin += [f"{k}: {celda(v)}" for k, v in doc["cabecera"]]
    if enc:
        lin += ["-" * ancho, "  ".join(enc[j].ljust(anchos[j]) for j in range(len(enc))),
                "  ".join("-" * anchos[j] for j in range(len(enc)))]
        lin += ["  ".join(f[j].ljust(anchos[j]) for j in range(len(enc))) for f in filas]
    lin.append("-" * ancho)
    lin += [f"{k}: {celda(v)}" for k, v in doc["totales"]]
    lin.append("=" * ancho)
    return "\n".join(lin)


def escribir_txt(doc, ruta):
    with open(ruta, "w", encoding=CODIFICACION) as f:
        f.write(texto_plano(doc) + "\n")


def _seguro_csv(x):
    """Evita fórmulas peligrosas al abrir el CSV en Excel (=, +, -, @)."""
    s = celda(x)
    if s[:1] in ("=", "+", "@", "\t", "\r") or (s[:1] == "-" and not s[1:2].isdigit()):
        return "'" + s
    return s


def escribir_csv(doc, ruta):
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:      # BOM: Excel respeta las tildes
        w = csv.writer(f, delimiter=";")
        w.writerow([doc["titulo"]])
        w.writerow([doc.get("subtitulo", "")])
        for k, v in doc["cabecera"]:
            w.writerow([k, _seguro_csv(v)])
        w.writerow([])
        w.writerow(doc["columnas"])
        for fila in doc["filas"]:
            w.writerow([_seguro_csv(c) for c in fila])
        w.writerow([])
        for k, v in doc["totales"]:
            w.writerow([k, _seguro_csv(v)])


def escribir_json(doc, ruta):
    datos = {"titulo": doc["titulo"], "subtitulo": doc.get("subtitulo", ""),
             "cabecera": {str(k): v for k, v in doc["cabecera"]},
             "detalle": [dict(zip(doc["columnas"], fila)) for fila in doc["filas"]],
             "totales": {str(k): v for k, v in doc["totales"]}}
    with open(ruta, "w", encoding=CODIFICACION) as f:
        json.dump(datos, f, ensure_ascii=False, indent=2, default=str)


CSS = ("body{font-family:Arial,sans-serif;margin:24px;color:#222}h1{color:#B7791F;margin-bottom:0}"
       "table{border-collapse:collapse;width:100%;margin:12px 0}"
       "th,td{border:1px solid #ccc;padding:6px 8px;text-align:left;font-size:13px}"
       "th{background:#B7791F;color:#fff}.tot{text-align:right;font-weight:bold}")


def escribir_html(doc, ruta):
    e = html.escape
    p = ["<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'><title>", e(doc["titulo"]),
         "</title><style>", CSS, "</style></head><body><h1>", e(doc["titulo"]), "</h1><h3>",
         e(str(doc.get("subtitulo", ""))), "</h3>"]
    p += [f"<p><b>{e(str(k))}:</b> {e(celda(v))}</p>" for k, v in doc["cabecera"]]
    p.append("<table><tr>" + "".join(f"<th>{e(str(c))}</th>" for c in doc["columnas"]) + "</tr>")
    for fila in doc["filas"]:
        p.append("<tr>" + "".join(f"<td>{e(celda(c))}</td>" for c in fila) + "</tr>")
    p.append("</table>")
    p += [f"<p class='tot'>{e(str(k))}: {e(celda(v))}</p>" for k, v in doc["totales"]]
    p.append("</body></html>")
    with open(ruta, "w", encoding=CODIFICACION) as f:
        f.write("".join(p))


def escribir_xml(doc, ruta):
    raiz = ET.Element("documento", titulo=str(doc["titulo"]), subtitulo=str(doc.get("subtitulo", "")))
    cab = ET.SubElement(raiz, "cabecera")
    for k, v in doc["cabecera"]:
        ET.SubElement(cab, "dato", nombre=str(k)).text = celda(v)
    det = ET.SubElement(raiz, "detalle")
    for fila in doc["filas"]:
        fe = ET.SubElement(det, "fila")
        for col, c in zip(doc["columnas"], fila):
            ET.SubElement(fe, "campo", nombre=str(col)).text = celda(c)
    tot = ET.SubElement(raiz, "totales")
    for k, v in doc["totales"]:
        ET.SubElement(tot, "total", nombre=str(k)).text = celda(v)
    arbol = ET.ElementTree(raiz)
    if hasattr(ET, "indent"):
        ET.indent(arbol)
    arbol.write(ruta, encoding=CODIFICACION, xml_declaration=True)
