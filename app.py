# -*- coding: utf-8 -*-
"""
CAPA DE PRESENTACIÓN - ventana principal.
Arma una interfaz diferente según el rol:
  Dueño      -> Pedidos, Ventas, Productos, Clientes, Usuarios, Árbol de problemas
  Trabajador -> Productos, Pedidos (solo ver), Clientes (datos protegidos), Ventas
  Cliente    -> Mis pedidos, Mis boletas
"""
import traceback
import tkinter as tk
from tkinter import ttk, messagebox

from config import ROL_DUENO, ROL_TRABAJADOR
from presentacion import componentes as C
from presentacion.acceso import PantallaAcceso, PantallaConfiguracion, PantallaDatosTrabajador
from presentacion.vistas_personal import TabPedidos, TabProductos, TabClientes, TabVentas, TabUsuarios, TabArbol
from presentacion.vistas_cliente import TabMisPedidos, TabMisBoletas
from presentacion.perfil import PanelPerfil


class PantallaPrincipal(ttk.Frame):
    def __init__(self, padre, sistema, sesion, al_salir):
        super().__init__(padre)
        self.sesion = sesion
        barra = tk.Frame(self, bg=C.AMBAR)
        barra.pack(fill="x")
        tk.Label(barra, text="Cervecería Cajacha", bg=C.AMBAR, fg="white",
                 font=("Segoe UI", 15, "bold")).pack(side="left", padx=12, pady=6)
        ttk.Button(barra, text="Cerrar sesión", command=al_salir).pack(side="right", padx=(6, 12))
        # interruptor: encendido muestra el perfil, apagado vuelve a las pestañas
        self.modo_perfil = tk.BooleanVar(value=False)
        self.switch = tk.Checkbutton(barra, text="Editar perfil", variable=self.modo_perfil, command=self._alternar,
                                     indicatoron=False, bg="white", fg=C.AMBAR_OSCURO, selectcolor="#FFE2A8",
                                     activebackground="#FFF3DC", font=("Segoe UI", 9, "bold"), padx=10, pady=3,
                                     relief="raised", offrelief="raised", cursor="hand2")
        self.switch.pack(side="right", padx=6)
        tk.Label(barra, text=f"{sesion.usuario}  ·  {sesion.nombre_rol}", bg=C.AMBAR, fg="white",
                 font=("Segoe UI", 10)).pack(side="right", padx=6)
        self.perfil = PanelPerfil(self, sistema, sesion)
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=6, pady=6)
        self.pestanas = {}
        if sesion.rol == ROL_DUENO:
            self.arbol = TabArbol(self.nb)
            self._agregar("Pedidos", TabPedidos(self.nb, sistema, sesion))
            self._agregar("Ventas", TabVentas(self.nb, sistema, sesion, self.arbol.mostrar_bitacora))
            self._agregar("Productos", TabProductos(self.nb, sistema, sesion))
            self._agregar("Clientes", TabClientes(self.nb, sistema, sesion))
            self._agregar("Usuarios", TabUsuarios(self.nb, sistema, sesion))
            self._agregar("Árbol de problemas", self.arbol)
        elif sesion.rol == ROL_TRABAJADOR:
            self._agregar("Productos", TabProductos(self.nb, sistema, sesion))
            self._agregar("Pedidos", TabPedidos(self.nb, sistema, sesion))
            self._agregar("Clientes", TabClientes(self.nb, sistema, sesion))
            self._agregar("Ventas", TabVentas(self.nb, sistema, sesion))
        else:
            self._agregar("Mis pedidos", TabMisPedidos(self.nb, sistema, sesion))
            self._agregar("Mis boletas", TabMisBoletas(self.nb, sistema, sesion))
        self.nb.bind("<<NotebookTabChanged>>", self._al_cambiar)

    def _alternar(self):
        if self.modo_perfil.get():
            self.nb.pack_forget()
            self.perfil.refrescar()
            self.perfil.pack(fill="both", expand=True)
            self.switch.config(text="Volver a la tienda")
        else:
            self.perfil.pack_forget()
            self.nb.pack(fill="both", expand=True, padx=6, pady=6)
            self.switch.config(text="Editar perfil")
            self._al_cambiar(None)

    def _agregar(self, titulo, pestana):
        self.pestanas[titulo] = pestana
        self.nb.add(pestana, text=f"  {titulo}  ")

    def _al_cambiar(self, _evento):
        try:
            pestana = self.nb.nametowidget(self.nb.select())
            if hasattr(pestana, "refrescar"):
                pestana.refrescar()
        except tk.TclError:
            pass


class App(tk.Tk):
    def __init__(self, sistema):
        super().__init__()
        self.s, self.pantalla = sistema, None
        self.title("Cervecería Cajacha - Tienda virtual")
        self.geometry("1320x820")
        self.minsize(1150, 720)
        C.aplicar_estilo(self)
        self.mostrar_acceso()

    def _cambiar(self, nueva):
        if self.pantalla is not None:
            self.pantalla.destroy()
        self.pantalla = nueva
        nueva.pack(fill="both", expand=True)

    def mostrar_acceso(self):
        if not self.s.acceso.hay_dueno():
            self._cambiar(PantallaConfiguracion(self, self.s, self.mostrar_acceso))
        else:
            self._cambiar(PantallaAcceso(self, self.s, self.abrir_principal))

    def abrir_principal(self, sesion):
        try:
            falta = self.s.acceso.necesita_datos(sesion)
        except Exception:
            falta = False
        if falta:                                   # primera vez del trabajador: pide sus datos personales
            self._cambiar(PantallaDatosTrabajador(self, self.s, sesion, self._entrar, self.mostrar_acceso))
        else:
            self._entrar(sesion)

    def _entrar(self, sesion):
        self._cambiar(PantallaPrincipal(self, self.s, sesion, self.mostrar_acceso))

    def report_callback_exception(self, exc, val, tb):
        """Cualquier error inesperado en un botón se informa sin cerrar el programa."""
        traceback.print_exception(exc, val, tb)
        try:
            messagebox.showerror("Error inesperado", "Ocurrió un problema, pero el programa sigue funcionando."
                                 "\nDetalle: " + str(val)[:150])
        except tk.TclError:
            pass
