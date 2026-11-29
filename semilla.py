# -*- coding: utf-8 -*-
"""
CAPA DE DATOS - datos iniciales.
Catálogo de 25 productos (5 variedades x 5 presentaciones), 30 clientes y 50 pedidos de ejemplo.
Solo se cargan si las tablas están vacías.
"""
import random
import datetime as dt

from config import (VARIEDADES, PRESENTACIONES, PRECIO_BASE, STOCK_BASE, RECARGO, DEPARTAMENTOS,
                    TIPO_NAT, TIPO_JUR)

NOMBRES = ["Luis", "María", "José", "Rosa", "Carlos", "Ana", "Pedro", "Lucía", "Miguel", "Elena",
           "Mateo", "Valeria", "Diego", "Camila", "Jorge"]
APELLIDOS = ["Quispe", "Vásquez", "Cabrera", "Mendoza", "Rojas", "Chávez", "Torres", "Díaz", "Ramos",
             "Silva", "Huamán", "Llanos"]
EMPRESAS = ["Bodega El Mirador", "Restobar La Casona", "Hotel Los Pinos", "Minimarket Santa Rosa",
            "Eventos Andinos"]
DEPS_EJEMPLO = ["Cajamarca"] * 6 + ["Lima", "La Libertad", "Lambayeque", "Piura"]


def _ahora():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def sembrar_datos(con):
    if con.execute("SELECT COUNT(*) FROM productos").fetchone()[0] == 0:
        filas = []
        for variedad in VARIEDADES:
            for pres, ml in PRESENTACIONES.items():
                extra = RECARGO[variedad] * (20 if pres == "Barril" else 1)
                filas.append((variedad, pres, ml, round(PRECIO_BASE[pres] + extra, 2), STOCK_BASE[pres]))
        with con:
            con.executemany("INSERT INTO productos(variedad, presentacion, contenido_ml, precio, stock) "
                            "VALUES(?,?,?,?,?)", filas)

    if con.execute("SELECT COUNT(*) FROM clientes").fetchone()[0] == 0:
        rnd = random.Random(2026)
        hoy = dt.date.today()
        clientes = []
        for i in range(30):
            jur = i % 6 == 0
            dep = DEPS_EJEMPLO[i % len(DEPS_EJEMPLO)]
            registro = (dt.datetime.now() - dt.timedelta(days=60 - i)).strftime("%Y-%m-%d %H:%M:%S")
            clientes.append((
                TIPO_JUR if jur else TIPO_NAT,
                EMPRESAS[(i // 6) % len(EMPRESAS)] if jur else None,
                f"20{600000000 + i * 1237:09d}" if jur else None,
                f"{40000000 + i * 7919:08d}",
                f"{NOMBRES[i % len(NOMBRES)]} {APELLIDOS[(i * 5) % len(APELLIDOS)]}",
                f"9{70000000 + i * 3571:08d}",
                f"Jr. Los Andes {100 + i}", dep, registro))
        with con:
            con.executemany("INSERT INTO clientes(tipo, razon_social, ruc, dni, nombre, telefono, direccion, "
                            "departamento, creado) VALUES(?,?,?,?,?,?,?,?,?)", clientes)
            ids = [r[0] for r in con.execute("SELECT id FROM clientes ORDER BY id")]
            n_prod = con.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
            usados, pedidos = set(), []
            for i in range(50):
                cid = ids[(i * 7) % len(ids)]
                dep, direccion = con.execute("SELECT departamento, direccion FROM clientes WHERE id = ?",
                                             (cid,)).fetchone()
                codigo = None
                while codigo is None or codigo in usados:
                    codigo = f"{DEPARTAMENTOS[dep]}-{rnd.randint(10000000, 99999999)}"
                usados.add(codigo)
                entregado = i % 7 == 0
                entrega = hoy - dt.timedelta(days=i % 9 + 1) if entregado else hoy + dt.timedelta(days=i % 28 + 1)
                creado = (dt.datetime.now() - dt.timedelta(days=50 - i, hours=i % 12)).strftime("%Y-%m-%d %H:%M:%S")
                pedidos.append((codigo, cid, dep, direccion, rnd.randint(1, n_prod), rnd.randint(1, 24),
                                entrega.isoformat(), "Entregado" if entregado else "Pendiente", "sistema", creado))
            con.executemany("INSERT INTO pedidos(codigo, cliente_id, departamento, direccion, producto_id, "
                            "cantidad, fecha_entrega, estado, registrado_por, creado) VALUES(?,?,?,?,?,?,?,?,?,?)",
                            pedidos)
