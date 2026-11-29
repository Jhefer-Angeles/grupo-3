# -*- coding: utf-8 -*-
"""
CERVECERÍA CAJACHA - Tienda virtual (registro de pedidos y ventas)
Ejecutar:  python main.py

Arquitectura por capas:
  config.py      -> constantes (empresa, roles, catálogos, límites)
  datos/         -> base de datos aparte (esquema.sql, conexión, repositorios con SQL parametrizado)
  negocio/       -> validaciones, seguridad, recursividad, árbol de problemas y servicios con permisos
  exportacion/   -> PDF (boleta modelo SUNAT), Excel, CSV, TXT, JSON, HTML y XML
  presentacion/  -> interfaz Tkinter: login único y una vista distinta por rol
Solo usa la biblioteca estándar de Python.
"""
import sys


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError, OSError):
        pass
    try:
        import tkinter  # noqa: F401
        from errores import ErrorBD
        from datos.conexion import BaseDatos
        from negocio.servicios import Sistema
        from presentacion.app import App
    except ImportError as e:
        print("[ERROR] Falta un módulo o un archivo del programa:", getattr(e, "name", e))
        print("Verifique que estén todas las carpetas (datos, negocio, exportacion, presentacion)")
        print("y que Python tenga soporte para Tkinter.")
        return 1
    try:
        base = BaseDatos()
    except ErrorBD as e:
        print("[ERROR]", e)
        try:
            from tkinter import messagebox
            raiz = tkinter.Tk()
            raiz.withdraw()
            messagebox.showerror("Cajacha", str(e))
            raiz.destroy()
        except tkinter.TclError:
            pass
        return 1
    try:
        app = App(Sistema(base))
    except tkinter.TclError as e:
        print("[ERROR] No se pudo abrir la ventana:", e)
        base.cerrar()
        return 1
    try:
        app.mainloop()
    finally:
        base.cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
