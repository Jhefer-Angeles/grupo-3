# -*- coding: utf-8 -*-
"""
CAPA DE PRESENTACIÓN - interfaz del cliente.
El cliente solo ve y edita SUS pedidos y descarga SUS boletas (en PDF, modelo SUNAT).
"""
import datetime as dt
from tkinter import ttk, messagebox

from config import TIPO_JUR
from negocio import validaciones as V
from negocio.servicios import CRITERIOS_PEDIDOS
from exportacion.documentos import exportar_boleta
from presentacion import componentes as C
from presentacion.vistas_personal import ejecutar, texto_producto


class TabMisPedidos(ttk.Frame):
    COLS = [("codigo", "Código", 115, "w"), ("registrado", "Registrado", 120, "w"),
            ("producto", "Producto", 240, "w"), ("cant", "Cant.", 55, "e"), ("importe", "Importe S/", 95, "e"),
            ("entrega", "Entrega", 90, "w"), ("dep", "Departamento", 105, "w"), ("estado", "Estado", 85, "w")]
    TITULO_A_CRITERIO = {"codigo": "Código", "registrado": "Fecha de registro", "entrega": "Fecha de entrega"}

    def __init__(self, padre, sistema, sesion):
        super().__init__(padre, padding=8)
        self.s, self.sesion = sistema, sesion
        self.pedidos, self.editando, self.fecha_original, self.perfil = [], None, None, None

        self.lbl_perfil = ttk.Label(self, text="", style="Titulo.TLabel")
        self.lbl_perfil.pack(anchor="w")
        caja = ttk.LabelFrame(self, text="Hacer un pedido", padding=8)
        caja.pack(fill="x", pady=(4, 0))
        self.lbl_modo = ttk.Label(caja, text="Nuevo pedido", style="Titulo.TLabel")
        self.lbl_modo.grid(row=0, column=0, columnspan=4, sticky="w")
        self.producto = C.Seleccion(caja, "Producto", ancho=46)
        self.cantidad = C.campo_cantidad(caja)
        self.fecha = C.SelectorFecha(caja)
        self.departamento = C.seleccion_departamento(caja, "Departamento de entrega")
        self.direccion = C.Campo(caja, "Dirección de entrega", "texto", final=V.v_direccion, ancho=40)
        self.producto.grid(row=1, column=0, columnspan=2, sticky="w", padx=(0, 10))
        self.cantidad.grid(row=1, column=2, sticky="w", padx=(0, 10))
        self.fecha.grid(row=1, column=3, sticky="w")
        self.departamento.grid(row=2, column=0, sticky="w", padx=(0, 10))
        self.direccion.grid(row=2, column=1, columnspan=2, sticky="w")
        bot = ttk.Frame(caja)
        bot.grid(row=3, column=0, columnspan=4, sticky="w", pady=(4, 0))
        self.btn_pedir = ttk.Button(bot, text="Hacer pedido", style="Acento.TButton", command=self.pedir)
        self.btn_guardar = ttk.Button(bot, text="Guardar cambios", command=self.guardar_cambios, state="disabled")
        self.btn_cancelar_ed = ttk.Button(bot, text="Cancelar edición", command=self.borrar_todo, state="disabled")
        for b in (self.btn_pedir, self.btn_guardar, self.btn_cancelar_ed):
            b.pack(side="left", padx=(0, 6))
        ttk.Button(bot, text="Borrar todo", command=self.borrar_todo).pack(side="left", padx=(0, 6))

        self.barra = C.BarraBusqueda(self, [c for c in CRITERIOS_PEDIDOS if c != "Nombre"], self.pintar,
                                     "Buscar por código o producto")
        self.barra.pack(fill="x", pady=(8, 0))
        acciones = ttk.Frame(self)
        acciones.pack(fill="x", pady=(0, 4))
        ttk.Button(acciones, text="Editar pedido seleccionado", command=self.editar).pack(side="left", padx=(0, 6))
        ttk.Button(acciones, text="Cancelar pedido seleccionado", command=self.cancelar).pack(side="left", padx=(0, 6))
        ttk.Button(acciones, text="Eliminar pedido seleccionado", command=self.eliminar).pack(side="left")
        self.tabla = C.Tabla(self, self.COLS, alto=12, al_doble_clic=self.editar,
                             al_clic_titulo=lambda c: self.TITULO_A_CRITERIO.get(c) and
                             self.barra.ordenar_por(self.TITULO_A_CRITERIO[c]))
        self.tabla.pack(fill="both", expand=True)
        self.refrescar()

    def refrescar(self):
        ok, perfil = ejecutar(lambda: self.s.clientes.perfil(self.sesion))
        if ok and perfil:
            self.perfil = perfil
            nombre = perfil["razon_social"] if perfil["tipo"] == TIPO_JUR else perfil["nombre"]
            doc = f"RUC {perfil['ruc']}" if perfil["tipo"] == TIPO_JUR else f"DNI {perfil['dni']}"
            self.lbl_perfil.config(text=f"Cliente: {nombre}  ·  {doc}  ·  Tel. {perfil['telefono']}")
            if not self.editando and not self.direccion.get():
                self.direccion.set(perfil["direccion"])
                self.departamento.elegir(perfil["departamento"])
        ok, prods = ejecutar(self.s.productos.listar)
        if ok:
            self.producto.cargar([(p["id"], texto_producto(p)) for p in prods], conservar=True)
        ok, pedidos = ejecutar(lambda: self.s.pedidos.listar(self.sesion))
        if ok:
            self.pedidos = pedidos
            self.pintar()

    def pintar(self):
        visibles = self.s.pedidos.buscar(self.pedidos, self.barra.texto())
        visibles = self.s.pedidos.ordenar(visibles, self.barra.criterio(), self.barra.descendente.get())
        self.tabla.llenar([(p["id"], (p["codigo"], V.fmt_fecha_hora(p["creado"]), p["producto"], p["cantidad"],
                                      f"{p['importe']:.2f}", V.fmt_fecha(p["fecha_entrega"]), p["departamento"],
                                      p["estado"])) for p in visibles])
        self.barra.informar(len(visibles), len(self.pedidos))

    def borrar_todo(self):
        self.producto.limpiar()
        self.cantidad.set("")
        self.fecha.limpiar()
        self.direccion.set(self.perfil["direccion"] if self.perfil else "")
        self.departamento.elegir(self.perfil["departamento"] if self.perfil else "Cajamarca")
        self.editando, self.fecha_original = None, None
        self.btn_pedir.config(state="normal")
        self.btn_guardar.config(state="disabled")
        self.btn_cancelar_ed.config(state="disabled")
        self.lbl_modo.config(text="Nuevo pedido")

    def _validar(self):
        ok = all([self.producto.validar(), self.cantidad.validar(), self.fecha.validar(self.fecha_original),
                  self.departamento.validar(), self.direccion.validar()])
        if not ok:
            messagebox.showwarning("Revise los datos", "Corrija los campos marcados en rojo.")
        return ok

    def _datos(self):
        return {"departamento": self.departamento.clave(), "direccion": self.direccion.get(),
                "producto_id": self.producto.clave(), "cantidad": int(self.cantidad.get()),
                "fecha_entrega": self.fecha.iso()}

    def pedir(self):
        if not self._validar():
            return
        ok, codigo = ejecutar(lambda: self.s.pedidos.registrar(self.sesion, self._datos()), "No se pudo registrar")
        if ok:
            self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Pedido registrado", f"Su pedido {codigo} se registró correctamente.")

    def _seleccionado(self):
        iid = self.tabla.seleccionado()
        if iid is None:
            messagebox.showinfo("Mis pedidos", "Seleccione un pedido de la lista.")
            return None
        return next((p for p in self.pedidos if p["id"] == int(iid)), None)

    def editar(self):
        p = self._seleccionado()
        if p is None:
            return
        if p["estado"] != "Pendiente":
            messagebox.showinfo("Mis pedidos", "Solo se pueden editar pedidos pendientes.")
            return
        self.borrar_todo()
        self.producto.elegir(p["producto_id"])
        self.cantidad.set(p["cantidad"])
        self.fecha_original = p["fecha_entrega"]
        self.fecha.fijar(dt.date.fromisoformat(p["fecha_entrega"]))
        self.departamento.elegir(p["departamento"])
        self.direccion.set(p["direccion"])
        self.editando = p["id"]
        self.btn_pedir.config(state="disabled")
        self.btn_guardar.config(state="normal")
        self.btn_cancelar_ed.config(state="normal")
        self.lbl_modo.config(text=f"Editando su pedido {p['codigo']}")

    def guardar_cambios(self):
        if not self.editando or not self._validar():
            return
        pid = self.editando
        ok, _ = ejecutar(lambda: self.s.pedidos.actualizar(self.sesion, pid, self._datos()), "No se pudo guardar")
        if ok:
            self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Pedido actualizado", "Sus cambios se guardaron correctamente.")

    def cancelar(self):
        p = self._seleccionado()
        if p is None:
            return
        if not messagebox.askyesno("Cancelar pedido", f"¿Desea cancelar el pedido {p['codigo']}?"):
            return
        ok, _ = ejecutar(lambda: self.s.pedidos.cancelar(self.sesion, p["id"]), "Mis pedidos")
        if ok:
            self.refrescar()
            messagebox.showinfo("Pedido cancelado", f"El pedido {p['codigo']} fue cancelado.")


    def eliminar(self):
        p = self._seleccionado()
        if p is None:
            return
        if p["estado"] == "Entregado":
            messagebox.showinfo("Mis pedidos", "Este pedido ya fue entregado y queda en su historial con su boleta.")
            return
        if not messagebox.askyesno("Eliminar pedido", f"¿Eliminar definitivamente su pedido {p['codigo']}?"):
            return
        ok, _ = ejecutar(lambda: self.s.pedidos.eliminar(self.sesion, p["id"]), "Mis pedidos")
        if ok:
            if self.editando == p["id"]:
                self.borrar_todo()
            self.refrescar()
            messagebox.showinfo("Pedido eliminado", f"Su pedido {p['codigo']} fue eliminado.")


class TabMisBoletas(ttk.Frame):
    COLS = [("num", "Boleta", 120, "w"), ("fecha", "Fecha", 125, "w"), ("pedido", "Pedido", 115, "w"),
            ("productos", "Productos", 380, "w"), ("total", "Total S/", 90, "e")]

    def __init__(self, padre, sistema, sesion):
        super().__init__(padre, padding=8)
        self.s, self.sesion = sistema, sesion
        ttk.Label(self, text="Sus boletas de venta electrónicas se descargan en PDF con el modelo SUNAT.").pack(anchor="w")
        acciones = ttk.Frame(self)
        acciones.pack(fill="x", pady=6)
        ttk.Button(acciones, text="Descargar boleta en PDF", style="Acento.TButton",
                   command=self.descargar).pack(side="left")
        self.lbl_info = ttk.Label(acciones, text="")
        self.lbl_info.pack(side="left", padx=10)
        self.tabla = C.Tabla(self, self.COLS, alto=18, al_doble_clic=self.descargar)
        self.tabla.pack(fill="both", expand=True)
        self.refrescar()

    def refrescar(self):
        ok, ventas = ejecutar(lambda: self.s.ventas.listar(self.sesion))
        if ok:
            self.tabla.llenar([(v["id"], (v["serie_numero"], V.fmt_fecha_hora(v["fecha"]),
                                          v.get("codigo_pedido") or "Compra directa", v.get("productos") or "",
                                          f"{v['total']:.2f}")) for v in ventas])
            self.lbl_info.config(text=f"Boletas: {len(ventas)}")

    def descargar(self):
        iid = self.tabla.seleccionado()
        if iid is None:
            messagebox.showinfo("Mis boletas", "Seleccione una boleta.")
            return
        ok, ruta = ejecutar(lambda: exportar_boleta(*self.s.ventas.con_detalle(self.sesion, int(iid)), "PDF"),
                            "Boleta")
        if ok:
            C.avisar_exportacion(ruta)
