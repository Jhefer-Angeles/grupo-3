# -*- coding: utf-8 -*-
"""
CAPA DE PRESENTACIÓN - pestañas del personal (dueño y trabajador).
Cada pestaña muestra u oculta botones según los permisos de la sesión; además, los servicios
vuelven a revisar el permiso, así que aunque alguien forzara un botón no podría saltarse el rol.
"""
import datetime as dt
import tkinter as tk
from tkinter import ttk, messagebox

from config import ESTADOS, PRESENTACIONES, TIPO_JUR, contenido_texto
from errores import ErrorNegocio, ErrorBD
from negocio import validaciones as V
from negocio.recursividad import suma_dv, contar_dv, buscar_binaria_rec, filtrar_rec, coincide_busqueda
from negocio.servicios import CRITERIOS_PEDIDOS, CRITERIOS_CLIENTES
from negocio.arbol import ARBOL_PROBLEMAS
from exportacion.documentos import FORMATOS, exportar, exportar_boleta, doc_registro, doc_pedido
from presentacion import componentes as C


def ejecutar(accion, titulo="Aviso"):
    """Ejecuta una acción del negocio y muestra el error sin cerrar el programa. Devuelve (ok, resultado)."""
    try:
        return True, accion()
    except ErrorNegocio as e:
        messagebox.showwarning(titulo, str(e))
    except ErrorBD as e:
        messagebox.showerror("Base de datos", str(e))
    except OSError as e:
        C.avisar_error_exportacion(e)
    return False, None


def texto_producto(p):
    return f"{p['descripcion']} · S/ {p['precio']:.2f} · stock {p['stock']}"


# ============================================================================ PEDIDOS
class TabPedidos(ttk.Frame):
    COLS = [("codigo", "Código", 110, "w"), ("registrado", "Registrado", 115, "w"),
            ("cliente", "Cliente", 190, "w"), ("doc", "DNI / RUC", 108, "w"), ("producto", "Producto", 210, "w"),
            ("cant", "Cant.", 50, "e"), ("entrega", "Entrega", 85, "w"), ("dep", "Departamento", 100, "w"),
            ("estado", "Estado", 80, "w")]
    TITULO_A_CRITERIO = {"codigo": "Código", "registrado": "Fecha de registro", "cliente": "Nombre",
                         "entrega": "Fecha de entrega"}

    def __init__(self, padre, sistema, sesion):
        super().__init__(padre, padding=8)
        self.s, self.sesion = sistema, sesion
        self.editable = sesion.puede("registrar_pedidos")
        self.pedidos, self.editando, self.fecha_original = [], None, None

        if self.editable:
            sup = ttk.Frame(self)
            sup.pack(fill="x")
            self.cliente = C.FormularioCliente(sup, con_contacto=True, titulo="1. Datos personales del cliente",
                                               al_cambiar=self._cliente_cambio)
            self.cliente.pack(side="left", fill="both", expand=True, padx=(0, 8))
            caja = ttk.LabelFrame(sup, text="2. Datos del pedido", padding=8)
            caja.pack(side="left", fill="both")
            self.lbl_modo = ttk.Label(caja, text="Nuevo pedido", style="Titulo.TLabel")
            self.lbl_modo.grid(row=0, column=0, columnspan=2, sticky="w")
            self.producto = C.Seleccion(caja, "Producto", ancho=44)
            self.producto.grid(row=1, column=0, columnspan=2, sticky="ew")
            self.cantidad = C.campo_cantidad(caja)
            self.cantidad.grid(row=2, column=0, sticky="w")
            self.estado = C.Seleccion(caja, "Estado", ancho=14)
            self.estado.cargar([(e, e) for e in ESTADOS])
            self.estado.habilitar(False)
            self.estado.grid(row=2, column=1, sticky="w")
            self.fecha = C.SelectorFecha(caja)
            self.fecha.grid(row=3, column=0, columnspan=2, sticky="w")
            bot = ttk.Frame(caja)
            bot.grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
            self.btn_guardar = ttk.Button(bot, text="Guardar pedido", style="Acento.TButton", command=self.guardar)
            self.btn_actualizar = ttk.Button(bot, text="Guardar cambios", command=self.actualizar, state="disabled")
            self.btn_cancelar = ttk.Button(bot, text="Cancelar edición", command=self.borrar_todo, state="disabled")
            self.btn_borrar = ttk.Button(bot, text="Borrar todo", command=self.borrar_todo)
            for b in (self.btn_guardar, self.btn_actualizar, self.btn_cancelar, self.btn_borrar):
                b.pack(side="left", padx=(0, 6))
            self.lbl_bloqueo = ttk.Label(caja, text="", foreground=C.ROJO, font=("Segoe UI", 8))
            self.lbl_bloqueo.grid(row=5, column=0, columnspan=2, sticky="w")

        self.barra = C.BarraBusqueda(self, list(CRITERIOS_PEDIDOS), self.pintar)
        self.barra.pack(fill="x", pady=(8, 0))
        acciones = ttk.Frame(self)
        acciones.pack(fill="x", pady=(0, 4))
        if sesion.puede("editar_pedidos"):
            ttk.Button(acciones, text="Editar seleccionado", command=self.editar).pack(side="left", padx=(0, 6))
        if sesion.puede("eliminar_pedidos"):
            ttk.Button(acciones, text="Eliminar pedido seleccionado",
                       command=self.eliminar).pack(side="left", padx=(0, 6))
        if sesion.puede("exportar_registro"):
            ttk.Button(acciones, text="Exportar registro completo en Excel",
                       command=self.exportar_registro).pack(side="left", padx=(0, 6))
        if sesion.puede("exportar_pedido"):
            ttk.Button(acciones, text="Exportar pedido seleccionado",
                       command=self.exportar_pedido).pack(side="left", padx=(0, 6))
        self.lbl_resumen = ttk.Label(acciones, text="")
        self.lbl_resumen.pack(side="right")
        self.tabla = C.Tabla(self, self.COLS, alto=9 if self.editable else 20,
                             al_doble_clic=self.editar if sesion.puede("editar_pedidos") else None,
                             al_clic_titulo=self._clic_titulo)
        self.tabla.pack(fill="both", expand=True)
        if self.editable:
            self._bloquear_pedido()
        self.refrescar()

    # ---- bloqueo: sin datos personales completos no se puede llenar el pedido ----
    def _cliente_cambio(self):
        if not hasattr(self, "lbl_bloqueo"):              # aún se está construyendo la pestaña
            return
        self._autocompletar()
        self._bloquear_pedido()

    def _bloquear_pedido(self):
        if not hasattr(self, "lbl_bloqueo"):
            return
        listo = self.cliente.completo_valido()
        self.producto.habilitar(listo)
        self.cantidad.habilitar(listo)
        self.fecha.habilitar(listo)
        if not self.editando:
            self.btn_guardar.config(state="normal" if listo else "disabled")
        self.lbl_bloqueo.config(text="" if listo else "Complete primero los datos personales del cliente.")

    # ---- datos ----
    def refrescar(self):
        ok, pedidos = ejecutar(lambda: self.s.pedidos.listar(self.sesion))
        if not ok:
            return
        self.pedidos = pedidos                                   # ordenados por id (para búsqueda binaria)
        if self.editable:
            ok, prods = ejecutar(self.s.productos.listar)
            if ok:
                self.producto.cargar([(p["id"], texto_producto(p)) for p in prods], conservar=True)
        self.pintar()

    def pintar(self):
        visibles = self.s.pedidos.buscar(self.pedidos, self.barra.texto())
        visibles = self.s.pedidos.ordenar(visibles, self.barra.criterio(), self.barra.descendente.get())
        self.tabla.llenar([(p["id"], (p["codigo"], V.fmt_fecha_hora(p["creado"]), p["cliente_mostrar"],
                                      p["documento"], p["producto"], p["cantidad"], V.fmt_fecha(p["fecha_entrega"]),
                                      p["departamento"], p["estado"])) for p in visibles])
        self.barra.informar(len(visibles), len(self.pedidos))
        pend = contar_dv(self.pedidos, lambda p: p["estado"] == "Pendiente")
        unidades = suma_dv([p["cantidad"] for p in self.pedidos if p["estado"] == "Pendiente"])
        self.lbl_resumen.config(text=f"Pendientes: {pend}  |  Unidades pendientes: {unidades}")

    def _clic_titulo(self, columna):
        if columna in self.TITULO_A_CRITERIO:
            self.barra.ordenar_por(self.TITULO_A_CRITERIO[columna])

    def _pedido_seleccionado(self):
        iid = self.tabla.seleccionado()
        if iid is None:
            messagebox.showinfo("Seleccione un pedido", "Primero seleccione un pedido de la lista.")
            return None
        pos = buscar_binaria_rec(self.pedidos, int(iid), 0, len(self.pedidos) - 1)
        return self.pedidos[pos] if pos >= 0 else None

    def _autocompletar(self):
        """Si el DNI ya está registrado, completa los datos del cliente (solo si el nombre está vacío)."""
        dni = self.cliente.dni.var.get()
        if self.cliente.cargando or self.editando or len(dni) != 8 or self.cliente.nombre.get():
            return
        try:
            c = self.s.clientes.por_dni(self.sesion, dni)
        except (ErrorNegocio, ErrorBD):
            return
        if c:
            self.cliente.cargar(c)

    # ---- formulario ----
    def borrar_todo(self):
        self.cliente.limpiar()
        self.producto.limpiar()
        self.cantidad.set("")
        self.fecha.limpiar()
        self.estado.limpiar()
        self.estado.habilitar(False)
        self.editando, self.fecha_original = None, None
        self.btn_actualizar.config(state="disabled")
        self.btn_cancelar.config(state="disabled")
        self.lbl_modo.config(text="Nuevo pedido")
        self._bloquear_pedido()

    def _validar(self):
        r = [self.cliente.validar(), self.producto.validar(), self.cantidad.validar(),
             self.fecha.validar(self.fecha_original)]
        if self.editando:
            r.append(self.estado.validar())
        if not all(r):
            messagebox.showwarning("Revise los datos", "Corrija los campos marcados en rojo.")
        return all(r)

    def _datos_pedido(self):
        cli = self.cliente.datos()
        return {"departamento": cli["departamento"], "direccion": cli["direccion"],
                "producto_id": self.producto.clave(), "cantidad": int(self.cantidad.get()),
                "fecha_entrega": self.fecha.iso(), "estado": self.estado.clave() or "Pendiente"}

    def guardar(self):
        if not self.cliente.completo_valido():
            self.cliente.validar()
            messagebox.showwarning("Datos personales", "Complete primero los datos personales del cliente.")
            return
        if not self._validar():
            return
        ok, codigo = ejecutar(lambda: self.s.pedidos.registrar(self.sesion, self._datos_pedido(),
                                                               self.cliente.datos()), "No se pudo guardar")
        if ok:
            self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Pedido registrado", f"Pedido {codigo} registrado correctamente.")

    def editar(self):
        if not self.sesion.puede("editar_pedidos"):
            return
        p = self._pedido_seleccionado()
        if p is None:
            return
        self.borrar_todo()
        self.cliente.cargar(dict(p))
        self.producto.elegir(p["producto_id"])
        self.cantidad.set(p["cantidad"])
        self.fecha_original = p["fecha_entrega"]
        self.fecha.fijar(dt.date.fromisoformat(p["fecha_entrega"]))
        self.estado.habilitar(True)
        self.estado.elegir(p["estado"])
        self.editando = p["id"]
        self.btn_guardar.config(state="disabled")
        self.btn_actualizar.config(state="normal")
        self.btn_cancelar.config(state="normal")
        self.lbl_modo.config(text=f"Editando el pedido {p['codigo']}")

    def actualizar(self):
        if not self.editando or not self._validar():
            return
        pid = self.editando
        ok, _ = ejecutar(lambda: self.s.pedidos.actualizar(self.sesion, pid, self._datos_pedido(),
                                                           self.cliente.datos()), "No se pudo actualizar")
        if ok:
            codigo = next((p["codigo"] for p in self.pedidos if p["id"] == pid), "")
            self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Pedido actualizado", f"Pedido {codigo} actualizado correctamente.")

    def eliminar(self):
        p = self._pedido_seleccionado()
        if p is None:
            return
        if not messagebox.askyesno("Eliminar pedido", f"¿Eliminar definitivamente el pedido {p['codigo']}?\n"
                                                      "Esta acción no se puede deshacer."):
            return
        ok, _ = ejecutar(lambda: self.s.pedidos.eliminar(self.sesion, p["id"]), "Eliminar pedido")
        if ok:
            if self.editable and self.editando == p["id"]:
                self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Pedido eliminado", f"El pedido {p['codigo']} fue eliminado.")

    # ---- exportación ----
    def exportar_registro(self):
        if not self.pedidos:
            messagebox.showinfo("Exportar", "No hay pedidos para exportar.")
            return
        ordenados = self.s.pedidos.ordenar(self.pedidos, self.barra.criterio(), self.barra.descendente.get())
        ok, ruta = ejecutar(lambda: exportar(doc_registro(ordenados), "Excel", "registro_pedidos"))
        if ok:
            C.avisar_exportacion(ruta)

    def exportar_pedido(self):
        p = self._pedido_seleccionado()
        if p is None:
            return
        formato = C.pedir_formato(self, "Exportar pedido", list(FORMATOS), "PDF")
        if not formato:
            return
        ok, ruta = ejecutar(lambda: exportar(doc_pedido(p), formato, f"pedido_{p['codigo']}"))
        if ok:
            C.avisar_exportacion(ruta)


# ============================================================================ PRODUCTOS
class TabProductos(ttk.Frame):
    COLS = [("variedad", "Variedad", 140, "w"), ("pres", "Presentación", 110, "w"),
            ("contenido", "Contenido", 90, "w"), ("precio", "Precio S/", 90, "e"), ("stock", "Stock", 80, "e")]

    def __init__(self, padre, sistema, sesion):
        super().__init__(padre, padding=8)
        self.s, self.sesion, self.productos, self.seleccion = sistema, sesion, [], None
        caja = ttk.LabelFrame(self, text="Registrar o actualizar producto", padding=8)
        caja.pack(fill="x")
        self.lbl_modo = ttk.Label(caja, text="Nuevo producto", style="Titulo.TLabel")
        self.lbl_modo.grid(row=0, column=0, columnspan=5, sticky="w")
        self.variedad = C.Campo(caja, "Variedad", "nombre", final=V.v_variedad, ancho=24)
        self.presentacion = C.Seleccion(caja, "Presentación", ancho=22, al_elegir=self._mostrar_contenido)
        self.presentacion.cargar([(p, f"{p} {contenido_texto(ml)}") for p, ml in PRESENTACIONES.items()])
        self.precio = C.Campo(caja, "Precio S/", "decimal", 7, V.v_precio, ancho=10,
                              msg_max="El precio admite máximo 7 caracteres.")
        self.stock = C.Campo(caja, "Stock", "digitos", 5, V.v_stock, ancho=10,
                             msg_max="El stock admite máximo 5 dígitos.")
        self.lbl_contenido = ttk.Label(caja, text="Contenido: -")
        for i, w in enumerate((self.variedad, self.presentacion, self.precio, self.stock)):
            w.grid(row=1, column=i, sticky="w", padx=(0, 10))
        self.lbl_contenido.grid(row=1, column=4, sticky="w")
        bot = ttk.Frame(caja)
        bot.grid(row=2, column=0, columnspan=5, sticky="w", pady=(4, 0))
        self.btn_registrar = ttk.Button(bot, text="Registrar producto", style="Acento.TButton",
                                        command=self.registrar)
        self.btn_actualizar = ttk.Button(bot, text="Actualizar precio y stock", command=self.actualizar,
                                         state="disabled")
        self.btn_registrar.pack(side="left", padx=(0, 6))
        self.btn_actualizar.pack(side="left", padx=(0, 6))
        ttk.Button(bot, text="Editar seleccionado", command=self.editar).pack(side="left", padx=(0, 6))
        ttk.Button(bot, text="Borrar todo", command=self.borrar_todo).pack(side="left", padx=(0, 6))
        if sesion.puede("eliminar_productos"):
            ttk.Button(bot, text="Eliminar producto seleccionado", command=self.eliminar).pack(side="left")
        self.lbl_resumen = ttk.Label(self, text="")
        self.lbl_resumen.pack(anchor="w", pady=(8, 2))
        self.tabla = C.Tabla(self, self.COLS, alto=18, al_doble_clic=self.editar)
        self.tabla.pack(fill="both", expand=True)
        self.refrescar()

    def _mostrar_contenido(self):
        p = self.presentacion.clave()
        self.lbl_contenido.config(text=f"Contenido: {contenido_texto(PRESENTACIONES[p])}" if p else "Contenido: -")

    def refrescar(self):
        ok, prods = ejecutar(self.s.productos.listar)
        if not ok:
            return
        self.productos = prods
        self.tabla.llenar([(p["id"], (p["variedad"], p["presentacion"], p["contenido"], f"{p['precio']:.2f}",
                                      p["stock"])) for p in prods])
        self.lbl_resumen.config(text=f"Productos: {len(prods)}  |  Unidades en stock: "
                                     f"{suma_dv([p['stock'] for p in prods])}")

    def borrar_todo(self):
        for c in (self.variedad, self.precio, self.stock):
            c.set("")
        self.variedad.habilitar(True)
        self.presentacion.habilitar(True)
        self.presentacion.limpiar()
        self._mostrar_contenido()
        self.seleccion = None
        self.btn_registrar.config(state="normal")
        self.btn_actualizar.config(state="disabled")
        self.lbl_modo.config(text="Nuevo producto")

    def registrar(self):
        if not all([self.variedad.validar(), self.presentacion.validar(), self.precio.validar(),
                    self.stock.validar()]):
            return
        ok, _ = ejecutar(lambda: self.s.productos.registrar(self.sesion, self.variedad.get(),
                                                            self.presentacion.clave(), self.precio.get(),
                                                            self.stock.get()), "Producto")
        if ok:
            self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Producto registrado", "El producto se registró correctamente.")

    def editar(self):
        iid = self.tabla.seleccionado()
        if iid is None:
            messagebox.showinfo("Productos", "Seleccione un producto de la lista.")
            return
        p = next((x for x in self.productos if x["id"] == int(iid)), None)
        if p is None:
            return
        self.borrar_todo()
        self.variedad.set(p["variedad"])
        self.presentacion.elegir(p["presentacion"])
        self._mostrar_contenido()
        self.precio.set(f"{p['precio']:.2f}")
        self.stock.set(p["stock"])
        self.variedad.habilitar(False)
        self.presentacion.habilitar(False)
        self.seleccion = p["id"]
        self.btn_registrar.config(state="disabled")
        self.btn_actualizar.config(state="normal")
        self.lbl_modo.config(text=f"Editando: {p['descripcion']}")

    def eliminar(self):
        iid = self.tabla.seleccionado()
        p = next((x for x in self.productos if str(x["id"]) == str(iid)), None)
        if p is None:
            messagebox.showinfo("Productos", "Seleccione un producto de la lista.")
            return
        if not messagebox.askyesno("Eliminar producto", f"¿Eliminar {p['descripcion']} del catálogo?\n"
                                                        "Los pedidos y boletas anteriores no se borran."):
            return
        ok, _ = ejecutar(lambda: self.s.productos.eliminar(self.sesion, p["id"]), "Eliminar producto")
        if ok:
            if self.seleccion == p["id"]:
                self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Producto eliminado", f"{p['descripcion']} se quitó del catálogo.")

    def actualizar(self):
        if self.seleccion is None or not all([self.precio.validar(), self.stock.validar()]):
            return
        ok, _ = ejecutar(lambda: self.s.productos.actualizar(self.sesion, self.seleccion, self.precio.get(),
                                                             self.stock.get()), "Producto")
        if ok:
            self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Producto actualizado", "El precio y el stock se actualizaron correctamente.")


# ============================================================================ CLIENTES
class TabClientes(ttk.Frame):
    COLS = [("tipo", "Tipo", 75, "w"), ("cliente", "Cliente", 210, "w"), ("dni", "DNI", 85, "w"),
            ("ruc", "RUC", 100, "w"), ("tel", "Teléfono", 90, "w"), ("dep", "Departamento", 105, "w"),
            ("dir", "Dirección", 190, "w"), ("ped", "Pedidos", 60, "e"), ("ult", "Última entrega", 100, "w"),
            ("cuenta", "Cuenta", 70, "w"), ("reg", "Registrado", 115, "w")]
    TITULO_A_CRITERIO = {"cliente": "Nombre", "dni": "DNI", "ult": "Última entrega", "reg": "Fecha de registro"}

    def __init__(self, padre, sistema, sesion):
        super().__init__(padre, padding=8)
        self.s, self.sesion, self.clientes, self.editando = sistema, sesion, [], None
        self.editable = sesion.puede("editar_clientes")
        if self.editable:
            caja = ttk.Frame(self)
            caja.pack(fill="x")
            self.form = C.FormularioCliente(caja, con_contacto=True, titulo="Editar cliente")
            self.form.pack(side="left", fill="x", expand=True)
            lado = ttk.Frame(caja, padding=(10, 0))
            lado.pack(side="left", fill="y")
            self.lbl_modo = ttk.Label(lado, text="Seleccione un cliente\ny pulse Editar.", style="Titulo.TLabel")
            self.lbl_modo.pack(anchor="w", pady=(10, 8))
            self.btn_guardar = ttk.Button(lado, text="Guardar cambios", style="Acento.TButton",
                                          command=self.guardar, state="disabled")
            self.btn_guardar.pack(fill="x", pady=2)
            ttk.Button(lado, text="Borrar todo", command=self.borrar_todo).pack(fill="x", pady=2)
            self._habilitar_form(False)
        else:
            ttk.Label(self, text="Vista de trabajador: el teléfono y la dirección se muestran protegidos.",
                      foreground="#666").pack(anchor="w")
        self.barra = C.BarraBusqueda(self, list(CRITERIOS_CLIENTES), self.pintar, "Buscar por nombre o DNI")
        self.barra.pack(fill="x", pady=(6, 0))
        if self.editable:
            acciones = ttk.Frame(self)
            acciones.pack(fill="x", pady=(0, 4))
            ttk.Button(acciones, text="Editar cliente seleccionado", command=self.editar).pack(side="left", padx=(0, 6))
            ttk.Button(acciones, text="Eliminar cliente seleccionado", command=self.eliminar).pack(side="left")
        self.tabla = C.Tabla(self, self.COLS, alto=11 if self.editable else 20,
                             al_doble_clic=self.editar if self.editable else None,
                             al_clic_titulo=lambda c: self.TITULO_A_CRITERIO.get(c) and
                             self.barra.ordenar_por(self.TITULO_A_CRITERIO[c]))
        self.tabla.pack(fill="both", expand=True)
        self.refrescar()

    def refrescar(self):
        ok, filas = ejecutar(lambda: self.s.clientes.listar(self.sesion))
        if ok:
            self.clientes = filas
            self.pintar()

    def pintar(self):
        visibles = self.s.clientes.buscar(self.clientes, self.barra.texto())
        visibles = self.s.clientes.ordenar(visibles, self.barra.criterio(), self.barra.descendente.get())
        self.tabla.llenar([(c["id"], (c["tipo"], c["razon_social"] if c["tipo"] == TIPO_JUR else c["nombre"],
                                      c["dni"], c["ruc"] or "", c["telefono"], c["departamento"], c["direccion"],
                                      c["n_pedidos"], V.fmt_fecha(c["ultima_entrega"]) if c["ultima_entrega"] else "",
                                      "Sí" if c.get("usuario_id") else "No", V.fmt_fecha_hora(c["creado"])))
                           for c in visibles])
        self.barra.informar(len(visibles), len(self.clientes))

    # ---- edición (solo dueño) ----
    def _habilitar_form(self, si):
        for c in self.form.campos:
            c.habilitar(si)
        self.form.departamento.habilitar(si)
        if si:
            self.form._actualizar_ruc()

    def _seleccionado(self):
        iid = self.tabla.seleccionado()
        c = next((x for x in self.clientes if str(x["id"]) == str(iid)), None)
        if c is None:
            messagebox.showinfo("Clientes", "Seleccione un cliente de la lista.")
        return c

    def editar(self):
        if not self.editable:
            return
        c = self._seleccionado()
        if c is None:
            return
        self.form.cargar(c)
        self._habilitar_form(True)
        self.editando = c["id"]
        self.btn_guardar.config(state="normal")
        nombre = c["razon_social"] if c["tipo"] == TIPO_JUR else c["nombre"]
        self.lbl_modo.config(text=f"Editando:\n{nombre}")

    def borrar_todo(self):
        self.form.limpiar()
        self._habilitar_form(False)
        self.editando = None
        self.btn_guardar.config(state="disabled")
        self.lbl_modo.config(text="Seleccione un cliente\ny pulse Editar.")

    def guardar(self):
        if not self.editando:
            return
        if not self.form.validar():
            messagebox.showwarning("Revise los datos", "Corrija los campos marcados en rojo.")
            return
        cid = self.editando
        ok, _ = ejecutar(lambda: self.s.clientes.actualizar(self.sesion, cid, self.form.datos()), "Editar cliente")
        if ok:
            self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Cliente actualizado", "Los datos del cliente se guardaron correctamente.")

    def eliminar(self):
        c = self._seleccionado()
        if c is None:
            return
        nombre = c["razon_social"] if c["tipo"] == TIPO_JUR else c["nombre"]
        cuenta = "\nSu cuenta de acceso también se eliminará." if c.get("usuario_id") else ""
        aviso = (f"¿Eliminar al cliente {nombre}?\n\nPedidos que también se eliminarán: {c['n_pedidos']}.{cuenta}"
                 "\nLas boletas ya emitidas se conservan.\nEsta acción no se puede deshacer.")
        if not messagebox.askyesno("Eliminar cliente", aviso):
            return
        ok, _ = ejecutar(lambda: self.s.clientes.eliminar(self.sesion, c["id"]), "Eliminar cliente")
        if ok:
            if self.editando == c["id"]:
                self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Cliente eliminado", f"{nombre} fue eliminado.")


# ============================================================================ VENTAS
def emitir_venta(vista, sistema, sesion, datos_cliente, carrito, pedido_id=None, al_bitacora=None):
    """Emite la venta (árbol de problemas), avisa y pide el formato de la boleta. Devuelve True si se emitió."""
    try:
        ctx = sistema.ventas.emitir(sesion, datos_cliente, carrito, pedido_id)
    except ErrorNegocio as e:
        if al_bitacora:
            al_bitacora(getattr(e, "bitacora", []))
        messagebox.showwarning("No se pudo emitir la venta", str(e))
        return False
    except ErrorBD as e:
        messagebox.showerror("Base de datos", str(e))
        return False
    if al_bitacora:
        al_bitacora(ctx["bitacora"])
    messagebox.showinfo("Venta emitida", f"Boleta {ctx['numero']} por S/ {ctx['total']:.2f}.")
    exportar_boleta_elegida(vista, sistema, sesion, ctx["venta_id"])
    return True


def exportar_boleta_elegida(vista, sistema, sesion, venta_id):
    formato = C.pedir_formato(vista, "Boleta de venta", list(FORMATOS), "PDF")
    if not formato:
        return
    ok, ruta = ejecutar(lambda: exportar_boleta(*sistema.ventas.con_detalle(sesion, venta_id), formato), "Boleta")
    if ok:
        C.avisar_exportacion(ruta)


class SubPedidoPendiente(ttk.Frame):
    """Atender un pedido pendiente: se elige de la lista y la boleta sale con los datos del cliente del pedido."""
    COLS = [("codigo", "Código", 110, "w"), ("cliente", "Cliente", 200, "w"), ("doc", "DNI / RUC", 108, "w"),
            ("producto", "Producto", 220, "w"), ("cant", "Cant.", 50, "e"), ("importe", "Importe S/", 85, "e"),
            ("entrega", "Entrega", 85, "w"), ("dep", "Departamento", 100, "w")]
    TITULO_A_CRITERIO = {"codigo": "Código", "cliente": "Nombre", "entrega": "Fecha de entrega"}

    def __init__(self, padre, sistema, sesion, al_bitacora=None):
        super().__init__(padre, padding=8)
        self.s, self.sesion, self.al_bitacora, self.pendientes = sistema, sesion, al_bitacora, []
        self.barra = C.BarraBusqueda(self, ["Fecha de entrega", "Nombre", "Código", "Fecha de registro"], self.pintar)
        self.barra.pack(fill="x")
        cuerpo = ttk.Frame(self)
        cuerpo.pack(fill="both", expand=True)
        self.tabla = C.Tabla(cuerpo, self.COLS, alto=16, al_clic_titulo=lambda c: self.TITULO_A_CRITERIO.get(c)
                             and self.barra.ordenar_por(self.TITULO_A_CRITERIO[c]))
        self.tabla.pack(side="left", fill="both", expand=True)
        self.tabla.tree.bind("<<TreeviewSelect>>", lambda e: self.mostrar_detalle())
        lado = ttk.LabelFrame(cuerpo, text="Pedido seleccionado", padding=10)
        lado.pack(side="left", fill="y", padx=(8, 0))
        self.lbl_detalle = ttk.Label(lado, text="Seleccione un pedido de la lista.", justify="left", wraplength=260)
        self.lbl_detalle.pack(anchor="w")
        self.btn_emitir = ttk.Button(lado, text="Emitir boleta del pedido", style="Acento.TButton",
                                     command=self.emitir, state="disabled")
        self.btn_emitir.pack(fill="x", pady=(12, 0))
        self.refrescar()

    def refrescar(self):
        ok, filas = ejecutar(lambda: self.s.pedidos.pendientes(self.sesion))
        if ok:
            self.pendientes = filas
            self.pintar()

    def pintar(self):
        visibles = self.s.pedidos.buscar(self.pendientes, self.barra.texto())
        visibles = self.s.pedidos.ordenar(visibles, self.barra.criterio(), self.barra.descendente.get())
        self.tabla.llenar([(p["id"], (p["codigo"], p["cliente_mostrar"], p["documento"], p["producto"], p["cantidad"],
                                      f"{p['importe']:.2f}", V.fmt_fecha(p["fecha_entrega"]), p["departamento"]))
                           for p in visibles])
        self.barra.informar(len(visibles), len(self.pendientes))
        self.mostrar_detalle()

    def _seleccionado(self):
        iid = self.tabla.seleccionado()
        return next((p for p in self.pendientes if str(p["id"]) == str(iid)), None)

    def mostrar_detalle(self):
        p = self._seleccionado()
        if p is None:
            self.lbl_detalle.config(text="Seleccione un pedido de la lista.")
            self.btn_emitir.config(state="disabled")
            return
        lineas = [f"Pedido: {p['codigo']}", f"Cliente: {p['nombre']}", f"DNI: {p['dni']}"]
        if p["tipo"] == TIPO_JUR:
            lineas += [f"Razón social: {p['razon_social']}", f"RUC: {p['ruc']}"]
        lineas += ["", f"Producto: {p['producto']}", f"Cantidad: {p['cantidad']}",
                   f"Entrega: {V.fmt_fecha(p['fecha_entrega'])}", f"Dirección: {p['direccion']}",
                   "", f"Total: S/ {p['importe']:.2f}"]
        self.lbl_detalle.config(text="\n".join(lineas))
        self.btn_emitir.config(state="normal")

    def emitir(self):
        p = self._seleccionado()
        if p is None:
            messagebox.showinfo("Ventas", "Seleccione un pedido pendiente.")
            return
        cliente = {k: p[k] for k in ("tipo", "razon_social", "ruc", "dni", "nombre")}
        if emitir_venta(self, self.s, self.sesion, cliente, [{"producto_id": p["producto_id"], "cantidad": p["cantidad"]}],
                        p["id"], self.al_bitacora):
            self.refrescar()


class SubVentaDirecta(ttk.Frame):
    """Venta en mostrador: primero los datos personales del comprador y luego el carrito."""

    def __init__(self, padre, sistema, sesion, al_bitacora=None):
        super().__init__(padre, padding=8)
        self.s, self.sesion, self.al_bitacora = sistema, sesion, al_bitacora
        self.carrito, self.productos = [], {}
        self.cliente = C.FormularioCliente(self, con_contacto=False, titulo="1. Datos personales del comprador",
                                           al_cambiar=self._cliente_cambio)
        self.cliente.pack(fill="x")
        caja = ttk.LabelFrame(self, text="2. Carrito", padding=8)
        caja.pack(fill="both", expand=True, pady=(8, 0))
        fila = ttk.Frame(caja)
        fila.pack(fill="x")
        self.producto = C.Seleccion(fila, "Producto", ancho=48)
        self.cantidad = C.campo_cantidad(fila)
        self.cantidad.entrada.config(width=8)
        self.producto.pack(side="left", padx=(0, 8))
        self.cantidad.pack(side="left")
        self.btn_agregar = ttk.Button(fila, text="Agregar", command=self.agregar)
        self.btn_agregar.pack(side="left", padx=8, anchor="n", pady=(18, 0))
        self.lbl_bloqueo = ttk.Label(fila, text="", foreground=C.ROJO, font=("Segoe UI", 8))
        self.lbl_bloqueo.pack(side="left", anchor="n", pady=(22, 0))
        self.tabla = C.Tabla(caja, [("prod", "Producto", 320, "w"), ("cant", "Cant.", 60, "e"),
                                    ("pu", "Precio S/", 80, "e"), ("imp", "Importe S/", 90, "e")], alto=8)
        self.tabla.pack(fill="both", expand=True, pady=4)
        pie = ttk.Frame(caja)
        pie.pack(fill="x")
        self.lbl_total = ttk.Label(pie, text="TOTAL: S/ 0.00", font=("Segoe UI", 12, "bold"))
        self.lbl_total.pack(side="left")
        self.btn_emitir = ttk.Button(pie, text="Emitir venta y boleta", style="Acento.TButton", command=self.emitir)
        self.btn_emitir.pack(side="right")
        ttk.Button(pie, text="Borrar todo", command=self.borrar_todo).pack(side="right", padx=6)
        self.btn_quitar = ttk.Button(pie, text="Quitar", command=self.quitar)
        self.btn_quitar.pack(side="right")
        self.refrescar()

    def refrescar(self):
        ok, prods = ejecutar(self.s.productos.listar)
        if ok:
            self.productos = {p["id"]: p for p in prods}
            self.producto.cargar([(p["id"], texto_producto(p)) for p in prods], conservar=True)
        self.pintar()
        self._bloquear()

    def _cliente_cambio(self):
        if not hasattr(self, "lbl_bloqueo"):
            return
        dni = self.cliente.dni.var.get()
        if len(dni) == 8 and not self.cliente.nombre.get():
            try:
                c = self.s.clientes.por_dni(self.sesion, dni)
            except (ErrorNegocio, ErrorBD):
                c = None
            if c:
                self.cliente.cargar(c)
                return
        self._bloquear()

    def _bloquear(self):
        """Sin datos personales del comprador no se puede usar el carrito."""
        listo = self.cliente.identidad_valida()
        self.producto.habilitar(listo)
        self.cantidad.habilitar(listo)
        for b in (self.btn_agregar, self.btn_quitar, self.btn_emitir):
            b.config(state="normal" if listo else "disabled")
        self.lbl_bloqueo.config(text="" if listo else "Complete primero los datos personales del comprador.")

    def pintar(self):
        filas, importes = [], []
        for n, it in enumerate(self.carrito):
            p = self.productos.get(it["producto_id"])
            if p is None:
                continue
            imp = round(p["precio"] * it["cantidad"], 2)
            importes.append(imp)
            filas.append((n, (p["descripcion"], it["cantidad"], f"{p['precio']:.2f}", f"{imp:.2f}")))
        self.tabla.llenar(filas)
        self.lbl_total.config(text=f"TOTAL: S/ {suma_dv(importes):.2f}")

    def agregar(self):
        if not self.cliente.identidad_valida():
            self.cliente.validar()
            return
        if not all([self.producto.validar(), self.cantidad.validar()]):
            return
        pid, cant = self.producto.clave(), int(self.cantidad.get())
        prod = self.productos[pid]
        existente = next((i for i in self.carrito if i["producto_id"] == pid), None)
        nueva = cant + (existente["cantidad"] if existente else 0)
        if nueva > prod["stock"]:
            self.cantidad.error(f"Stock disponible: {prod['stock']}.")
            return
        if nueva > 999:
            self.cantidad.error("Máximo 999 unidades por producto.")
            return
        if existente:
            existente["cantidad"] = nueva
        elif len(self.carrito) >= 50:
            self.cantidad.error("Máximo 50 productos distintos.")
            return
        else:
            self.carrito.append({"producto_id": pid, "cantidad": cant})
        self.cantidad.set("")
        self.pintar()

    def quitar(self):
        iid = self.tabla.seleccionado()
        if iid is None:
            messagebox.showinfo("Carrito", "Seleccione una línea del carrito.")
            return
        del self.carrito[int(iid)]
        self.pintar()

    def borrar_todo(self):
        self.carrito = []
        self.cliente.limpiar()
        self.producto.limpiar()
        self.cantidad.set("")
        self.pintar()
        self._bloquear()

    def emitir(self):
        if not self.cliente.validar():
            messagebox.showwarning("Revise los datos", "Complete los datos personales del comprador.")
            return
        if not self.carrito:
            messagebox.showwarning("Carrito vacío", "Agregue al menos un producto.")
            return
        if emitir_venta(self, self.s, self.sesion, self.cliente.datos(), self.carrito, None, self.al_bitacora):
            self.borrar_todo()
            self.refrescar()


class SubBoletas(ttk.Frame):
    COLS = [("num", "Boleta", 115, "w"), ("fecha", "Fecha", 120, "w"), ("cliente", "Cliente", 190, "w"),
            ("doc", "DNI / RUC", 108, "w"), ("pedido", "Pedido", 110, "w"), ("productos", "Productos", 280, "w"),
            ("total", "Total S/", 80, "e"), ("usuario", "Atendió", 80, "w")]

    def __init__(self, padre, sistema, sesion):
        super().__init__(padre, padding=8)
        self.s, self.sesion, self.ventas = sistema, sesion, []
        arriba = ttk.Frame(self)
        arriba.pack(fill="x")
        self.buscar = C.Campo(arriba, "Buscar por cliente, DNI, boleta o pedido", "busqueda", ancho=36)
        self.buscar.pack(side="left")
        self.buscar.var.trace_add("write", lambda *a: self.pintar())
        ttk.Button(arriba, text="Exportar boleta seleccionada", style="Acento.TButton",
                   command=self.exportar).pack(side="left", anchor="n", padx=10, pady=(18, 0))
        self.lbl_info = ttk.Label(arriba, text="")
        self.lbl_info.pack(side="left", anchor="n", pady=(22, 0))
        self.tabla = C.Tabla(self, self.COLS, alto=18, al_doble_clic=self.exportar)
        self.tabla.pack(fill="both", expand=True)
        self.refrescar()

    def refrescar(self):
        ok, ventas = ejecutar(lambda: self.s.ventas.listar(self.sesion))
        if ok:
            self.ventas = ventas
            self.pintar()

    def pintar(self):
        texto = self.buscar.get()
        visibles = filtrar_rec(self.ventas, lambda v: coincide_busqueda(
            v, texto, ("cliente", "razon_social", "dni", "ruc", "serie_numero", "codigo_pedido", "productos"))) \
            if texto else self.ventas
        self.tabla.llenar([(v["id"], (v["serie_numero"], V.fmt_fecha_hora(v["fecha"]), v["cliente_mostrar"],
                                      v["ruc"] or v["dni"], v.get("codigo_pedido") or "Venta directa",
                                      v.get("productos") or "", f"{v['total']:.2f}", v["usuario"])) for v in visibles])
        self.lbl_info.config(text=f"Mostrando {len(visibles)} de {len(self.ventas)}")

    def exportar(self):
        iid = self.tabla.seleccionado()
        if iid is None:
            messagebox.showinfo("Boletas", "Seleccione una boleta.")
            return
        exportar_boleta_elegida(self, self.s, self.sesion, int(iid))


class TabVentas(ttk.Frame):
    """Ventas en tres partes separadas: pedido pendiente, venta directa y boletas emitidas."""

    def __init__(self, padre, sistema, sesion, al_bitacora=None):
        super().__init__(padre, padding=4)
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self.pendiente = SubPedidoPendiente(self.nb, sistema, sesion, al_bitacora)
        self.directa = SubVentaDirecta(self.nb, sistema, sesion, al_bitacora)
        self.boletas = SubBoletas(self.nb, sistema, sesion)
        self.nb.add(self.pendiente, text="  Atender pedido pendiente  ")
        self.nb.add(self.directa, text="  Venta directa  ")
        titulo = "Boletas emitidas" if sesion.puede("ver_ventas") else "Mis boletas emitidas"
        self.nb.add(self.boletas, text=f"  {titulo}  ")
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.refrescar())

    def refrescar(self):
        for sub in (self.pendiente, self.directa, self.boletas):
            sub.refrescar()


# ============================================================================ USUARIOS (solo dueño)
class TabUsuarios(ttk.Frame):
    COLS = [("usuario", "Usuario", 120, "w"), ("rol", "Rol", 90, "w"), ("estado", "Estado", 90, "w"),
            ("nombre", "Nombre", 200, "w"), ("dni", "DNI", 85, "w"), ("tel", "Teléfono", 90, "w"),
            ("dep", "Departamento", 105, "w"), ("creado", "Creado", 120, "w")]

    def __init__(self, padre, sistema, sesion):
        super().__init__(padre, padding=8)
        self.s, self.sesion = sistema, sesion
        caja = ttk.LabelFrame(self, text="Crear cuenta de trabajador", padding=8)
        caja.pack(fill="x")
        self.usuario = C.Campo(caja, "Usuario", "usuario", 20, V.v_usuario, ancho=24)
        self.clave = C.campo_clave(caja, ancho=24)
        self.confirma = C.campo_clave(caja, "Repita la clave",
                                      lambda v: None if v == self.clave.get() else "Las claves no coinciden.", ancho=24)
        for i, w in enumerate((self.usuario, self.clave, self.confirma)):
            w.grid(row=0, column=i, sticky="w", padx=(0, 10))
        ttk.Label(caja, text="El trabajador registrará sus datos personales la primera vez que inicie sesión.",
                  foreground="#666").grid(row=1, column=0, columnspan=3, sticky="w")
        bot = ttk.Frame(caja)
        bot.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Button(bot, text="Crear trabajador", style="Acento.TButton", command=self.crear).pack(side="left")
        ttk.Button(bot, text="Borrar todo", command=self.borrar_todo).pack(side="left", padx=6)
        acciones = ttk.Frame(self)
        acciones.pack(fill="x", pady=(8, 4))
        ttk.Button(acciones, text="Activar o desactivar seleccionado", command=self.alternar).pack(side="left")
        ttk.Button(acciones, text="Eliminar usuario seleccionado", command=self.eliminar).pack(side="left", padx=6)
        self.tabla = C.Tabla(self, self.COLS, alto=18)
        self.tabla.pack(fill="both", expand=True)
        self.usuarios = []
        self.refrescar()

    def refrescar(self):
        ok, filas = ejecutar(lambda: self.s.acceso.listar_usuarios(self.sesion))
        if ok:
            from config import NOMBRE_ROL
            self.usuarios = filas
            self.tabla.llenar([(u["id"], (u["usuario"], NOMBRE_ROL.get(u["rol"], u["rol"]),
                                          "Activo" if u["activo"] else "Desactivado",
                                          u["nombre"] or ("Sin datos" if u["rol"] == "trabajador" else ""),
                                          u["dni"] or "", u["telefono"] or "", u["departamento"] or "",
                                          V.fmt_fecha_hora(u["creado"]))) for u in filas])

    def borrar_todo(self):
        for c in (self.usuario, self.clave, self.confirma):
            c.set("")

    def crear(self):
        if not all([self.usuario.validar(), self.clave.validar(), self.confirma.validar()]):
            return
        ok, _ = ejecutar(lambda: self.s.acceso.crear_trabajador(self.sesion, self.usuario.get(), self.clave.get()),
                         "Usuarios")
        if ok:
            self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Trabajador creado", "La cuenta del trabajador fue creada.")

    def _seleccionado(self):
        iid = self.tabla.seleccionado()
        u = next((x for x in self.usuarios if str(x["id"]) == str(iid)), None)
        if u is None:
            messagebox.showinfo("Usuarios", "Seleccione un usuario.")
        elif u["rol"] == "dueno":
            messagebox.showinfo("Usuarios", "La cuenta del dueño no se puede desactivar ni eliminar.")
            return None
        return u

    def alternar(self):
        u = self._seleccionado()
        if u is None:
            return
        ok, _ = ejecutar(lambda: self.s.acceso.cambiar_activo(self.sesion, u["id"], not u["activo"]), "Usuarios")
        if ok:
            self.refrescar()

    def eliminar(self):
        u = self._seleccionado()
        if u is None:
            return
        extra = ("Sus datos personales también se eliminarán." if u["rol"] == "trabajador"
                 else "Sus datos de cliente, pedidos y boletas se conservan.")
        if not messagebox.askyesno("Eliminar usuario", f"¿Eliminar la cuenta {u['usuario']}?\n{extra}"):
            return
        ok, _ = ejecutar(lambda: self.s.acceso.eliminar_usuario(self.sesion, u["id"]), "Usuarios")
        if ok:
            self.refrescar()
            messagebox.showinfo("Usuario eliminado", f"La cuenta {u['usuario']} fue eliminada.")


# ============================================================================ ÁRBOL (solo dueño)
class TabArbol(ttk.Frame):
    def __init__(self, padre):
        super().__init__(padre, padding=8)
        ttk.Label(self, text="Un problema grande se divide en subproblemas pequeños; el árbol se dibuja y se "
                             "resuelve con funciones recursivas.").pack(anchor="w")
        cuerpo = ttk.Frame(self)
        cuerpo.pack(fill="both", expand=True, pady=6)
        self.arbol = ttk.Treeview(cuerpo, columns=("desc",), height=22)
        self.arbol.heading("#0", text="Problema / subproblema")
        self.arbol.heading("desc", text="Cómo se resuelve")
        self.arbol.column("#0", width=330)
        self.arbol.column("desc", width=460)
        C.poblar_arbol(self.arbol, "", ARBOL_PROBLEMAS)
        self.arbol.pack(side="left", fill="both", expand=True)
        lateral = ttk.LabelFrame(cuerpo, text="Bitácora de la última venta", padding=6)
        lateral.pack(side="left", fill="both", padx=(8, 0))
        self.texto = tk.Text(lateral, width=44, height=22, state="disabled", wrap="word")
        self.texto.pack(fill="both", expand=True)

    def mostrar_bitacora(self, lineas):
        self.texto.config(state="normal")
        self.texto.delete("1.0", "end")
        self.texto.insert("1.0", "\n".join(lineas))
        self.texto.config(state="disabled")
