# -*- coding: utf-8 -*-
"""
CAPA DE PRESENTACIÓN - login único para todos (dueño, trabajador y cliente).
- Primera vez: se crea la cuenta del dueño.
- Luego: «Iniciar sesión» (todos) y «Registrarse» (solo clientes; a los trabajadores los crea el dueño).
"""
import tkinter as tk
from tkinter import ttk, messagebox

from errores import ErrorNegocio, ErrorBD
from negocio import validaciones as V
from presentacion import componentes as C


AYUDA_CLAVE = "La clave lleva de 8 a 20 caracteres con letras, números y un carácter especial como # $ % & @ !"


def campos_cuenta(padre, fila=0):
    usuario = C.Campo(padre, "Usuario", "usuario", 20, V.v_usuario, ancho=28)
    clave = C.campo_clave(padre)
    confirma = C.campo_clave(padre, "Repita la clave", lambda v: None if v == clave.get() else "Las claves no coinciden.")
    for i, w in enumerate((usuario, clave, confirma)):
        w.grid(row=fila + i, column=0, sticky="ew")
    ver = tk.BooleanVar(value=False)
    ttk.Checkbutton(padre, text="Mostrar claves", variable=ver,
                    command=lambda: [c.mostrar_texto(ver.get()) for c in (clave, confirma)]).grid(
        row=fila + 3, column=0, sticky="w")
    ttk.Label(padre, text=AYUDA_CLAVE, foreground="#666", wraplength=260, font=("Segoe UI", 8)).grid(
        row=fila + 4, column=0, sticky="w")
    return usuario, clave, confirma


def encabezado(padre):
    ttk.Label(padre, text="Cervecería Cajacha", font=("Segoe UI", 24, "bold"), foreground=C.AMBAR).pack()
    ttk.Label(padre, text="Tienda virtual · Pedidos y ventas").pack(pady=(0, 12))


class PantallaConfiguracion(ttk.Frame):
    """Solo aparece la primera vez: crea la cuenta del dueño."""

    def __init__(self, padre, sistema, al_terminar):
        super().__init__(padre)
        self.s, self.al_terminar = sistema, al_terminar
        centro = ttk.Frame(self)
        centro.place(relx=0.5, rely=0.42, anchor="center")
        encabezado(centro)
        caja = ttk.LabelFrame(centro, text="Configuración inicial: cuenta del dueño", padding=16)
        caja.pack()
        ttk.Label(caja, text="El dueño tendrá acceso a todos los datos.\nGuarde bien su usuario y clave.",
                  foreground="#555").grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.usuario, self.clave, self.confirma = campos_cuenta(caja, 1)
        ttk.Button(caja, text="Crear cuenta del dueño", style="Acento.TButton", command=self.crear).grid(
            row=6, column=0, sticky="ew", pady=(8, 0))

    def crear(self):
        if not all([self.usuario.validar(), self.clave.validar(), self.confirma.validar()]):
            return
        try:
            self.s.acceso.crear_dueno(self.usuario.get(), self.clave.get())
        except (ErrorNegocio, ErrorBD) as e:
            messagebox.showwarning("Configuración", str(e))
            return
        messagebox.showinfo("Listo", "Cuenta del dueño creada. Ahora inicie sesión.")
        self.al_terminar()


class PantallaAcceso(ttk.Frame):
    def __init__(self, padre, sistema, al_ingresar):
        super().__init__(padre)
        self.s, self.al_ingresar = sistema, al_ingresar
        centro = ttk.Frame(self)
        centro.place(relx=0.5, rely=0.45, anchor="center")
        encabezado(centro)
        self.nb = ttk.Notebook(centro)
        self.nb.pack()

        # ---- iniciar sesión ----
        t1 = ttk.Frame(self.nb, padding=16)
        self.nb.add(t1, text="  Iniciar sesión  ")
        ttk.Label(t1, text="Dueño, trabajadores y clientes ingresan aquí.", foreground="#555").grid(
            row=0, column=0, sticky="w", pady=(0, 6))
        self.l_usuario = C.Campo(t1, "Usuario", "usuario", 20, V.v_usuario, ancho=30)
        self.l_clave = C.campo_clave(t1, "Clave", V.v_clave_login, ancho=30)
        self.l_usuario.grid(row=1, column=0, sticky="ew")
        self.l_clave.grid(row=2, column=0, sticky="ew")
        self.ver = tk.BooleanVar(value=False)
        ttk.Checkbutton(t1, text="Mostrar clave", variable=self.ver,
                        command=lambda: self.l_clave.mostrar_texto(self.ver.get())).grid(row=3, column=0, sticky="w")
        ttk.Button(t1, text="Ingresar", style="Acento.TButton", command=self.ingresar).grid(
            row=4, column=0, sticky="ew", pady=(8, 4))
        self.msg = ttk.Label(t1, text="", foreground=C.ROJO, wraplength=300)
        self.msg.grid(row=5, column=0, sticky="w")
        for c in (self.l_usuario, self.l_clave):
            c.entrada.bind("<Return>", lambda e: self.ingresar())

        # ---- registrarse (clientes) ----
        t2 = ttk.Frame(self.nb, padding=12)
        self.nb.add(t2, text="  Registrarse  ")
        cuenta = ttk.LabelFrame(t2, text="Cuenta", padding=8)
        cuenta.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.r_usuario, self.r_clave, self.r_confirma = campos_cuenta(cuenta)
        self.cliente = C.FormularioCliente(t2, con_contacto=True, titulo="Datos personales")
        self.cliente.grid(row=0, column=1, sticky="nsew")
        bot = ttk.Frame(t2)
        bot.grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(bot, text="Crear mi cuenta", style="Acento.TButton", command=self.registrar).pack(side="left")
        ttk.Button(bot, text="Borrar todo", command=self.borrar_registro).pack(side="left", padx=6)

    def ingresar(self):
        if not all([self.l_usuario.validar(), self.l_clave.validar()]):
            return
        try:
            sesion = self.s.acceso.iniciar_sesion(self.l_usuario.get(), self.l_clave.get())
        except (ErrorNegocio, ErrorBD) as e:
            self.msg.config(text=str(e))
            self.l_clave.set("")
            return
        self.al_ingresar(sesion)

    def borrar_registro(self):
        for c in (self.r_usuario, self.r_clave, self.r_confirma):
            c.set("")
        self.cliente.limpiar()

    def registrar(self):
        ok = all([self.r_usuario.validar(), self.r_clave.validar(), self.r_confirma.validar(),
                  self.cliente.validar()])
        if not ok:
            messagebox.showwarning("Revise los datos", "Corrija los campos marcados en rojo.")
            return
        usuario = self.r_usuario.get()
        try:
            self.s.acceso.registrar_cliente(usuario, self.r_clave.get(), self.cliente.datos())
        except (ErrorNegocio, ErrorBD) as e:
            messagebox.showwarning("No se pudo crear la cuenta", str(e))
            return
        self.borrar_registro()
        self.nb.select(0)
        self.l_usuario.set(usuario)
        messagebox.showinfo("Cuenta creada", "Su cuenta fue creada. Ahora inicie sesión.")


class PantallaDatosTrabajador(ttk.Frame):
    """Primera vez que un trabajador inicia sesión: registra sus datos personales antes de entrar."""

    def __init__(self, padre, sistema, sesion, al_terminar, al_salir):
        super().__init__(padre)
        self.s, self.sesion, self.al_terminar = sistema, sesion, al_terminar
        centro = ttk.Frame(self)
        centro.place(relx=0.5, rely=0.42, anchor="center")
        encabezado(centro)
        ttk.Label(centro, text=f"Bienvenido, {sesion.usuario}. Antes de empezar registre sus datos personales.",
                  style="Titulo.TLabel").pack(pady=(0, 8))
        self.form = C.FormularioPersona(centro, "Mis datos personales")
        self.form.pack(fill="x")
        bot = ttk.Frame(centro)
        bot.pack(fill="x", pady=(10, 0))
        ttk.Button(bot, text="Guardar y continuar", style="Acento.TButton", command=self.guardar).pack(side="left")
        ttk.Button(bot, text="Borrar todo", command=self.form.limpiar).pack(side="left", padx=6)
        ttk.Button(bot, text="Cerrar sesión", command=al_salir).pack(side="right")

    def guardar(self):
        if not self.form.validar():
            messagebox.showwarning("Revise los datos", "Corrija los campos marcados en rojo.")
            return
        try:
            self.s.acceso.guardar_datos_trabajador(self.sesion, self.form.datos())
        except (ErrorNegocio, ErrorBD) as e:
            messagebox.showwarning("Mis datos", str(e))
            return
        messagebox.showinfo("Datos guardados", "Sus datos personales se registraron correctamente.")
        self.al_terminar(self.sesion)
