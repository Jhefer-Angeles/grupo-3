# -*- coding: utf-8 -*-
"""
CAPA DE NEGOCIO - servicios.
Reglas del negocio y permisos. La interfaz nunca habla con la base de datos directamente:
siempre pasa por estos servicios, y cada servicio revisa el rol antes de actuar.
"""
import time
import secrets

from config import (TIPO_JUR, ROL_DUENO, ROL_TRABAJADOR, ROL_CLIENTE, DEPARTAMENTOS, PRESENTACIONES,
                    MAX_ITEMS, MAX_CANTIDAD, IGV, MAX_INTENTOS, BLOQUEO_SEG, EMPRESA, contenido_texto)
from errores import ErrorNegocio, ErrorPermiso
from negocio import validaciones as V
from negocio.seguridad import hashear_clave, verificar_clave, Sesion, requiere, enmascarar
from negocio.recursividad import suma_dv, filtrar_rec, ordenar_mezcla, coincide_busqueda
from negocio.arbol import resolver
from datos.repositorios import RepoUsuarios, RepoClientes, RepoProductos, RepoPedidos, RepoVentas, RepoTrabajadores


def _falla(msg):
    if msg:
        raise ErrorNegocio(msg)


def nombre_mostrar(fila):
    """Para persona jurídica se muestra la razón social; para natural, el nombre."""
    return (fila.get("razon_social") if fila.get("tipo") == TIPO_JUR else None) or fila.get("nombre") or ""


def descripcion_producto(p):
    return f"Cajacha {p['variedad']} - {p['presentacion']} {contenido_texto(p['contenido_ml'])}"


def numero_boleta(numero):
    return f"{EMPRESA['serie_boleta']}-{int(numero):08d}"


# ============================================================================ acceso
class ServicioAcceso:
    def __init__(self, repo_usuarios, repo_clientes, reloj=time.monotonic, repo_trabajadores=None):
        self.usuarios, self.clientes, self.reloj = repo_usuarios, repo_clientes, reloj
        self.trabajadores = repo_trabajadores
        self.fallos = {}                                     # usuario -> [intentos, bloqueado_hasta]

    def hay_dueno(self):
        return self.usuarios.existe_dueno()

    def _crear_usuario(self, usuario, clave, rol):
        _falla(V.v_usuario(usuario) or V.v_clave(clave))
        usuario = usuario.lower()
        if self.usuarios.por_nombre(usuario):
            raise ErrorNegocio("Ese usuario ya existe. Elija otro.")
        sal, h = hashear_clave(clave)
        return self.usuarios.crear(usuario, sal, h, rol)

    def crear_dueno(self, usuario, clave):
        if self.hay_dueno():
            raise ErrorPermiso("La cuenta del dueño ya fue creada.")
        return self._crear_usuario(usuario, clave, ROL_DUENO)

    def crear_trabajador(self, sesion, usuario, clave):
        requiere(sesion, "gestionar_usuarios")
        return self._crear_usuario(usuario, clave, ROL_TRABAJADOR)

    def registrar_cliente(self, usuario, clave, datos):
        """Cuenta de cliente + sus datos personales. Si la tienda ya lo tenía registrado por DNI, se vincula."""
        _falla(V.v_usuario(usuario) or V.v_clave(clave) or V.validar_cliente(datos))
        datos = V.limpiar_cliente(datos)
        existente = self.clientes.por_dni(datos["dni"])
        if existente and existente["usuario_id"]:
            raise ErrorNegocio("Ya existe una cuenta registrada con ese DNI.")
        usuario_id = self._crear_usuario(usuario, clave, ROL_CLIENTE)
        try:
            if existente:
                self.clientes.actualizar(existente["id"], datos)
                self.clientes.vincular_usuario(existente["id"], usuario_id)
            else:
                self.clientes.insertar(datos, usuario_id)
        except Exception:
            self.usuarios.borrar(usuario_id)                 # no dejar una cuenta a medias
            raise
        return usuario_id

    def cambiar_clave(self, sesion, actual, nueva):
        if sesion is None:
            raise ErrorPermiso("Inicie sesión primero.")
        fila = self.usuarios.por_id(sesion.usuario_id)
        if fila is None or V.v_clave_login(actual) or not verificar_clave(actual, fila["sal"], fila["clave_hash"]):
            raise ErrorNegocio("La clave actual no es correcta.")
        _falla(V.v_clave(nueva))
        if nueva == actual:
            raise ErrorNegocio("La clave nueva debe ser diferente de la actual.")
        sal, h = hashear_clave(nueva)
        self.usuarios.cambiar_clave(sesion.usuario_id, sal, h)

    # ---- datos personales del trabajador (se piden la primera vez que inicia sesión) ----
    def necesita_datos(self, sesion):
        return sesion.rol == ROL_TRABAJADOR and self.trabajadores.por_usuario(sesion.usuario_id) is None

    def datos_trabajador(self, sesion):
        if sesion.rol != ROL_TRABAJADOR:
            raise ErrorPermiso("Solo los trabajadores tienen esta ficha.")
        return self.trabajadores.por_usuario(sesion.usuario_id)

    def guardar_datos_trabajador(self, sesion, datos):
        if sesion is None or sesion.rol != ROL_TRABAJADOR:
            raise ErrorPermiso("Solo un trabajador puede registrar sus datos personales.")
        _falla(V.v_dni(datos.get("dni")) or V.v_nombre(datos.get("nombre")) or V.v_telefono(datos.get("telefono"))
               or V.v_direccion(datos.get("direccion")) or V.v_departamento(datos.get("departamento")))
        otro = self.trabajadores.por_dni(datos["dni"])
        if otro and otro["usuario_id"] != sesion.usuario_id:
            raise ErrorNegocio("Ese DNI ya está registrado por otro trabajador.")
        self.trabajadores.guardar(sesion.usuario_id, {
            "dni": datos["dni"], "nombre": V.limpiar(datos["nombre"]), "telefono": datos["telefono"],
            "direccion": V.limpiar(datos["direccion"]), "departamento": datos["departamento"]})

    def eliminar_usuario(self, sesion, usuario_id):
        requiere(sesion, "gestionar_usuarios")
        if usuario_id == sesion.usuario_id:
            raise ErrorNegocio("No puede eliminar su propia cuenta.")
        if not self.usuarios.eliminar(usuario_id):
            raise ErrorNegocio("Esa cuenta no existe o no se puede eliminar.")

    def listar_usuarios(self, sesion):
        requiere(sesion, "gestionar_usuarios")
        return self.usuarios.listar()

    def cambiar_activo(self, sesion, usuario_id, activo):
        requiere(sesion, "gestionar_usuarios")
        self.usuarios.cambiar_activo(usuario_id, activo)

    def segundos_bloqueo(self, usuario):
        info = self.fallos.get((usuario or "").lower())
        restante = (info[1] - self.reloj()) if info else 0
        return int(restante) + 1 if restante > 0 else 0

    def iniciar_sesion(self, usuario, clave):
        clave_u = (usuario or "").lower()
        espera = self.segundos_bloqueo(clave_u)
        if espera > 0:
            raise ErrorPermiso(f"Demasiados intentos. Espere {espera} s.")
        if V.v_usuario(usuario) or V.v_clave_login(clave):
            raise ErrorNegocio("Usuario o clave incorrectos.")
        fila = self.usuarios.por_nombre(clave_u)
        if fila is None:
            hashear_clave(clave)                             # mismo tiempo de respuesta exista o no
            valido = False
        else:
            valido = verificar_clave(clave, fila["sal"], fila["clave_hash"])
        if valido and not fila["activo"]:
            raise ErrorPermiso("Esta cuenta está desactivada. Consulte con el dueño.")
        if not valido:
            info = self.fallos.setdefault(clave_u, [0, 0.0])
            info[0] += 1
            if info[0] >= MAX_INTENTOS:
                self.fallos[clave_u] = [0, self.reloj() + BLOQUEO_SEG]
                raise ErrorPermiso(f"Demasiados intentos. Espere {BLOQUEO_SEG} s.")
            raise ErrorNegocio(f"Usuario o clave incorrectos. Intento {info[0]} de {MAX_INTENTOS}.")
        self.fallos.pop(clave_u, None)
        cliente = self.clientes.por_usuario(fila["id"]) if fila["rol"] == ROL_CLIENTE else None
        return Sesion(fila["id"], fila["usuario"], fila["rol"], cliente["id"] if cliente else None)


# ============================================================================ productos
class ServicioProductos:
    def __init__(self, repo_productos):
        self.productos = repo_productos

    def listar(self):
        filas = self.productos.listar()
        for p in filas:
            p["descripcion"] = descripcion_producto(p)
            p["contenido"] = contenido_texto(p["contenido_ml"])
        return filas

    def registrar(self, sesion, variedad, presentacion, precio, stock):
        requiere(sesion, "gestionar_productos")
        _falla(V.v_variedad(variedad) or V.v_presentacion(presentacion) or V.v_precio(precio) or V.v_stock(stock))
        variedad = V.limpiar(variedad).title()
        existente = self.productos.por_nombre(variedad, presentacion)
        if existente and existente["activo"]:
            raise ErrorNegocio("Ese producto ya existe. Selecciónelo y use «Actualizar».")
        if existente:                                        # estaba eliminado: se vuelve a activar
            self.productos.reactivar(existente["id"], round(float(precio), 2), int(stock))
            return existente["id"]
        return self.productos.insertar(variedad, presentacion, PRESENTACIONES[presentacion],
                                       round(float(precio), 2), int(stock))

    def eliminar(self, sesion, producto_id):
        requiere(sesion, "eliminar_productos")
        if not self.productos.eliminar(producto_id):
            raise ErrorNegocio("El producto ya no existe.")

    def actualizar(self, sesion, producto_id, precio, stock):
        requiere(sesion, "gestionar_productos")
        _falla(V.v_precio(precio) or V.v_stock(stock))
        if self.productos.por_id(producto_id) is None:
            raise ErrorNegocio("El producto ya no existe.")
        self.productos.actualizar(producto_id, round(float(precio), 2), int(stock))


# ============================================================================ clientes
CRITERIOS_CLIENTES = {
    "Nombre": lambda c: V.normalizar(nombre_mostrar(c)),
    "Fecha de registro": lambda c: c["creado"],
    "Última entrega": lambda c: c.get("ultima_entrega") or "",
    "DNI": lambda c: c["dni"],
}


class ServicioClientes:
    def __init__(self, repo_clientes):
        self.clientes = repo_clientes

    def listar(self, sesion):
        requiere(sesion, "ver_clientes")
        filas = self.clientes.listar()
        if not sesion.puede("ver_datos_completos"):          # el trabajador ve datos recortados
            for c in filas:
                c["telefono"] = enmascarar(c["telefono"])
                c["direccion"] = "Reservado"
        return filas

    def perfil(self, sesion):
        requiere(sesion, "pedidos_propios")
        return self.clientes.por_id(sesion.cliente_id)

    def actualizar_perfil(self, sesion, datos):
        requiere(sesion, "pedidos_propios")
        _falla(V.validar_cliente(datos))
        datos = V.limpiar_cliente(datos)
        otro = self.clientes.por_dni(datos["dni"])
        if otro and otro["id"] != sesion.cliente_id:
            raise ErrorNegocio("Ese DNI ya está registrado por otra persona.")
        self.clientes.actualizar(sesion.cliente_id, datos)

    def actualizar(self, sesion, cliente_id, datos):
        """El dueño edita los datos de cualquier cliente."""
        requiere(sesion, "editar_clientes")
        if self.clientes.por_id(cliente_id) is None:
            raise ErrorNegocio("El cliente ya no existe.")
        _falla(V.validar_cliente(datos))
        datos = V.limpiar_cliente(datos)
        otro = self.clientes.por_dni(datos["dni"])
        if otro and otro["id"] != cliente_id:
            raise ErrorNegocio("Ese DNI pertenece a otro cliente.")
        self.clientes.actualizar(cliente_id, datos)

    def eliminar(self, sesion, cliente_id):
        """El dueño elimina al cliente con sus pedidos y su cuenta. Devuelve cuántos pedidos se borraron."""
        requiere(sesion, "eliminar_clientes")
        n = self.clientes.eliminar(cliente_id)
        if n is None:
            raise ErrorNegocio("El cliente ya no existe.")
        return n

    def por_dni(self, sesion, dni):
        """Para autocompletar: devuelve solo los datos que el rol puede ver."""
        requiere(sesion, "ver_clientes")
        if V.v_dni(dni):
            return None
        c = self.clientes.por_dni(dni)
        if c and not sesion.puede("ver_datos_completos"):
            c = {k: c[k] for k in ("tipo", "razon_social", "ruc", "dni", "nombre")}
        return c

    @staticmethod
    def buscar(filas, texto):
        texto = V.limpiar(texto)
        if not texto:
            return list(filas)
        return filtrar_rec(filas, lambda c: coincide_busqueda(c, texto, ("nombre", "razon_social", "dni", "ruc")))

    @staticmethod
    def ordenar(filas, criterio, descendente=False):
        return ordenar_mezcla(filas, CRITERIOS_CLIENTES.get(criterio, CRITERIOS_CLIENTES["Nombre"]), descendente)


# ============================================================================ pedidos
CRITERIOS_PEDIDOS = {
    "Fecha de registro": lambda p: p["creado"],
    "Fecha de entrega": lambda p: p["fecha_entrega"],
    "Nombre": lambda p: V.normalizar(nombre_mostrar(p)),
    "Código": lambda p: p["codigo"],
}


class ServicioPedidos:
    def __init__(self, repo_pedidos, repo_clientes, repo_productos):
        self.pedidos, self.clientes, self.productos = repo_pedidos, repo_clientes, repo_productos

    # ---- código por departamento: CAJ-76151565 ----
    def generar_codigo(self, departamento, intentos=0):
        """Genera un código aleatorio; si ya existe, vuelve a intentarlo de forma recursiva."""
        if intentos >= 25:
            raise ErrorNegocio("No se pudo generar un código único. Intente de nuevo.")
        codigo = f"{DEPARTAMENTOS[departamento]}-{10000000 + secrets.randbelow(90000000)}"
        if self.pedidos.codigo_existe(codigo):
            return self.generar_codigo(departamento, intentos + 1)
        return codigo

    def _decorar(self, filas, sesion):
        for p in filas:
            p["cliente_mostrar"] = nombre_mostrar(p)
            p["documento"] = p["ruc"] if p["tipo"] == TIPO_JUR else p["dni"]
            p["producto"] = descripcion_producto(p)
            p["importe"] = round(p["precio"] * p["cantidad"], 2)
            if not sesion.puede("ver_datos_completos"):
                p["telefono"] = enmascarar(p["telefono"])
        return filas

    def listar(self, sesion):
        if sesion.puede("ver_pedidos"):
            return self._decorar(self.pedidos.listar(), sesion)
        requiere(sesion, "pedidos_propios")
        return self._decorar(self.pedidos.listar(sesion.cliente_id), sesion)

    def obtener(self, sesion, pedido_id):
        p = self.pedidos.por_id(pedido_id)
        if p is None:
            raise ErrorNegocio("El pedido ya no existe.")
        if not sesion.puede("ver_pedidos") and p["cliente_id"] != sesion.cliente_id:
            raise ErrorPermiso("No tiene permiso para ver este pedido.")
        return self._decorar([p], sesion)[0]

    def _revisar_stock(self, producto_id, cantidad):
        prod = self.productos.por_id(producto_id)
        if prod is None:
            raise ErrorNegocio("El producto seleccionado no existe.")
        if int(cantidad) > prod["stock"]:
            raise ErrorNegocio(f"Stock insuficiente de {descripcion_producto(prod)}. Disponible: {prod['stock']}.")

    def _limpiar_pedido(self, d, estado):
        return {"departamento": d.get("departamento"), "direccion": V.limpiar(d.get("direccion")),
                "producto_id": d.get("producto_id"), "cantidad": int(d.get("cantidad")),
                "fecha_entrega": d.get("fecha_entrega"), "estado": estado}

    def registrar(self, sesion, datos_pedido, datos_cliente=None):
        """El dueño registra pedidos de cualquier cliente; el cliente solo los suyos."""
        if sesion.rol == ROL_CLIENTE:
            requiere(sesion, "pedidos_propios")
            cliente_id = sesion.cliente_id
            if not cliente_id:
                raise ErrorNegocio("Su cuenta no tiene datos de cliente.")
        else:
            requiere(sesion, "registrar_pedidos")
            _falla(V.validar_cliente(datos_cliente or {}))
            datos_cliente = V.limpiar_cliente(datos_cliente)
            existente = self.clientes.por_dni(datos_cliente["dni"])
            if existente:
                self.clientes.actualizar(existente["id"], datos_cliente)
                cliente_id = existente["id"]
            else:
                cliente_id = self.clientes.insertar(datos_cliente)
        _falla(V.validar_datos_pedido(dict(datos_pedido, estado="Pendiente")))
        datos = self._limpiar_pedido(datos_pedido, "Pendiente")
        self._revisar_stock(datos["producto_id"], datos["cantidad"])
        codigo = self.generar_codigo(datos["departamento"])
        self.pedidos.insertar(codigo, cliente_id, datos, sesion.usuario)
        return codigo

    def actualizar(self, sesion, pedido_id, datos_pedido, datos_cliente=None):
        actual = self.pedidos.por_id(pedido_id)
        if actual is None:
            raise ErrorNegocio("El pedido ya no existe.")
        if sesion.rol == ROL_CLIENTE:
            requiere(sesion, "pedidos_propios")
            if actual["cliente_id"] != sesion.cliente_id:
                raise ErrorPermiso("Solo puede editar sus propios pedidos.")
            if actual["estado"] != "Pendiente":
                raise ErrorNegocio("Solo se pueden editar pedidos pendientes.")
            estado = "Pendiente"
        else:
            requiere(sesion, "editar_pedidos")
            estado = datos_pedido.get("estado")
        _falla(V.validar_datos_pedido(dict(datos_pedido, estado=estado), actual["fecha_entrega"]))
        datos = self._limpiar_pedido(datos_pedido, estado)
        if datos["estado"] == "Pendiente" and (datos["producto_id"] != actual["producto_id"]
                                               or datos["cantidad"] > actual["cantidad"]):
            self._revisar_stock(datos["producto_id"], datos["cantidad"])
        if datos_cliente is not None and sesion.rol == ROL_DUENO:
            _falla(V.validar_cliente(datos_cliente))
            datos_cliente = V.limpiar_cliente(datos_cliente)
            otro = self.clientes.por_dni(datos_cliente["dni"])
            if otro and otro["id"] != actual["cliente_id"]:
                raise ErrorNegocio("Ese DNI pertenece a otro cliente.")
            self.clientes.actualizar(actual["cliente_id"], datos_cliente)
        self.pedidos.actualizar(pedido_id, datos)

    def cancelar(self, sesion, pedido_id):
        actual = self.pedidos.por_id(pedido_id)
        if actual is None:
            raise ErrorNegocio("El pedido ya no existe.")
        if sesion.rol == ROL_CLIENTE and actual["cliente_id"] != sesion.cliente_id:
            raise ErrorPermiso("Solo puede cancelar sus propios pedidos.")
        if sesion.rol != ROL_CLIENTE:
            requiere(sesion, "editar_pedidos")
        if actual["estado"] != "Pendiente":
            raise ErrorNegocio("Solo se pueden cancelar pedidos pendientes.")
        self.pedidos.cambiar_estado(pedido_id, "Cancelado")

    def eliminar(self, sesion, pedido_id):
        """El dueño elimina cualquier pedido; el cliente, los suyos que no fueron entregados."""
        if sesion.rol == ROL_CLIENTE:
            actual = self.pedidos.por_id(pedido_id)
            if actual is None:
                raise ErrorNegocio("El pedido ya no existe.")
            if actual["cliente_id"] != sesion.cliente_id:
                raise ErrorPermiso("Solo puede eliminar sus propios pedidos.")
            if actual["estado"] == "Entregado":
                raise ErrorNegocio("Este pedido ya fue entregado y queda en su historial con su boleta.")
        else:
            requiere(sesion, "eliminar_pedidos")
        if not self.pedidos.eliminar(pedido_id):
            raise ErrorNegocio("El pedido ya no existe.")

    def pendientes(self, sesion):
        """Todos los pedidos pendientes (para atenderlos en Ventas) o solo los del cliente."""
        if sesion.rol == ROL_CLIENTE:
            return self._decorar(self.pedidos.pendientes(sesion.cliente_id), sesion)
        requiere(sesion, "vender")
        return self._decorar(self.pedidos.pendientes(), sesion)

    def pendientes_por_dni(self, sesion, dni):
        requiere(sesion, "vender")
        _falla(V.v_dni(dni))
        return self._decorar(self.pedidos.pendientes_por_dni(dni), sesion)

    @staticmethod
    def buscar(filas, texto):
        texto = V.limpiar(texto)
        if not texto:
            return list(filas)
        return filtrar_rec(filas, lambda p: coincide_busqueda(
            p, texto, ("nombre", "razon_social", "dni", "ruc", "codigo", "producto")))

    @staticmethod
    def ordenar(filas, criterio, descendente=False):
        return ordenar_mezcla(filas, CRITERIOS_PEDIDOS.get(criterio, CRITERIOS_PEDIDOS["Fecha de registro"]),
                              descendente)


# ============================================================================ ventas (árbol de problemas)
class ServicioVentas:
    def __init__(self, repo_ventas, repo_productos, repo_clientes, repo_pedidos):
        self.ventas, self.productos = repo_ventas, repo_productos
        self.clientes, self.pedidos = repo_clientes, repo_pedidos
        self.arbol = {"nombre": "Emitir venta", "hijos": [
            {"nombre": "Validar datos del cliente", "accion": self._p_cliente},
            {"nombre": "Validar pedido elegido", "accion": self._p_pedido},
            {"nombre": "Validar carrito", "accion": self._p_carrito},
            {"nombre": "Calcular importes", "hijos": [
                {"nombre": "Sumar importes (recursivo)", "accion": self._p_total},
                {"nombre": "Separar base e IGV", "accion": self._p_igv}]},
            {"nombre": "Guardar venta en la base de datos", "accion": self._p_guardar}]}

    # ---- pasos (subproblemas) ----
    def _p_cliente(self, ctx):
        _falla(V.validar_identidad(ctx["cliente"]))
        ctx["cliente"] = V.limpiar_cliente(ctx["cliente"])

    def _p_pedido(self, ctx):
        pid = ctx.get("pedido_id")
        if not pid:
            return
        p = self.pedidos.por_id(pid)
        if p is None or p["estado"] != "Pendiente":
            raise ErrorNegocio("El pedido elegido ya no está pendiente.")
        if p["dni"] != ctx["cliente"]["dni"]:
            raise ErrorNegocio("El pedido elegido no pertenece a este cliente.")

    def _p_carrito(self, ctx):
        carrito = ctx["carrito"]
        if not carrito:
            raise ErrorNegocio("El carrito está vacío.")
        if len(carrito) > MAX_ITEMS:
            raise ErrorNegocio(f"El carrito admite máximo {MAX_ITEMS} productos distintos.")
        items = []
        for it in carrito:
            prod = self.productos.por_id(it["producto_id"])
            cant = it["cantidad"]
            if prod is None:
                raise ErrorNegocio("Hay un producto que ya no existe.")
            if not isinstance(cant, int) or not 1 <= cant <= MAX_CANTIDAD:
                raise ErrorNegocio("Cantidad no válida en el carrito.")
            if cant > prod["stock"]:
                raise ErrorNegocio(f"Stock insuficiente de {descripcion_producto(prod)}. "
                                   f"Disponible: {prod['stock']}.")
            items.append({"producto_id": prod["id"], "descripcion": descripcion_producto(prod), "cantidad": cant,
                          "precio": prod["precio"], "importe": round(prod["precio"] * cant, 2)})
        ctx["items"] = items

    def _p_total(self, ctx):
        ctx["total"] = round(suma_dv([i["importe"] for i in ctx["items"]]), 2)

    def _p_igv(self, ctx):
        ctx["subtotal"] = round(ctx["total"] / (1 + IGV), 2)
        ctx["igv"] = round(ctx["total"] - ctx["subtotal"], 2)

    def _p_guardar(self, ctx):
        cli = ctx["cliente"]
        registrado = self.clientes.por_dni(cli["dni"])
        cab = dict(cli, cliente_id=registrado["id"] if registrado else None,
                   direccion=registrado["direccion"] if registrado else None,
                   subtotal=ctx["subtotal"], igv=ctx["igv"], total=ctx["total"], usuario=ctx["usuario"])
        ctx["venta_id"] = self.ventas.registrar(cab, ctx["items"], ctx.get("pedido_id"))
        ctx["numero"] = numero_boleta(self.ventas.por_id(ctx["venta_id"])["numero"])

    # ---- operaciones públicas ----
    def emitir(self, sesion, datos_cliente, carrito, pedido_id=None):
        requiere(sesion, "vender")
        ctx = {"usuario": sesion.usuario, "cliente": dict(datos_cliente),
               "carrito": [dict(i) for i in carrito], "pedido_id": pedido_id}
        try:
            resolver(self.arbol, ctx)
        except ErrorNegocio as e:
            e.bitacora = ctx.get("bitacora", [])
            raise
        return ctx

    def emitir_pedido(self, sesion, pedido_id):
        """Atiende un pedido pendiente: los datos del comprador y el producto salen del mismo pedido."""
        requiere(sesion, "vender")
        p = self.pedidos.por_id(pedido_id)
        if p is None or p["estado"] != "Pendiente":
            raise ErrorNegocio("El pedido ya no está pendiente.")
        cliente = {k: p[k] for k in ("tipo", "razon_social", "ruc", "dni", "nombre")}
        return self.emitir(sesion, cliente, [{"producto_id": p["producto_id"], "cantidad": p["cantidad"]}], pedido_id)

    def listar(self, sesion):
        if sesion.puede("ver_ventas"):
            filas = self.ventas.listar()
        elif sesion.puede("vender"):
            filas = [v for v in self.ventas.listar() if v["usuario"] == sesion.usuario]
        else:
            requiere(sesion, "pedidos_propios")
            perfil = self.clientes.por_id(sesion.cliente_id) if sesion.cliente_id else None
            filas = self.ventas.listar(perfil["id"], perfil["dni"]) if perfil else []
        for v in filas:
            v["serie_numero"] = numero_boleta(v["numero"])
            v["cliente_mostrar"] = nombre_mostrar(dict(v, nombre=v["cliente"]))
        return filas

    def _es_del_cliente(self, venta, sesion):
        perfil = self.clientes.por_id(sesion.cliente_id) if sesion.cliente_id else None
        return bool(perfil) and (venta["cliente_id"] == perfil["id"] or venta["dni"] == perfil["dni"])

    def con_detalle(self, sesion, venta_id):
        v = self.ventas.por_id(venta_id)
        if v is None:
            raise ErrorNegocio("La venta no existe.")
        permitido = (sesion.puede("ver_ventas")
                     or (sesion.puede("vender") and v["usuario"] == sesion.usuario)
                     or (sesion.rol == ROL_CLIENTE and self._es_del_cliente(v, sesion)))
        if not permitido:
            raise ErrorPermiso("No tiene permiso para ver esta boleta.")
        v["serie_numero"] = numero_boleta(v["numero"])
        return v, self.ventas.detalle(venta_id)


# ============================================================================ fábrica
class Sistema:
    """Arma todas las capas a partir de una base de datos abierta."""

    def __init__(self, base):
        ru, rc, rp = RepoUsuarios(base), RepoClientes(base), RepoProductos(base)
        rped, rv = RepoPedidos(base), RepoVentas(base)
        self.base = base
        self.acceso = ServicioAcceso(ru, rc, repo_trabajadores=RepoTrabajadores(base))
        self.productos = ServicioProductos(rp)
        self.clientes = ServicioClientes(rc)
        self.pedidos = ServicioPedidos(rped, rc, rp)
        self.ventas = ServicioVentas(rv, rp, rc, rped)
