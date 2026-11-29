# -*- coding: utf-8 -*-
"""
CAPA DE NEGOCIO - árbol de problemas (tema 7).
Un problema grande (la tienda virtual) se divide en subproblemas cada vez más pequeños.
'resolver' recorre el árbol de forma recursiva: ejecuta la acción de un nodo y luego la de sus hijos.
"""
from errores import ErrorNegocio, ErrorBD


def resolver(nodo, ctx, nivel=0):
    bitacora = ctx.setdefault("bitacora", [])
    sangria = "    " * nivel
    bitacora.append(f"{sangria}> {nodo['nombre']}")
    try:
        accion = nodo.get("accion")
        if accion:
            accion(ctx)
        for hijo in nodo.get("hijos", []):          # caso recursivo
            resolver(hijo, ctx, nivel + 1)
    except (ErrorNegocio, ErrorBD) as e:            # caso base de error: se detiene todo
        if not ctx.get("fallo"):
            ctx["fallo"] = True
            bitacora.append(f"{sangria}  [FALLÓ] {e}")
        raise


def contar_nodos(nodo):
    """Cuenta los nodos del árbol de forma recursiva."""
    return 1 + sum(contar_nodos(h) for h in nodo.get("hijos", []))


ARBOL_PROBLEMAS = {"nombre": "Tienda virtual Cervecería Cajacha", "desc": "Problema principal", "hijos": [
    {"nombre": "1. Acceso seguro por roles", "desc": "Quién entra y qué puede ver", "hijos": [
        {"nombre": "1.1 Validar entrada", "desc": "Lista blanca de caracteres y tope de longitud"},
        {"nombre": "1.2 Crear cuentas", "desc": "Dueño (inicial), trabajadores (los crea el dueño), clientes"},
        {"nombre": "1.3 Iniciar sesión", "desc": "Consulta con parámetros, clave con hash y bloqueo"},
        {"nombre": "1.4 Permisos", "desc": "Cada servicio revisa el rol antes de actuar"}]},
    {"nombre": "2. Productos", "desc": "Catálogo y stock", "hijos": [
        {"nombre": "2.1 Presentaciones", "desc": "Botella 750 ml, lata 650 ml, vaso 500 ml, jarra 1 L, barril 20 L"},
        {"nombre": "2.2 Registrar y actualizar", "desc": "Precio y stock validados"}]},
    {"nombre": "3. Pedidos", "desc": "Alta, edición, búsqueda y orden", "hijos": [
        {"nombre": "3.1 Datos del cliente", "desc": "Natural o jurídica", "hijos": [
            {"nombre": "3.1.1 Persona natural", "desc": "DNI de 8 dígitos + nombres"},
            {"nombre": "3.1.2 Persona jurídica", "desc": "Primero razón social, luego RUC (10/15/20)"}]},
        {"nombre": "3.2 Código por departamento", "desc": "Ej. CAJ-76151565 (aleatorio y único)"},
        {"nombre": "3.3 Fecha por calendario", "desc": "Solo desde hoy hasta 1 año"},
        {"nombre": "3.4 Buscar", "desc": "Parte del nombre, DNI o código (filtro recursivo)"},
        {"nombre": "3.5 Ordenar", "desc": "Registro, entrega, nombre o código (merge sort recursivo)"}]},
    {"nombre": "4. Ventas", "desc": "Del pedido a la boleta", "hijos": [
        {"nombre": "4.1 Validar cliente", "desc": "Sin datos personales no se elige pedido"},
        {"nombre": "4.2 Validar carrito", "desc": "Existencia y stock"},
        {"nombre": "4.3 Calcular importes", "desc": "Suma recursiva, base e IGV 18 %"},
        {"nombre": "4.4 Guardar", "desc": "Venta, detalle y stock en una transacción"},
        {"nombre": "4.5 Boleta", "desc": "PDF modelo SUNAT u otro formato a elegir"}]},
    {"nombre": "5. Reportes", "desc": "Solo el dueño", "hijos": [
        {"nombre": "5.1 Registro completo", "desc": "Excel (.xlsx)"},
        {"nombre": "5.2 Pedido seleccionado", "desc": "PDF, Excel, CSV, TXT, JSON, HTML o XML"}]}]}
