# -*- coding: utf-8 -*-
"""
CAPA DE DATOS - repositorios.
Aquí está TODO el SQL del sistema. Siempre se usan parámetros (?) y nunca se pega texto
del usuario dentro de la consulta, por eso no es posible la inyección SQL.
Esta capa no valida reglas de negocio: solo guarda y lee.
"""
import sqlite3
import datetime as dt

from errores import ErrorBD, ErrorNegocio


def ahora():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Repositorio:
    def __init__(self, base):
        self.con = base.con

    def _leer(self, sql, params=()):
        try:
            return [dict(f) for f in self.con.execute(sql, params).fetchall()]
        except sqlite3.Error as e:
            raise ErrorBD(f"Error de base de datos: {e}")

    def _uno(self, sql, params=()):
        filas = self._leer(sql, params)
        return filas[0] if filas else None

    def _escribir(self, sql, params=()):
        try:
            with self.con:
                cur = self.con.execute(sql, params)
            return cur
        except sqlite3.IntegrityError as e:
            raise ErrorNegocio("El dato ya existe o no cumple las reglas de la base de datos.")
        except sqlite3.Error as e:
            raise ErrorBD(f"Error de base de datos: {e}")


# ======================================================================== usuarios
class RepoUsuarios(Repositorio):
    def crear(self, usuario, sal, clave_hash, rol):
        return self._escribir("INSERT INTO usuarios(usuario, sal, clave_hash, rol, creado) VALUES(?,?,?,?,?)",
                              (usuario, sal, clave_hash, rol, ahora())).lastrowid

    def por_nombre(self, usuario):
        return self._uno("SELECT * FROM usuarios WHERE usuario = ?", (usuario,))

    def existe_dueno(self):
        return self._uno("SELECT id FROM usuarios WHERE rol = 'dueno'") is not None

    def listar(self):
        """Usuarios con sus datos personales (del trabajador o del cliente)."""
        return self._leer(
            "SELECT u.id, u.usuario, u.rol, u.activo, u.creado, "
            "COALESCE(t.nombre, c.nombre) AS nombre, COALESCE(t.dni, c.dni) AS dni, "
            "COALESCE(t.telefono, c.telefono) AS telefono, COALESCE(t.departamento, c.departamento) AS departamento "
            "FROM usuarios u LEFT JOIN trabajadores t ON t.usuario_id = u.id "
            "LEFT JOIN clientes c ON c.usuario_id = u.id ORDER BY u.rol, u.usuario")

    def eliminar(self, usuario_id):
        """Borra la cuenta. Los datos del trabajador se borran; los del cliente se conservan sin cuenta."""
        try:
            with self.con:
                self.con.execute("DELETE FROM trabajadores WHERE usuario_id = ?", (usuario_id,))
                self.con.execute("UPDATE clientes SET usuario_id = NULL WHERE usuario_id = ?", (usuario_id,))
                return self.con.execute("DELETE FROM usuarios WHERE id = ? AND rol <> 'dueno'",
                                        (usuario_id,)).rowcount
        except sqlite3.Error as e:
            raise ErrorBD(f"Error de base de datos: {e}")

    def cambiar_activo(self, usuario_id, activo):
        self._escribir("UPDATE usuarios SET activo = ? WHERE id = ? AND rol <> 'dueno'",
                       (1 if activo else 0, usuario_id))

    def cambiar_clave(self, usuario_id, sal, clave_hash):
        self._escribir("UPDATE usuarios SET sal = ?, clave_hash = ? WHERE id = ?", (sal, clave_hash, usuario_id))

    def por_id(self, usuario_id):
        return self._uno("SELECT * FROM usuarios WHERE id = ?", (usuario_id,))

    def borrar(self, usuario_id):
        self._escribir("DELETE FROM usuarios WHERE id = ?", (usuario_id,))


# ======================================================================== trabajadores
class RepoTrabajadores(Repositorio):
    def por_usuario(self, usuario_id):
        return self._uno("SELECT * FROM trabajadores WHERE usuario_id = ?", (usuario_id,))

    def por_dni(self, dni):
        return self._uno("SELECT * FROM trabajadores WHERE dni = ?", (dni,))

    def guardar(self, usuario_id, d):
        valores = (d["dni"], d["nombre"], d["telefono"], d["direccion"], d["departamento"])
        if self.por_usuario(usuario_id):
            self._escribir("UPDATE trabajadores SET dni=?, nombre=?, telefono=?, direccion=?, departamento=? "
                           "WHERE usuario_id=?", valores + (usuario_id,))
        else:
            self._escribir("INSERT INTO trabajadores(dni, nombre, telefono, direccion, departamento, usuario_id, "
                           "creado) VALUES(?,?,?,?,?,?,?)", valores + (usuario_id, ahora()))


# ======================================================================== clientes
class RepoClientes(Repositorio):
    CAMPOS = ("tipo", "razon_social", "ruc", "dni", "nombre", "telefono", "direccion", "departamento")

    def insertar(self, d, usuario_id=None):
        valores = tuple(d.get(c) for c in self.CAMPOS)
        return self._escribir(
            "INSERT INTO clientes(usuario_id, tipo, razon_social, ruc, dni, nombre, telefono, direccion, "
            "departamento, creado) VALUES(?,?,?,?,?,?,?,?,?,?)", (usuario_id,) + valores + (ahora(),)).lastrowid

    def actualizar(self, cliente_id, d):
        valores = tuple(d.get(c) for c in self.CAMPOS)
        self._escribir("UPDATE clientes SET tipo=?, razon_social=?, ruc=?, dni=?, nombre=?, telefono=?, "
                       "direccion=?, departamento=? WHERE id=?", valores + (cliente_id,))

    def eliminar(self, cliente_id):
        """Borra al cliente, sus pedidos y su cuenta. Las boletas se conservan (con el código del pedido)."""
        try:
            with self.con:
                fila = self.con.execute("SELECT usuario_id FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
                if fila is None:
                    return None
                self.con.execute(
                    "UPDATE ventas SET pedido_codigo = COALESCE(pedido_codigo, "
                    "(SELECT codigo FROM pedidos WHERE pedidos.id = ventas.pedido_id)), pedido_id = NULL "
                    "WHERE pedido_id IN (SELECT id FROM pedidos WHERE cliente_id = ?)", (cliente_id,))
                self.con.execute("UPDATE ventas SET cliente_id = NULL WHERE cliente_id = ?", (cliente_id,))
                n = self.con.execute("DELETE FROM pedidos WHERE cliente_id = ?", (cliente_id,)).rowcount
                self.con.execute("DELETE FROM clientes WHERE id = ?", (cliente_id,))
                if fila[0]:
                    self.con.execute("DELETE FROM usuarios WHERE id = ? AND rol = 'cliente'", (fila[0],))
                return n
        except sqlite3.Error as e:
            raise ErrorBD(f"Error de base de datos: {e}")

    def vincular_usuario(self, cliente_id, usuario_id):
        self._escribir("UPDATE clientes SET usuario_id = ? WHERE id = ?", (usuario_id, cliente_id))

    def por_id(self, cliente_id):
        return self._uno("SELECT * FROM clientes WHERE id = ?", (cliente_id,))

    def por_dni(self, dni):
        return self._uno("SELECT * FROM clientes WHERE dni = ?", (dni,))

    def por_usuario(self, usuario_id):
        return self._uno("SELECT * FROM clientes WHERE usuario_id = ?", (usuario_id,))

    def listar(self):
        return self._leer(
            "SELECT c.*, (SELECT COUNT(*) FROM pedidos p WHERE p.cliente_id = c.id) AS n_pedidos, "
            "(SELECT MAX(p.fecha_entrega) FROM pedidos p WHERE p.cliente_id = c.id) AS ultima_entrega "
            "FROM clientes c ORDER BY c.id")


# ======================================================================== productos
class RepoProductos(Repositorio):
    def listar(self):
        return self._leer("SELECT * FROM productos WHERE activo = 1 ORDER BY id")

    def por_id(self, producto_id):
        return self._uno("SELECT * FROM productos WHERE id = ?", (producto_id,))

    def eliminar(self, producto_id):
        """Baja lógica: el producto deja de mostrarse, pero los pedidos y boletas antiguos lo conservan."""
        return self._escribir("UPDATE productos SET activo = 0 WHERE id = ? AND activo = 1", (producto_id,)).rowcount

    def reactivar(self, producto_id, precio, stock):
        self._escribir("UPDATE productos SET activo = 1, precio = ?, stock = ? WHERE id = ?",
                       (precio, stock, producto_id))

    def por_nombre(self, variedad, presentacion):
        return self._uno("SELECT * FROM productos WHERE lower(variedad) = lower(?) AND presentacion = ?",
                         (variedad, presentacion))

    def insertar(self, variedad, presentacion, contenido_ml, precio, stock):
        return self._escribir("INSERT INTO productos(variedad, presentacion, contenido_ml, precio, stock) "
                              "VALUES(?,?,?,?,?)", (variedad, presentacion, contenido_ml, precio, stock)).lastrowid

    def actualizar(self, producto_id, precio, stock):
        self._escribir("UPDATE productos SET precio = ?, stock = ? WHERE id = ?", (precio, stock, producto_id))


# ======================================================================== pedidos
SQL_PEDIDO = (
    "SELECT p.*, c.tipo, c.razon_social, c.ruc, c.dni, c.nombre, c.telefono, c.usuario_id, "
    "pr.variedad, pr.presentacion, pr.contenido_ml, pr.precio "
    "FROM pedidos p JOIN clientes c ON c.id = p.cliente_id JOIN productos pr ON pr.id = p.producto_id ")


class RepoPedidos(Repositorio):
    def codigo_existe(self, codigo):
        return self._uno("SELECT id FROM pedidos WHERE codigo = ?", (codigo,)) is not None

    def insertar(self, codigo, cliente_id, d, usuario):
        return self._escribir(
            "INSERT INTO pedidos(codigo, cliente_id, departamento, direccion, producto_id, cantidad, "
            "fecha_entrega, estado, registrado_por, creado) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (codigo, cliente_id, d["departamento"], d["direccion"], d["producto_id"], d["cantidad"],
             d["fecha_entrega"], d.get("estado", "Pendiente"), usuario, ahora())).lastrowid

    def actualizar(self, pedido_id, d):
        cur = self._escribir(
            "UPDATE pedidos SET departamento=?, direccion=?, producto_id=?, cantidad=?, fecha_entrega=?, "
            "estado=? WHERE id=?",
            (d["departamento"], d["direccion"], d["producto_id"], d["cantidad"], d["fecha_entrega"],
             d["estado"], pedido_id))
        return cur.rowcount

    def cambiar_estado(self, pedido_id, estado):
        self._escribir("UPDATE pedidos SET estado = ? WHERE id = ?", (estado, pedido_id))

    def por_id(self, pedido_id):
        return self._uno(SQL_PEDIDO + "WHERE p.id = ?", (pedido_id,))

    def listar(self, cliente_id=None):
        if cliente_id is None:
            return self._leer(SQL_PEDIDO + "ORDER BY p.id")
        return self._leer(SQL_PEDIDO + "WHERE p.cliente_id = ? ORDER BY p.id", (cliente_id,))

    def eliminar(self, pedido_id):
        """Borra el pedido. Las boletas ya emitidas se conservan con el código del pedido."""
        try:
            with self.con:
                self.con.execute("UPDATE ventas SET pedido_codigo = COALESCE(pedido_codigo, "
                                 "(SELECT codigo FROM pedidos WHERE id = ?)), pedido_id = NULL WHERE pedido_id = ?",
                                 (pedido_id, pedido_id))
                return self.con.execute("DELETE FROM pedidos WHERE id = ?", (pedido_id,)).rowcount
        except sqlite3.Error as e:
            raise ErrorBD(f"Error de base de datos: {e}")

    def pendientes(self, cliente_id=None):
        if cliente_id is None:
            return self._leer(SQL_PEDIDO + "WHERE p.estado = 'Pendiente' ORDER BY p.fecha_entrega")
        return self._leer(SQL_PEDIDO + "WHERE p.estado = 'Pendiente' AND p.cliente_id = ? ORDER BY p.fecha_entrega",
                          (cliente_id,))

    def pendientes_por_dni(self, dni):
        return self._leer(SQL_PEDIDO + "WHERE c.dni = ? AND p.estado = 'Pendiente' ORDER BY p.fecha_entrega",
                          (dni,))


# ======================================================================== ventas
class RepoVentas(Repositorio):
    def registrar(self, cab, items, pedido_id=None):
        """Guarda venta + detalle + descuenta stock en UNA transacción (o todo o nada)."""
        try:
            with self.con:
                numero = self.con.execute("SELECT COALESCE(MAX(numero), 0) + 1 FROM ventas").fetchone()[0]
                fila = self.con.execute("SELECT codigo FROM pedidos WHERE id = ?", (pedido_id,)).fetchone() \
                    if pedido_id else None
                cur = self.con.execute(
                    "INSERT INTO ventas(numero, pedido_id, pedido_codigo, cliente_id, tipo, razon_social, ruc, dni, "
                    "cliente, direccion, fecha, subtotal, igv, total, usuario) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (numero, pedido_id, fila[0] if fila else None, cab.get("cliente_id"), cab["tipo"], cab.get("razon_social"),
                     cab.get("ruc"), cab["dni"], cab["nombre"], cab.get("direccion"), ahora(),
                     cab["subtotal"], cab["igv"], cab["total"], cab["usuario"]))
                venta_id = cur.lastrowid
                for it in items:
                    r = self.con.execute("UPDATE productos SET stock = stock - ? WHERE id = ? AND stock >= ?",
                                         (it["cantidad"], it["producto_id"], it["cantidad"]))
                    if r.rowcount != 1:
                        raise ErrorNegocio(f"Stock insuficiente de {it['descripcion']}.")
                    self.con.execute(
                        "INSERT INTO detalle_venta(venta_id, producto_id, descripcion, cantidad, precio, importe) "
                        "VALUES(?,?,?,?,?,?)",
                        (venta_id, it["producto_id"], it["descripcion"], it["cantidad"], it["precio"],
                         it["importe"]))
                if pedido_id:
                    self.con.execute("UPDATE pedidos SET estado = 'Entregado' WHERE id = ?", (pedido_id,))
            return venta_id
        except sqlite3.Error as e:
            raise ErrorBD(f"Error de base de datos: {e}")

    SQL = ("SELECT v.*, COALESCE(v.pedido_codigo, (SELECT codigo FROM pedidos WHERE id = v.pedido_id)) "
           "AS codigo_pedido, (SELECT group_concat(d.descripcion || ' x' || d.cantidad, '; ') "
           "FROM detalle_venta d WHERE d.venta_id = v.id) AS productos FROM ventas v ")

    def listar(self, cliente_id=None, dni=None):
        """Todas las ventas o las de un cliente: por su cuenta o por su DNI (aunque compró antes de registrarse)."""
        if cliente_id is None and dni is None:
            return self._leer(self.SQL + "ORDER BY v.id DESC")
        return self._leer(self.SQL + "WHERE v.cliente_id = ? OR v.dni = ? ORDER BY v.id DESC", (cliente_id, dni))

    def por_id(self, venta_id):
        return self._uno(self.SQL + "WHERE v.id = ?", (venta_id,))

    def detalle(self, venta_id):
        return self._leer("SELECT * FROM detalle_venta WHERE venta_id = ? ORDER BY id", (venta_id,))
