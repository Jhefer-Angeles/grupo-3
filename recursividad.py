# -*- coding: utf-8 -*-
"""
CAPA DE NEGOCIO - recursividad (tema 7).
Todas las funciones parten un problema grande en partes más pequeñas (divide y vencerás).
Cada una tiene su caso base y su caso recursivo; al partir por mitades la profundidad es log2(n),
así que nunca se llega al límite de recursión de Python.
"""
from negocio.validaciones import normalizar


def suma_dv(valores, ini=0, fin=None):
    """Suma recursiva por mitades."""
    if fin is None:
        fin = len(valores)
    if fin - ini <= 0:                       # caso base: nada que sumar
        return 0
    if fin - ini == 1:                       # caso base: un solo elemento
        return valores[ini]
    medio = (ini + fin) // 2
    return suma_dv(valores, ini, medio) + suma_dv(valores, medio, fin)


def contar_dv(lista, condicion, ini=0, fin=None):
    """Cuenta recursivamente cuántos elementos cumplen la condición."""
    if fin is None:
        fin = len(lista)
    if fin - ini <= 0:
        return 0
    if fin - ini == 1:
        return 1 if condicion(lista[ini]) else 0
    medio = (ini + fin) // 2
    return contar_dv(lista, condicion, ini, medio) + contar_dv(lista, condicion, medio, fin)


def filtrar_rec(filas, coincide, ini=0, fin=None):
    """Filtra recursivamente por mitades las filas que cumplen 'coincide'."""
    if fin is None:
        fin = len(filas)
    if fin - ini <= 0:
        return []
    if fin - ini == 1:
        return [filas[ini]] if coincide(filas[ini]) else []
    medio = (ini + fin) // 2
    return filtrar_rec(filas, coincide, ini, medio) + filtrar_rec(filas, coincide, medio, fin)


def _mezclar(izq, der, clave, descendente):
    resultado, i, j = [], 0, 0
    while i < len(izq) and j < len(der):
        a, b = clave(izq[i]), clave(der[j])
        tomar_izq = (a >= b) if descendente else (a <= b)
        if tomar_izq:
            resultado.append(izq[i])
            i += 1
        else:
            resultado.append(der[j])
            j += 1
    return resultado + izq[i:] + der[j:]


def ordenar_mezcla(lista, clave=lambda x: x, descendente=False):
    """Merge sort recursivo: ordena la mitad izquierda, la derecha y luego las mezcla."""
    if len(lista) <= 1:                      # caso base: ya está ordenada
        return list(lista)
    medio = len(lista) // 2
    izq = ordenar_mezcla(lista[:medio], clave, descendente)
    der = ordenar_mezcla(lista[medio:], clave, descendente)
    return _mezclar(izq, der, clave, descendente)


def buscar_binaria_rec(filas, objetivo, ini, fin, campo="id"):
    """Búsqueda binaria recursiva (la lista debe estar ordenada por 'campo')."""
    if ini > fin:                            # caso base: no existe
        return -1
    medio = (ini + fin) // 2
    actual = filas[medio][campo]
    if actual == objetivo:                   # caso base: encontrado
        return medio
    if objetivo < actual:
        return buscar_binaria_rec(filas, objetivo, ini, medio - 1, campo)
    return buscar_binaria_rec(filas, objetivo, medio + 1, fin, campo)


def coincide_busqueda(fila, consulta, campos):
    """True si TODAS las palabras buscadas aparecen dentro de alguno de los campos.
    Sirve para partes del nombre: 'teo' encuentra a 'Mateo'; '4000' encuentra DNI que contienen 4000."""
    base = normalizar(" ".join(str(fila.get(c) or "") for c in campos))
    return all(palabra in base for palabra in normalizar(consulta).split())


# ------------------------------------------------------------------ número a letras (para la boleta)
UNIDADES = ["", "UNO", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE", "OCHO", "NUEVE", "DIEZ", "ONCE",
            "DOCE", "TRECE", "CATORCE", "QUINCE", "DIECISÉIS", "DIECISIETE", "DIECIOCHO", "DIECINUEVE",
            "VEINTE", "VEINTIUNO", "VEINTIDÓS", "VEINTITRÉS", "VEINTICUATRO", "VEINTICINCO", "VEINTISÉIS",
            "VEINTISIETE", "VEINTIOCHO", "VEINTINUEVE"]
DECENAS = ["", "", "", "TREINTA", "CUARENTA", "CINCUENTA", "SESENTA", "SETENTA", "OCHENTA", "NOVENTA"]
CENTENAS = ["", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS", "QUINIENTOS", "SEISCIENTOS",
            "SETECIENTOS", "OCHOCIENTOS", "NOVECIENTOS"]


def _apocope(texto):
    """'VEINTIUNO MIL' se dice 'VEINTIÚN MIL' y 'TREINTA Y UNO MIL' se dice 'TREINTA Y UN MIL'."""
    if texto.endswith("VEINTIUNO"):
        return texto[:-9] + "VEINTIÚN"
    if texto.endswith("UNO"):
        return texto[:-3] + "UN"
    return texto


def numero_a_letras(n):
    """Convierte un entero (0 a 999 999 999) a letras de forma recursiva."""
    if n == 0:
        return "CERO"
    if n < 30:
        return UNIDADES[n]
    if n < 100:
        d, u = divmod(n, 10)
        return DECENAS[d] + ("" if u == 0 else " Y " + UNIDADES[u])
    if n < 1000:
        c, r = divmod(n, 100)
        if n == 100:
            return "CIEN"
        return CENTENAS[c] + ("" if r == 0 else " " + numero_a_letras(r))
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        miles = "MIL" if m == 1 else _apocope(numero_a_letras(m)) + " MIL"
        return miles + ("" if r == 0 else " " + numero_a_letras(r))
    mi, r = divmod(n, 1_000_000)
    millones = "UN MILLÓN" if mi == 1 else _apocope(numero_a_letras(mi)) + " MILLONES"
    return millones + ("" if r == 0 else " " + numero_a_letras(r))


def monto_en_letras(monto):
    """179.5 -> 'CIENTO SETENTA Y NUEVE CON 50/100 SOLES'."""
    centimos = int(round(monto * 100))
    enteros, cent = divmod(centimos, 100)
    return f"{numero_a_letras(enteros)} CON {cent:02d}/100 SOLES"
