# -*- coding: utf-8 -*-
"""
CAPA DE EXPORTACIÓN - Excel (.xlsx) escrito a mano.
Un .xlsx es un ZIP con archivos XML; se arma solo con zipfile, así no depende de librerías externas.
Incluye: título, datos de cabecera, encabezados con color, filtro, panel fijo y totales.
"""
import re
import zipfile
from xml.sax.saxutils import escape

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CONTROL = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")

TIPOS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
         '<Default Extension="xml" ContentType="application/xml"/>'
         '<Override PartName="/xl/workbook.xml" '
         'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
         '<Override PartName="/xl/worksheets/sheet1.xml" '
         'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
         '<Override PartName="/xl/styles.xml" '
         'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
         '</Types>')

RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
        'officeDocument" Target="xl/workbook.xml"/></Relationships>')

RELS_LIBRO = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
              'relationships/worksheet" Target="worksheets/sheet1.xml"/>'
              '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
              'relationships/styles" Target="styles.xml"/></Relationships>')

# estilos: 0 normal | 1 título | 2 encabezado | 3 texto con borde | 4 decimal con borde
#          5 etiqueta en negrita | 6 entero con borde | 7 decimal en negrita
ESTILOS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           f'<styleSheet xmlns="{NS}">'
           '<fonts count="4">'
           '<font><sz val="11"/><name val="Calibri"/></font>'
           '<font><b/><sz val="11"/><name val="Calibri"/></font>'
           '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
           '<font><b/><sz val="16"/><color rgb="FFB7791F"/><name val="Calibri"/></font>'
           '</fonts>'
           '<fills count="3"><fill><patternFill patternType="none"/></fill>'
           '<fill><patternFill patternType="gray125"/></fill>'
           '<fill><patternFill patternType="solid"><fgColor rgb="FFB7791F"/><bgColor indexed="64"/>'
           '</patternFill></fill></fills>'
           '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>'
           '<border><left style="thin"><color rgb="FFBFBFBF"/></left><right style="thin"><color rgb="FFBFBFBF"/>'
           '</right><top style="thin"><color rgb="FFBFBFBF"/></top><bottom style="thin"><color rgb="FFBFBFBF"/>'
           '</bottom><diagonal/></border></borders>'
           '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
           '<cellXfs count="8">'
           '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
           '<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
           '<xf numFmtId="0" fontId="2" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" '
           'applyBorder="1"/>'
           '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/>'
           '<xf numFmtId="4" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
           '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
           '<xf numFmtId="1" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
           '<xf numFmtId="4" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>'
           '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
           '</styleSheet>')


def _col(n):
    """0 -> A, 25 -> Z, 26 -> AA (recursivo)."""
    return _col(n // 26 - 1) + chr(65 + n % 26) if n >= 26 else chr(65 + n)


def _texto(ref, valor, estilo):
    t = escape(CONTROL.sub("", str(valor)))
    return f'<c r="{ref}" t="inlineStr" s="{estilo}"><is><t xml:space="preserve">{t}</t></is></c>'


def _celda(ref, valor, estilo_texto=3):
    if isinstance(valor, bool) or valor is None:
        return _texto(ref, "" if valor is None else valor, estilo_texto)
    if isinstance(valor, int):
        return f'<c r="{ref}" s="{6 if estilo_texto == 3 else estilo_texto}"><v>{valor}</v></c>'
    if isinstance(valor, float):
        return f'<c r="{ref}" s="4"><v>{valor:.2f}</v></c>'
    return _texto(ref, valor, estilo_texto)


def escribir_xlsx(doc, ruta, hoja="Datos"):
    filas_xml, anchos = [], [len(str(c)) for c in doc["columnas"]]
    n = 0

    def fila(celdas):
        nonlocal n
        n += 1
        filas_xml.append(f'<row r="{n}">' + "".join(c(n) for c in celdas) + "</row>")

    fila([lambda r: _texto(f"A{r}", doc["titulo"], 1)])
    fila([lambda r: _texto(f"A{r}", doc.get("subtitulo", ""), 5)])
    for k, v in doc["cabecera"]:
        fila([lambda r, k=k: _texto(f"A{r}", k, 5), lambda r, v=v: _celda(f"B{r}", v, 0)])
    fila([])
    fila_enc = n + 1
    fila([lambda r, i=i, c=c: _texto(f"{_col(i)}{r}", c, 2) for i, c in enumerate(doc["columnas"])])
    for datos in doc["filas"]:
        for i, v in enumerate(datos):
            if i < len(anchos):
                anchos[i] = max(anchos[i], len(f"{v:.2f}" if isinstance(v, float) else str(v or "")))
        fila([lambda r, i=i, v=v: _celda(f"{_col(i)}{r}", v) for i, v in enumerate(datos)])
    ultima = n
    fila([])
    for k, v in doc["totales"]:
        estilo_v = (lambda r, v=v: f'<c r="B{r}" s="7"><v>{v:.2f}</v></c>') if isinstance(v, float) \
            else (lambda r, v=v: _celda(f"B{r}", v, 5))
        fila([lambda r, k=k: _texto(f"A{r}", k, 5), estilo_v])

    ancho_a = max([anchos[0] if anchos else 10] + [len(str(k)) for k, _ in doc["cabecera"] + doc["totales"]])
    if anchos:
        anchos[0] = ancho_a
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{min(max(a, 8), 45) + 2}" customWidth="1"/>'
                   for i, a in enumerate(anchos))
    ref_filtro = f"A{fila_enc}:{_col(max(len(doc['columnas']) - 1, 0))}{max(ultima, fila_enc)}"
    hoja_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<worksheet xmlns="{NS}" xmlns:r="{NS_R}">'
                f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="{fila_enc}" '
                f'topLeftCell="A{fila_enc + 1}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
                f'<cols>{cols}</cols><sheetData>{"".join(filas_xml)}</sheetData>'
                f'<autoFilter ref="{ref_filtro}"/></worksheet>')
    nombre_hoja = escape(re.sub(r"[\[\]\*\?/\\:]", "", hoja)[:31] or "Datos", {'"': "&quot;"})
    libro = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             f'<workbook xmlns="{NS}" xmlns:r="{NS_R}"><sheets>'
             f'<sheet name="{nombre_hoja}" sheetId="1" r:id="rId1"/></sheets>'
             '</workbook>')
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", TIPOS)
        z.writestr("_rels/.rels", RELS)
        z.writestr("xl/workbook.xml", libro)
        z.writestr("xl/_rels/workbook.xml.rels", RELS_LIBRO)
        z.writestr("xl/styles.xml", ESTILOS)
        z.writestr("xl/worksheets/sheet1.xml", hoja_xml)
