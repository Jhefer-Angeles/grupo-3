# -*- coding: utf-8 -*-
"""
CAPA DE PRESENTACIÓN - editar perfil.
Todos pueden cambiar su clave. El cliente además actualiza sus datos personales (el DNI no cambia).
"""
import tkinter as tk
from tkinter import ttk, messagebox

from config import ROL_CLIENTE, ROL_TRABAJADOR
from negocio import validaciones as V
from presentacion import componentes as C
from presentacion.acceso import AYUDA_CLAVE
from presentacion.vistas_personal import ejecutar


class PanelPerfil(ttk.Frame):
    def __init__(self, padre, sistema, sesion):
        super().__init__(padre, padding=14)
        self.s, self.sesion = sistema, sesion
        ttk.Label(self, text="Editar perfil", font=("Segoe UI", 16, "bold"), foreground=C.AMBAR).pack(anchor="w")
        ttk.Label(self, text=f"Usuario: {sesion.usuario}  ·  Rol: {sesion.nombre_rol}").pack(anchor="w", pady=(0, 10))
        cuerpo = ttk.Frame(self)
        cuerpo.pack(fill="x")

        caja = ttk.LabelFrame(cuerpo, text="Cambiar clave", padding=10)
        caja.pack(side="left", fill="y", anchor="n", padx=(0, 12))
        self.actual = C.campo_clave(caja, "Clave actual", V.v_clave_login)
        self.nueva = C.campo_clave(caja, "Clave nueva")
        self.repite = C.campo_clave(caja, "Repita la clave nueva",
                                    lambda v: None if v == self.nueva.get() else "Las claves no coinciden.")
        for w in (self.actual, self.nueva, self.repite):
            w.pack(fill="x")
        self.ver = tk.BooleanVar(value=False)
        ttk.Checkbutton(caja, text="Mostrar claves", variable=self.ver, command=self._ver).pack(anchor="w")
        ttk.Label(caja, text=AYUDA_CLAVE, foreground="#666", wraplength=260, font=("Segoe UI", 8)).pack(anchor="w")
        bot = ttk.Frame(caja)
        bot.pack(fill="x", pady=(8, 0))
        ttk.Button(bot, text="Cambiar clave", style="Acento.TButton", command=self.cambiar_clave).pack(side="left")
        ttk.Button(bot, text="Borrar todo", command=self.borrar_claves).pack(side="left", padx=6)

        self.cliente = self.persona = None
        if sesion.rol == ROL_TRABAJADOR:
            datos = ttk.Frame(cuerpo)
            datos.pack(side="left", fill="both", expand=True, anchor="n")
            self.persona = C.FormularioPersona(datos, "Mis datos personales")
            self.persona.pack(fill="x")
            bot2 = ttk.Frame(datos)
            bot2.pack(fill="x", pady=(6, 0))
            ttk.Button(bot2, text="Guardar mis datos", style="Acento.TButton",
                       command=self.guardar_persona).pack(side="left")
            ttk.Button(bot2, text="Deshacer cambios", command=self.refrescar).pack(side="left", padx=6)
        if sesion.rol == ROL_CLIENTE:
            datos = ttk.Frame(cuerpo)
            datos.pack(side="left", fill="both", expand=True, anchor="n")
            self.cliente = C.FormularioCliente(datos, con_contacto=True, titulo="Mis datos personales")
            self.cliente.pack(fill="x")
            ttk.Label(datos, text="El DNI no se puede cambiar.", foreground="#666").pack(anchor="w")
            bot2 = ttk.Frame(datos)
            bot2.pack(fill="x", pady=(6, 0))
            ttk.Button(bot2, text="Guardar mis datos", style="Acento.TButton", command=self.guardar_datos).pack(side="left")
            ttk.Button(bot2, text="Deshacer cambios", command=self.refrescar).pack(side="left", padx=6)
        self.refrescar()

    def _ver(self):
        for c in (self.actual, self.nueva, self.repite):
            c.mostrar_texto(self.ver.get())

    def refrescar(self):
        if self.persona is not None:
            ok, ficha = ejecutar(lambda: self.s.acceso.datos_trabajador(self.sesion))
            if ok and ficha:
                self.persona.cargar(ficha)
        if self.cliente is None:
            return
        ok, perfil = ejecutar(lambda: self.s.clientes.perfil(self.sesion))
        if ok and perfil:
            self.cliente.cargar(perfil)
            self.cliente.dni.habilitar(False)

    def borrar_claves(self):
        for c in (self.actual, self.nueva, self.repite):
            c.set("")

    def cambiar_clave(self):
        if not all([self.actual.validar(), self.nueva.validar(), self.repite.validar()]):
            return
        ok, _ = ejecutar(lambda: self.s.acceso.cambiar_clave(self.sesion, self.actual.get(), self.nueva.get()),
                         "Cambiar clave")
        if ok:
            self.borrar_claves()
            messagebox.showinfo("Clave cambiada", "Su clave se cambió correctamente.")

    def guardar_datos(self):
        if not self.cliente.validar():
            messagebox.showwarning("Revise los datos", "Corrija los campos marcados en rojo.")
            return
        ok, _ = ejecutar(lambda: self.s.clientes.actualizar_perfil(self.sesion, self.cliente.datos()), "Mis datos")
        if ok:
            self.refrescar()
            messagebox.showinfo("Datos guardados", "Sus datos personales se actualizaron correctamente.")

    def guardar_persona(self):
        if not self.persona.validar():
            messagebox.showwarning("Revise los datos", "Corrija los campos marcados en rojo.")
            return
        ok, _ = ejecutar(lambda: self.s.acceso.guardar_datos_trabajador(self.sesion, self.persona.datos()), "Mis datos")
        if ok:
            self.refrescar()
            messagebox.showinfo("Datos guardados", "Sus datos personales se actualizaron correctamente.")
