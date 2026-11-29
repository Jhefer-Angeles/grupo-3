# -*- coding: utf-8 -*-
"""
CAPA DE PRESENTACIÓN - componentes reutilizables (Tkinter).
Campo con límite de caracteres y error inmediato, listas desplegables, calendario,
formulario de cliente, tabla con barras de desplazamiento y diálogo para elegir formato.
"""
import os
import calendar
import datetime as dt
import tkinter as tk
from tkinter import ttk, messagebox

from config import MAX_CAR, PREFIJOS_RUC, TIPO_NAT, TIPO_JUR, DEPARTAMENTOS, DEPARTAMENTO_BASE, CARPETA_EXPORT
from negocio import validaciones as V

AMBAR = "#B7791F"
AMBAR_OSCURO = "#8A5A12"
ROJO = "#B00020"
FONDO = "#FBF7F0"
FUENTE_ERROR = ("Segoe UI", 8)
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre",
         "Noviembre", "Diciembre"]
DIAS = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"]
HINT_RUC = "Primero ingrese la razón social."


def aplicar_estilo(raiz):
    estilo = ttk.Style(raiz)
    try:
        estilo.theme_use("clam")
    except tk.TclError:
        pass
    estilo.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
    estilo.configure("Treeview", rowheight=22)
    estilo.configure("Acento.TButton", foreground="white", background=AMBAR)
    estilo.map("Acento.TButton", background=[("active", AMBAR_OSCURO), ("disabled", "#d8c7a6")])
    estilo.configure("Titulo.TLabel", font=("Segoe UI", 11, "bold"), foreground=AMBAR)


def avisar_exportacion(ruta):
    messagebox.showinfo("Archivo generado", f"Se guardó el archivo:\n{os.path.basename(ruta)}\n\nCarpeta:\n"
                                            f"{os.path.dirname(ruta)}")


def avisar_error_exportacion(error):
    messagebox.showerror("No se pudo exportar", f"No se pudo escribir el archivo: {error}")


# ============================================================================ campo de texto
class Campo(ttk.Frame):
    """Caja de texto con tope de caracteres y error INMEDIATO (al teclear y al salir del campo)."""

    def __init__(self, padre, etiqueta, modo="texto", max_len=MAX_CAR, final=None, secreto=False,
                 prefijos=None, msg_prefijo=None, msg_max=None, ancho=30):
        super().__init__(padre)
        self.modo, self.final, self.secreto, self.prefijos = modo, final, secreto, prefijos
        self.msg_prefijo = msg_prefijo or "Inicio no permitido."
        self.max_len = min(max_len, MAX_CAR)
        self.msg_max = msg_max or f"Máximo {self.max_len} caracteres."
        self.var = tk.StringVar()
        ttk.Label(self, text=etiqueta).grid(row=0, column=0, sticky="w")
        self.entrada = ttk.Entry(self, textvariable=self.var, width=ancho, show="*" if secreto else "",
                                 validate="key", validatecommand=(self.register(self._al_teclear), "%P"))
        self.entrada.grid(row=1, column=0, sticky="ew")
        self.lbl_error = ttk.Label(self, text="", foreground=ROJO, font=FUENTE_ERROR)
        self.lbl_error.grid(row=2, column=0, sticky="w")
        self.columnconfigure(0, weight=1)
        self.entrada.bind("<FocusOut>", lambda e: self.validar() if self.var.get() else None)

    def _al_teclear(self, nuevo):
        try:
            if len(nuevo) > self.max_len:
                self.error(self.msg_max)
                return False
            regex, mensaje = V.MODOS[self.modo]
            if not regex.fullmatch(nuevo):
                self.error(mensaje)
                return False
            if self.prefijos and not V.compatible_inicio(nuevo, self.prefijos):
                self.error(self.msg_prefijo)
                return False
            self.error("")
            return True
        except Exception:                    # una validación nunca debe tumbar la ventana
            return True

    def error(self, mensaje):
        self.lbl_error.config(text=mensaje)

    def texto_error(self):
        return self.lbl_error.cget("text")

    def get(self):
        return self.var.get() if self.secreto else V.limpiar(self.var.get())

    def set(self, valor):
        self.var.set("" if valor is None else str(valor)[:self.max_len])
        self.error("")

    def es_valido(self):
        return not (self.final and self.final(self.get()))

    def validar(self):
        msg = self.final(self.get()) if self.final else None
        self.error(msg or "")
        return msg is None

    def habilitar(self, si):
        self.entrada.config(state="normal" if si else "disabled")

    def mostrar_texto(self, si):
        self.entrada.config(show="" if si else "*")


def campo_dni(padre, etiqueta="DNI"):
    return Campo(padre, etiqueta, "digitos", 8, V.v_dni, msg_max="El DNI tiene solo 8 dígitos.", ancho=14)


def campo_ruc(padre):
    return Campo(padre, "RUC", "digitos", 11, V.v_ruc, prefijos=PREFIJOS_RUC,
                 msg_prefijo="El RUC debe empezar con 10, 15 o 20.", msg_max="El RUC tiene solo 11 dígitos.")


def campo_telefono(padre):
    return Campo(padre, "Teléfono", "digitos", 9, V.v_telefono, prefijos=("9",),
                 msg_prefijo="El teléfono debe empezar con 9.", msg_max="El teléfono tiene solo 9 dígitos.")


def campo_clave(padre, etiqueta="Clave", final=None, ancho=28):
    from config import MAX_CLAVE
    return Campo(padre, etiqueta, "clave", MAX_CLAVE, final or V.v_clave, secreto=True, ancho=ancho,
                 msg_max=f"La clave admite máximo {MAX_CLAVE} caracteres.")


def campo_cantidad(padre, etiqueta="Cantidad"):
    return Campo(padre, etiqueta, "digitos", 3, V.v_cantidad, msg_max="La cantidad admite máximo 3 dígitos.",
                 ancho=10)


# ============================================================================ lista desplegable
class Seleccion(ttk.Frame):
    """Lista desplegable de solo lectura (no se puede escribir texto libre)."""

    def __init__(self, padre, etiqueta, ancho=30, al_elegir=None):
        super().__init__(padre)
        self.valores, self.al_elegir = [], al_elegir
        self.lbl = ttk.Label(self, text=etiqueta)
        self.lbl.grid(row=0, column=0, sticky="w")
        self.combo = ttk.Combobox(self, state="readonly", width=ancho)
        self.combo.grid(row=1, column=0, sticky="ew")
        self.lbl_error = ttk.Label(self, text="", foreground=ROJO, font=FUENTE_ERROR)
        self.lbl_error.grid(row=2, column=0, sticky="w")
        self.columnconfigure(0, weight=1)
        self.combo.bind("<<ComboboxSelected>>", self._elegido)

    def _elegido(self, _e=None):
        self.lbl_error.config(text="")
        if self.al_elegir:
            self.al_elegir()

    def cargar(self, pares, conservar=False):
        anterior = self.clave() if conservar else None
        self.valores = [p[0] for p in pares]
        self.combo["values"] = [p[1] for p in pares]
        self.combo.set("")
        if anterior is not None:
            self.elegir(anterior)

    def clave(self):
        try:
            i = self.combo.current()
        except tk.TclError:
            return None
        return self.valores[i] if 0 <= i < len(self.valores) else None

    def elegir(self, clave):
        if clave in self.valores:
            self.combo.current(self.valores.index(clave))
            self.lbl_error.config(text="")

    def limpiar(self):
        self.combo.set("")
        self.lbl_error.config(text="")

    def validar(self):
        ok = self.clave() is not None
        self.lbl_error.config(text="" if ok else "Seleccione una opción de la lista.")
        return ok

    def habilitar(self, si):
        self.combo.config(state="readonly" if si else "disabled")


def seleccion_departamento(padre, etiqueta="Departamento"):
    s = Seleccion(padre, etiqueta, ancho=18)
    s.cargar([(d, d) for d in DEPARTAMENTOS])
    s.elegir(DEPARTAMENTO_BASE)
    return s


# ============================================================================ calendario
class CalendarioEmergente(tk.Toplevel):
    """Calendario propio (módulo calendar): solo deja elegir desde hoy hasta 1 año."""

    def __init__(self, padre, inicial, al_elegir):
        super().__init__(padre)
        self.title("Fecha de entrega")
        self.resizable(False, False)
        self.al_elegir = al_elegir
        hoy = dt.date.today()
        self.minimo, self.maximo = hoy, hoy + dt.timedelta(days=365)
        base = inicial if inicial and self.minimo <= inicial <= self.maximo else hoy
        self.anio, self.mes = base.year, base.month
        self.cuerpo = ttk.Frame(self, padding=8)
        self.cuerpo.pack()
        self._dibujar()
        self.transient(padre)
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _mover(self, delta):
        m = self.mes + delta
        self.anio += (m - 1) // 12
        self.mes = (m - 1) % 12 + 1
        self._dibujar()

    def _elegir(self, fecha):
        self.al_elegir(fecha)
        self.destroy()

    def _dibujar(self):
        for w in self.cuerpo.winfo_children():
            w.destroy()
        ant = (self.anio, self.mes) > (self.minimo.year, self.minimo.month)
        sig = (self.anio, self.mes) < (self.maximo.year, self.maximo.month)
        ttk.Button(self.cuerpo, text="<", width=3, command=lambda: self._mover(-1),
                   state="normal" if ant else "disabled").grid(row=0, column=0)
        ttk.Label(self.cuerpo, text=f"{MESES[self.mes - 1]} {self.anio}", anchor="center",
                  font=("Segoe UI", 10, "bold")).grid(row=0, column=1, columnspan=5, sticky="ew")
        ttk.Button(self.cuerpo, text=">", width=3, command=lambda: self._mover(1),
                   state="normal" if sig else "disabled").grid(row=0, column=6)
        for c, d in enumerate(DIAS):
            ttk.Label(self.cuerpo, text=d).grid(row=1, column=c, padx=2)
        for r, semana in enumerate(calendar.monthcalendar(self.anio, self.mes), start=2):
            for c, dia in enumerate(semana):
                if dia == 0:
                    continue
                f = dt.date(self.anio, self.mes, dia)
                ok = self.minimo <= f <= self.maximo
                tk.Button(self.cuerpo, text=str(dia), width=3, state="normal" if ok else "disabled",
                          bg="#FFF3DC" if f == self.minimo else None,
                          command=lambda f=f: self._elegir(f)).grid(row=r, column=c, padx=1, pady=1)


class SelectorFecha(ttk.Frame):
    """La fecha NO se escribe: solo se elige en el calendario."""

    def __init__(self, padre, etiqueta="Fecha de entrega"):
        super().__init__(padre)
        self.valor = None
        self.var = tk.StringVar()
        ttk.Label(self, text=etiqueta).grid(row=0, column=0, columnspan=2, sticky="w")
        self.entrada = ttk.Entry(self, textvariable=self.var, state="readonly", width=12)
        self.entrada.grid(row=1, column=0, sticky="w")
        self.boton = ttk.Button(self, text="Calendario", command=self.abrir)
        self.boton.grid(row=1, column=1, padx=(6, 0))
        self.lbl_error = ttk.Label(self, text="", foreground=ROJO, font=FUENTE_ERROR)
        self.lbl_error.grid(row=2, column=0, columnspan=2, sticky="w")
        self.entrada.bind("<Button-1>", lambda e: self.abrir_si_puede())

    def abrir(self):
        CalendarioEmergente(self.winfo_toplevel(), self.valor, self.fijar)

    def fijar(self, fecha):
        self.valor = fecha
        self.var.set(fecha.strftime("%d/%m/%Y"))
        self.lbl_error.config(text="")

    def iso(self):
        return self.valor.isoformat() if self.valor else ""

    def habilitar(self, si):
        self.boton.config(state="normal" if si else "disabled")
        self.bloqueado = not si

    def abrir_si_puede(self):
        if not getattr(self, "bloqueado", False):
            self.abrir()

    def limpiar(self):
        self.valor = None
        self.var.set("")
        self.lbl_error.config(text="")

    def validar(self, original=None):
        msg = V.v_fecha(self.iso(), original)
        self.lbl_error.config(text=msg or "")
        return msg is None


# ============================================================================ formulario de cliente
class FormularioCliente(ttk.LabelFrame):
    """Persona natural: DNI. Persona jurídica: primero razón social y recién luego RUC."""

    def __init__(self, padre, con_contacto=True, titulo="Datos personales del cliente", al_cambiar=None):
        super().__init__(padre, text=titulo, padding=8)
        self.con_contacto, self.al_cambiar = con_contacto, al_cambiar
        self.cargando = False
        self.tipo = tk.StringVar(value=TIPO_NAT)
        barra = ttk.Frame(self)
        barra.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        ttk.Radiobutton(barra, text="Persona natural", variable=self.tipo, value=TIPO_NAT,
                        command=self._cambiar_tipo).pack(side="left", padx=(0, 14))
        ttk.Radiobutton(barra, text="Persona jurídica", variable=self.tipo, value=TIPO_JUR,
                        command=self._cambiar_tipo).pack(side="left")
        self.razon = Campo(self, "Razón social", "texto", final=V.v_razon)
        self.ruc = campo_ruc(self)
        self.dni = campo_dni(self)
        self.nombre = Campo(self, "Nombres y apellidos", "nombre", final=V.v_nombre)
        self.razon.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self.ruc.grid(row=1, column=1, sticky="ew")
        self.dni.grid(row=2, column=0, sticky="ew", padx=(0, 8))
        self.nombre.grid(row=2, column=1, sticky="ew")
        self.campos = [self.razon, self.ruc, self.dni, self.nombre]
        if con_contacto:
            self.telefono = campo_telefono(self)
            self.departamento = seleccion_departamento(self)
            self.departamento.al_elegir = self._avisar
            self.direccion = Campo(self, "Dirección", "texto", final=V.v_direccion)
            self.telefono.grid(row=3, column=0, sticky="ew", padx=(0, 8))
            self.departamento.grid(row=3, column=1, sticky="ew")
            self.direccion.grid(row=4, column=0, columnspan=2, sticky="ew")
            self.campos += [self.telefono, self.direccion]
        self.columnconfigure((0, 1), weight=1)
        self.razon.var.trace_add("write", lambda *a: self._actualizar_ruc())
        for c in self.campos:
            c.var.trace_add("write", lambda *a: self._avisar())
        self._cambiar_tipo()

    def _avisar(self):
        if self.al_cambiar and not self.cargando:
            self.al_cambiar()

    def _cambiar_tipo(self):
        if self.tipo.get() == TIPO_JUR:
            self.razon.grid()
            self.ruc.grid()
            self._actualizar_ruc()
        else:
            self.razon.grid_remove()
            self.ruc.grid_remove()
            self.razon.set("")
            self.ruc.set("")
            self.ruc.habilitar(True)
        self._avisar()

    def _actualizar_ruc(self):
        """El RUC solo se habilita cuando la razón social ya es válida."""
        if self.tipo.get() != TIPO_JUR:
            return
        listo = V.v_razon(self.razon.get()) is None
        self.ruc.habilitar(listo)
        if not listo:
            self.ruc.error(HINT_RUC)
        elif self.ruc.texto_error() == HINT_RUC:
            self.ruc.error("")

    def datos(self):
        jur = self.tipo.get() == TIPO_JUR
        d = {"tipo": self.tipo.get(), "razon_social": self.razon.get() if jur else None,
             "ruc": self.ruc.get() if jur else None, "dni": self.dni.get(), "nombre": self.nombre.get()}
        if self.con_contacto:
            d.update(telefono=self.telefono.get(), direccion=self.direccion.get(),
                     departamento=self.departamento.clave())
        return d

    def completo_valido(self):
        """Comprobación silenciosa de TODOS los datos personales, incluido el contacto."""
        if not self.con_contacto:
            return self.identidad_valida()
        return V.validar_cliente(self.datos()) is None

    def identidad_valida(self):
        """Comprobación silenciosa (sin marcar errores) de los datos personales."""
        return V.validar_identidad(self.datos()) is None

    def validar(self):
        campos = [self.dni, self.nombre]
        if self.tipo.get() == TIPO_JUR:
            campos = [self.razon, self.ruc] + campos
        if self.con_contacto:
            campos += [self.telefono, self.direccion, self.departamento]
        return all([c.validar() for c in campos])          # se validan todos para marcar todos los errores

    def cargar(self, d):
        self.cargando = True
        try:
            self._cargar(d)
        finally:
            self.cargando = False
        self._avisar()

    def _cargar(self, d):
        self._limpiar()
        self.tipo.set(d.get("tipo") or TIPO_NAT)
        self._cambiar_tipo()
        self.razon.set(d.get("razon_social"))
        self.ruc.set(d.get("ruc"))
        self.dni.set(d.get("dni"))
        self.nombre.set(d.get("nombre"))
        if self.con_contacto:
            self.telefono.set(d.get("telefono"))
            self.direccion.set(d.get("direccion"))
            self.departamento.elegir(d.get("departamento") or DEPARTAMENTO_BASE)
        self._actualizar_ruc()

    def limpiar(self):
        self.cargando = True
        try:
            self._limpiar()
        finally:
            self.cargando = False
        self._avisar()

    def _limpiar(self):
        self.tipo.set(TIPO_NAT)
        for c in self.campos:
            c.set("")
        if self.con_contacto:
            self.departamento.elegir(DEPARTAMENTO_BASE)
        self._cambiar_tipo()


# ============================================================================ tabla
class Tabla(ttk.Frame):
    """Treeview con barras de desplazamiento. columnas = [(id, título, ancho, alineación)]."""

    def __init__(self, padre, columnas, alto=10, al_doble_clic=None, al_clic_titulo=None):
        super().__init__(padre)
        ids = [c[0] for c in columnas]
        self.tree = ttk.Treeview(self, columns=ids, show="headings", height=alto, selectmode="browse")
        for cid, titulo, ancho, alinear in columnas:
            self.tree.heading(cid, text=titulo,
                              command=(lambda c=cid: al_clic_titulo(c)) if al_clic_titulo else "")
            self.tree.column(cid, width=ancho, anchor=alinear, stretch=True)
        bv = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        bh = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=bv.set, xscrollcommand=bh.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        bv.grid(row=0, column=1, sticky="ns")
        bh.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.tag_configure("impar", background="#F7F1E6")
        if al_doble_clic:
            self.tree.bind("<Double-1>", lambda e: al_doble_clic())

    def llenar(self, filas):
        """filas = [(iid, (valores...))]"""
        elegido = self.seleccionado()
        self.tree.delete(*self.tree.get_children())
        for n, (iid, valores) in enumerate(filas):
            self.tree.insert("", "end", iid=str(iid), values=valores, tags=("impar",) if n % 2 else ())
        if elegido is not None and self.tree.exists(elegido):        # conserva la fila elegida al recargar
            self.tree.selection_set(elegido)
            self.tree.see(elegido)

    def seleccionado(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    def ids(self):
        return self.tree.get_children()


class BarraBusqueda(ttk.Frame):
    """Buscar por nombre o DNI (también partes: 'teo' encuentra 'Mateo') + ordenar."""

    def __init__(self, padre, criterios, al_cambiar, etiqueta="Buscar por nombre, DNI o código"):
        super().__init__(padre)
        self.al_cambiar = al_cambiar
        self.buscar = Campo(self, etiqueta, "busqueda", ancho=34)
        self.buscar.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 6))
        ttk.Button(self, text="Buscar", command=self.al_cambiar).grid(row=0, column=1, rowspan=2, sticky="s",
                                                                      pady=(0, 14))
        ttk.Button(self, text="Limpiar", command=self.limpiar).grid(row=0, column=2, rowspan=2, sticky="s",
                                                                    padx=(6, 18), pady=(0, 14))
        self.orden = Seleccion(self, "Ordenar por", ancho=18, al_elegir=self.al_cambiar)
        self.orden.cargar([(c, c) for c in criterios])
        self.orden.elegir(criterios[0])
        self.orden.grid(row=0, column=3, rowspan=2, sticky="w")
        self.descendente = tk.BooleanVar(value=False)
        ttk.Checkbutton(self, text="Orden descendente", variable=self.descendente,
                        command=self.al_cambiar).grid(row=0, column=4, rowspan=2, sticky="s", padx=8, pady=(0, 14))
        self.lbl_info = ttk.Label(self, text="")
        self.lbl_info.grid(row=0, column=5, rowspan=2, sticky="s", padx=8, pady=(0, 14))
        self.buscar.var.trace_add("write", lambda *a: self.al_cambiar())          # filtra mientras escribe

    def texto(self):
        return self.buscar.get()

    def criterio(self):
        return self.orden.clave()

    def limpiar(self):
        self.buscar.set("")
        self.al_cambiar()

    def ordenar_por(self, criterio):
        """Clic en el título de una columna: si ya estaba elegida, invierte el orden."""
        if self.orden.clave() == criterio:
            self.descendente.set(not self.descendente.get())
        else:
            self.orden.elegir(criterio)
            self.descendente.set(False)
        self.al_cambiar()

    def informar(self, visibles, total):
        self.lbl_info.config(text=f"Mostrando {visibles} de {total}")
        if self.texto() and visibles == 0:
            self.buscar.error("No hay coincidencias con ese nombre o DNI.")
        elif self.buscar.texto_error().startswith("No hay"):
            self.buscar.error("")


# ============================================================================ elegir formato
class DialogoFormato(tk.Toplevel):
    def __init__(self, padre, titulo, formatos, defecto):
        super().__init__(padre)
        self.title(titulo)
        self.resizable(False, False)
        self.resultado = None
        self.var = tk.StringVar(value=defecto)
        cuerpo = ttk.Frame(self, padding=14)
        cuerpo.pack()
        ttk.Label(cuerpo, text="¿En qué formato desea el archivo?", style="Titulo.TLabel").pack(anchor="w")
        for f in formatos:
            ttk.Radiobutton(cuerpo, text=f, variable=self.var, value=f).pack(anchor="w", pady=1)
        botones = ttk.Frame(cuerpo)
        botones.pack(fill="x", pady=(10, 0))
        ttk.Button(botones, text="Exportar", style="Acento.TButton", command=self._aceptar).pack(side="left")
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="left", padx=6)
        ttk.Label(cuerpo, text=f"Se guarda en: {CARPETA_EXPORT}", font=("Segoe UI", 8)).pack(anchor="w", pady=(8, 0))
        self.transient(padre)
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _aceptar(self):
        self.resultado = self.var.get()
        self.destroy()


def pedir_formato(padre, titulo, formatos, defecto="PDF"):
    """Muestra el diálogo y devuelve el formato elegido (o None si se canceló)."""
    d = DialogoFormato(padre, titulo, formatos, defecto)
    padre.wait_window(d)
    return d.resultado


def poblar_arbol(tree, padre, nodo):
    """Dibuja el árbol de problemas recorriéndolo de forma recursiva."""
    iid = tree.insert(padre, "end", text=nodo["nombre"], values=(nodo.get("desc", ""),), open=True)
    for hijo in nodo.get("hijos", []):
        poblar_arbol(tree, iid, hijo)


# ============================================================================ datos personales del trabajador
class FormularioPersona(ttk.LabelFrame):
    """DNI, nombres, teléfono, departamento y dirección (ficha del trabajador)."""

    def __init__(self, padre, titulo="Datos personales"):
        super().__init__(padre, text=titulo, padding=8)
        self.dni = campo_dni(self)
        self.nombre = Campo(self, "Nombres y apellidos", "nombre", final=V.v_nombre)
        self.telefono = campo_telefono(self)
        self.departamento = seleccion_departamento(self)
        self.direccion = Campo(self, "Dirección", "texto", final=V.v_direccion)
        self.dni.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.nombre.grid(row=0, column=1, sticky="ew")
        self.telefono.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self.departamento.grid(row=1, column=1, sticky="ew")
        self.direccion.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.columnconfigure((0, 1), weight=1)

    def datos(self):
        return {"dni": self.dni.get(), "nombre": self.nombre.get(), "telefono": self.telefono.get(),
                "departamento": self.departamento.clave(), "direccion": self.direccion.get()}

    def cargar(self, d):
        for campo in ("dni", "nombre", "telefono", "direccion"):
            getattr(self, campo).set(d.get(campo))
        self.departamento.elegir(d.get("departamento") or DEPARTAMENTO_BASE)

    def limpiar(self):
        for c in (self.dni, self.nombre, self.telefono, self.direccion):
            c.set("")
        self.departamento.elegir(DEPARTAMENTO_BASE)

    def validar(self):
        return all([c.validar() for c in (self.dni, self.nombre, self.telefono, self.direccion, self.departamento)])
