# -*- coding: utf-8 -*-
"""
CAPA DE EXPORTACIÓN - PDF escrito a mano (sin librerías externas).
- Lienzo: dibuja textos, líneas y rectángulos en páginas A4.
- documento_pdf: cualquier documento con tabla (detalle de pedido, registro, etc.).
- boleta_sunat_pdf: boleta de venta electrónica con la distribución del modelo SUNAT.
"""
import hashlib

from config import EMPRESA, IGV
from exportacion.metricas import HELVETICA, HELVETICA_BOLD
from exportacion.formatos import celda

A4 = (595, 842)
AMBAR = (0.718, 0.475, 0.122)
GRIS = (0.93, 0.93, 0.93)
NEGRO = (0, 0, 0)
BLANCO = (1, 1, 1)


def _bytes(texto):
    b = str(texto).encode("cp1252", "replace")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


class Lienzo:
    def __init__(self, tamano=A4):
        self.ancho_pag, self.alto_pag = tamano
        self.paginas = []
        self.nueva_pagina()

    def nueva_pagina(self):
        self.ops = []
        self.paginas.append(self.ops)

    # ---- medidas ----
    @staticmethod
    def ancho(texto, tam=9, negrita=False):
        tabla = HELVETICA_BOLD if negrita else HELVETICA
        total = 0
        for b in str(texto).encode("cp1252", "replace"):
            total += tabla[b - 32] if 32 <= b <= 255 else 500
        return total * tam / 1000

    def recortar(self, texto, maximo, tam=9, negrita=False):
        texto = str(texto)
        if self.ancho(texto, tam, negrita) <= maximo:
            return texto
        while texto and self.ancho(texto + "...", tam, negrita) > maximo:
            texto = texto[:-1]
        return texto + "..."

    def partir(self, texto, maximo, tam=9, negrita=False):
        """Divide un texto largo en varias líneas que entran en 'maximo'."""
        lineas, actual = [], ""
        for palabra in str(texto).split():
            prueba = (actual + " " + palabra).strip()
            if self.ancho(prueba, tam, negrita) <= maximo or not actual:
                actual = prueba
            else:
                lineas.append(actual)
                actual = palabra
        if actual:
            lineas.append(actual)
        return lineas or [""]

    # ---- dibujo ----
    def texto(self, x, y, texto, tam=9, negrita=False, alinear="izq", color=NEGRO):
        w = self.ancho(texto, tam, negrita)
        if alinear == "der":
            x -= w
        elif alinear == "centro":
            x -= w / 2
        fuente = "F2" if negrita else "F1"
        self.ops.append(b"%.3f %.3f %.3f rg BT /%s %.1f Tf %.2f %.2f Td (" % (
            color[0], color[1], color[2], fuente.encode(), tam, x, y) + _bytes(texto) + b") Tj ET")

    def linea(self, x1, y1, x2, y2, grosor=0.6, color=NEGRO):
        self.ops.append(b"%.3f %.3f %.3f RG %.2f w %.2f %.2f m %.2f %.2f l S" % (
            color[0], color[1], color[2], grosor, x1, y1, x2, y2))

    def rect(self, x, y, w, h, relleno=None, borde=NEGRO, grosor=0.6):
        if relleno:
            self.ops.append(b"%.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f" % (
                relleno[0], relleno[1], relleno[2], x, y, w, h))
        if borde:
            self.ops.append(b"%.3f %.3f %.3f RG %.2f w %.2f %.2f %.2f %.2f re S" % (
                borde[0], borde[1], borde[2], grosor, x, y, w, h))

    # ---- archivo ----
    def guardar(self, ruta):
        objetos = {1: b"<< /Type /Catalog /Pages 2 0 R >>",
                   3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
                   4: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"}
        ids = []
        for n, ops in enumerate(self.paginas):
            id_cont, id_pag = 5 + 2 * n, 6 + 2 * n
            flujo = b"\n".join(ops)
            objetos[id_cont] = b"<< /Length %d >>\nstream\n" % len(flujo) + flujo + b"\nendstream"
            objetos[id_pag] = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R "
                               b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>"
                               % (self.ancho_pag, self.alto_pag, id_cont))
            ids.append(id_pag)
        objetos[2] = (b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % i for i in ids)
                      + b"] /Count %d >>" % len(ids))
        salida, offsets = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), {}
        for num in sorted(objetos):
            offsets[num] = len(salida)
            salida += b"%d 0 obj\n" % num + objetos[num] + b"\nendobj\n"
        xref, total = len(salida), max(objetos) + 1
        salida += b"xref\n0 %d\n0000000000 65535 f \n" % total
        for num in range(1, total):
            salida += b"%010d 00000 n \n" % offsets[num]
        salida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (total, xref)
        with open(ruta, "wb") as f:
            f.write(salida)


# ============================================================================ documento general
def documento_pdf(doc, ruta):
    columnas, filas = doc["columnas"], doc["filas"]
    horizontal = len(columnas) > 7
    lz = Lienzo((842, 595) if horizontal else A4)
    m, ancho_util = 36, lz.ancho_pag - 72
    numericas = set(doc.get("numericas", []))

    # ancho de cada columna según el texto más largo (con tope)
    medidas = []
    for i, c in enumerate(columnas):
        largo = max([lz.ancho(c, 8, True)] + [lz.ancho(celda(f[i]), 8) for f in filas[:300]])
        medidas.append(min(max(largo + 8, 30), 220))
    escala = ancho_util / sum(medidas)
    anchos = [w * escala for w in medidas]

    def encabezado_pagina():
        lz.rect(0, lz.alto_pag - 58, lz.ancho_pag, 58, relleno=AMBAR, borde=None)
        lz.texto(m, lz.alto_pag - 30, doc["titulo"], 16, True, color=BLANCO)
        lz.texto(m, lz.alto_pag - 47, doc.get("subtitulo", ""), 10, color=BLANCO)
        lz.texto(lz.ancho_pag - m, lz.alto_pag - 30, EMPRESA["razon_social"], 9, True, "der", BLANCO)
        lz.texto(lz.ancho_pag - m, lz.alto_pag - 43, f"RUC {EMPRESA['ruc']}", 9, False, "der", BLANCO)
        return lz.alto_pag - 80

    def encabezado_tabla(y):
        lz.rect(m, y - 4, ancho_util, 16, relleno=AMBAR, borde=None)
        x = m
        for i, c in enumerate(columnas):
            if i in numericas:
                lz.texto(x + anchos[i] - 4, y + 1, lz.recortar(c, anchos[i] - 6, 8, True), 8, True, "der", BLANCO)
            else:
                lz.texto(x + 3, y + 1, lz.recortar(c, anchos[i] - 6, 8, True), 8, True, color=BLANCO)
            x += anchos[i]
        return y - 16

    y = encabezado_pagina()
    mitad = (len(doc["cabecera"]) + 1) // 2
    for n, (k, v) in enumerate(doc["cabecera"]):
        x = m if n < mitad else m + ancho_util / 2
        yy = y - (n if n < mitad else n - mitad) * 14
        lz.texto(x, yy, f"{k}:", 9, True)
        lz.texto(x + 105, yy, lz.recortar(celda(v), ancho_util / 2 - 112, 9), 9)
    y -= mitad * 14 + 12
    y = encabezado_tabla(y)
    for n, f in enumerate(filas):
        if y < 70:
            lz.nueva_pagina()
            y = encabezado_tabla(encabezado_pagina())
        if n % 2:
            lz.rect(m, y - 4, ancho_util, 14, relleno=GRIS, borde=None)
        x = m
        for i, v in enumerate(f):
            t = lz.recortar(celda(v), anchos[i] - 6, 8)
            if i in numericas:
                lz.texto(x + anchos[i] - 4, y, t, 8, alinear="der")
            else:
                lz.texto(x + 3, y, t, 8)
            x += anchos[i]
        y -= 14
    lz.linea(m, y + 8, m + ancho_util, y + 8)
    y -= 8
    for k, v in doc["totales"]:
        if y < 50:
            lz.nueva_pagina()
            y = encabezado_pagina()
        lz.texto(m + ancho_util - 90, y, f"{k}:", 9, True, "der")
        lz.texto(m + ancho_util, y, celda(v), 9, True, "der")
        y -= 14
    total = len(lz.paginas)
    for n, ops in enumerate(lz.paginas, start=1):
        lz.ops = ops
        lz.texto(lz.ancho_pag / 2, 22, f"Página {n} de {total}", 8, alinear="centro", color=(0.4, 0.4, 0.4))
    lz.guardar(ruta)


# ============================================================================ boleta modelo SUNAT
def boleta_sunat_pdf(venta, detalle, letras, ruta):
    """Distribución de la representación impresa de una boleta electrónica SUNAT."""
    lz = Lienzo(A4)
    m, der = 36, 559
    serie_numero = venta["serie_numero"]
    juridica = venta["tipo"] == "Jurídica"

    def cabecera():
        # emisor (izquierda)
        lz.texto(m, 800, EMPRESA["nombre_comercial"].upper(), 18, True, color=AMBAR)
        lz.texto(m, 784, EMPRESA["razon_social"], 9, True)
        lz.texto(m, 771, EMPRESA["direccion"], 8)
        lz.texto(m, 760, EMPRESA["ciudad"], 8)
        lz.texto(m, 749, f"Teléfono: {EMPRESA['telefono']}   Correo: {EMPRESA['correo']}", 8)
        # recuadro del comprobante (derecha)
        lz.rect(370, 728, der - 370, 82, borde=NEGRO, grosor=1.2)
        cx = (370 + der) / 2
        lz.texto(cx, 790, f"R.U.C. N.º {EMPRESA['ruc']}", 11, True, "centro")
        lz.rect(370, 760, der - 370, 22, relleno=GRIS, borde=None)
        lz.texto(cx, 767, "BOLETA DE VENTA ELECTRÓNICA", 10, True, "centro")
        lz.texto(cx, 739, serie_numero, 12, True, "centro")

    def datos_cliente():
        lz.rect(m, 640, der - m, 76, borde=NEGRO)
        etiquetas = [("Fecha de emisión", venta["fecha_texto"]),
                     ("Señor(es)", venta["razon_social"] if juridica and venta["razon_social"] else venta["cliente"]),
                     ("RUC" if juridica else "DNI", venta["ruc"] if juridica and venta["ruc"] else venta["dni"]),
                     ("Dirección", venta.get("direccion") or "-")]
        y = 702
        for k, v in etiquetas:
            lz.texto(m + 8, y, f"{k}:", 8, True)
            lz.texto(m + 95, y, lz.recortar(v, 250, 8), 8)
            y -= 15
        derecha = [("Tipo de moneda", "SOLES"), ("Forma de pago", "Contado"),
                   ("Atendido por", venta["usuario"])]
        if juridica:
            derecha.append(("Representante", f"{venta['cliente']} (DNI {venta['dni']})"))
        y = 702
        for k, v in derecha:
            lz.texto(370, y, f"{k}:", 8, True)
            lz.texto(445, y, lz.recortar(v, der - 450, 8), 8)
            y -= 15

    # columnas de la tabla: (título, ancho, alineación)
    cols = [("Cant.", 38, "der"), ("Unidad", 42, "centro"), ("Código", 44, "centro"),
            ("Descripción", 205, "izq"), ("V. unitario", 64, "der"), ("P. unitario", 64, "der"),
            ("Importe", 66, "der")]

    def encabezado_tabla(y):
        lz.rect(m, y - 5, der - m, 18, relleno=GRIS, borde=NEGRO)
        x = m
        for titulo, w, al in cols:
            pos = {"izq": x + 4, "centro": x + w / 2, "der": x + w - 4}[al]
            lz.texto(pos, y + 1, titulo, 8, True, al)
            x += w
        return y - 18

    cabecera()
    datos_cliente()
    y = encabezado_tabla(615)
    for it in detalle:
        lineas = lz.partir(it["descripcion"], cols[3][1] - 8, 8)
        alto = 13 * len(lineas)
        if y - alto < 190:
            lz.texto(der, y - 4, "Continúa en la siguiente página...", 7, alinear="der")
            lz.nueva_pagina()
            cabecera()
            y = encabezado_tabla(700)
        valores = [str(it["cantidad"]), "UND", f"P{it.get('producto_id') or 0:04d}", None,
                   f"{it['precio'] / (1 + IGV):.2f}", f"{it['precio']:.2f}", f"{it['importe']:.2f}"]
        x = m
        for (titulo, w, al), v in zip(cols, valores):
            if v is None:
                for k, l in enumerate(lineas):
                    lz.texto(x + 4, y - 13 * k, l, 8)
            else:
                pos = {"izq": x + 4, "centro": x + w / 2, "der": x + w - 4}[al]
                lz.texto(pos, y, v, 8, alinear=al)
            x += w
        y -= alto
        lz.linea(m, y + 8, der, y + 8, 0.3, (0.6, 0.6, 0.6))

    # totales
    y_tot = y - 22
    lz.texto(m, y_tot, "SON:", 8, True)
    for k, l in enumerate(lz.partir(letras, 280, 8)):
        lz.texto(m + 28, y_tot - 12 * k, l, 8)
    filas_tot = [("Op. gravada", venta["subtotal"]), ("Op. exonerada", 0.0), ("Op. inafecta", 0.0),
                 (f"IGV ({round(IGV * 100)} %)", venta["igv"]), ("IMPORTE TOTAL", venta["total"])]
    lz.rect(390, y_tot - 12 * len(filas_tot) - 4, der - 390, 12 * len(filas_tot) + 14, borde=NEGRO)
    yy = y_tot
    for k, v in filas_tot:
        negrita = k == "IMPORTE TOTAL"
        lz.texto(398, yy, k, 8, negrita)
        lz.texto(der - 8, yy, f"S/ {v:,.2f}", 8, negrita, "der")
        yy -= 12

    # pie
    resumen = hashlib.sha256(f"{EMPRESA['ruc']}|{serie_numero}|{venta['total']:.2f}|{venta['fecha']}".encode(
        "utf-8")).hexdigest()[:28].upper()
    lz.linea(m, 92, der, 92, 0.5)
    lz.texto(m, 78, "Representación impresa de la BOLETA DE VENTA ELECTRÓNICA.", 8, True)
    lz.texto(m, 66, f"Resumen: {resumen}", 7)
    if venta.get("pedido_codigo"):
        lz.texto(m, 54, f"Pedido atendido: {venta['pedido_codigo']}", 7)
    lz.texto(der, 54, "Gracias por su compra.", 8, True, "der", AMBAR)
    total = len(lz.paginas)
    for n, ops in enumerate(lz.paginas, start=1):
        lz.ops = ops
        lz.texto(der, 24, f"Página {n} de {total}", 7, alinear="der", color=(0.4, 0.4, 0.4))
    lz.guardar(ruta)
