-- =====================================================================
-- ESQUEMA DE LA BASE DE DATOS - CERVECERÍA CAJACHA (SQLite, UTF-8)
-- Las reglas CHECK repiten las validaciones del programa como segunda barrera.
-- =====================================================================

CREATE TABLE IF NOT EXISTS usuarios (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario     TEXT NOT NULL UNIQUE CHECK (length(usuario) BETWEEN 4 AND 20),
    sal         TEXT NOT NULL,
    clave_hash  TEXT NOT NULL,
    rol         TEXT NOT NULL CHECK (rol IN ('dueno', 'trabajador', 'cliente')),
    activo      INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    creado      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clientes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id    INTEGER UNIQUE REFERENCES usuarios(id),
    tipo          TEXT NOT NULL CHECK (tipo IN ('Natural', 'Jurídica')),
    razon_social  TEXT CHECK (razon_social IS NULL OR length(razon_social) <= 100),
    ruc           TEXT CHECK (ruc IS NULL OR length(ruc) = 11),
    dni           TEXT NOT NULL UNIQUE CHECK (length(dni) = 8),
    nombre        TEXT NOT NULL CHECK (length(nombre) <= 100),
    telefono      TEXT NOT NULL CHECK (length(telefono) = 9 AND substr(telefono, 1, 1) = '9'),
    direccion     TEXT NOT NULL CHECK (length(direccion) <= 100),
    departamento  TEXT NOT NULL,
    creado        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trabajadores (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id    INTEGER NOT NULL UNIQUE REFERENCES usuarios(id),
    dni           TEXT NOT NULL UNIQUE CHECK (length(dni) = 8),
    nombre        TEXT NOT NULL CHECK (length(nombre) <= 100),
    telefono      TEXT NOT NULL CHECK (length(telefono) = 9 AND substr(telefono, 1, 1) = '9'),
    direccion     TEXT NOT NULL CHECK (length(direccion) <= 100),
    departamento  TEXT NOT NULL,
    creado        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS productos (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    variedad      TEXT NOT NULL CHECK (length(variedad) <= 100),
    presentacion  TEXT NOT NULL CHECK (presentacion IN ('Botella', 'Lata', 'Vaso', 'Jarra', 'Barril')),
    contenido_ml  INTEGER NOT NULL CHECK (contenido_ml > 0),
    precio        REAL NOT NULL CHECK (precio > 0),
    stock         INTEGER NOT NULL CHECK (stock >= 0),
    activo        INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    UNIQUE (variedad, presentacion)
);

CREATE TABLE IF NOT EXISTS pedidos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo         TEXT NOT NULL UNIQUE CHECK (length(codigo) = 12),
    cliente_id     INTEGER NOT NULL REFERENCES clientes(id),
    departamento   TEXT NOT NULL,
    direccion      TEXT NOT NULL CHECK (length(direccion) <= 100),
    producto_id    INTEGER NOT NULL REFERENCES productos(id),
    cantidad       INTEGER NOT NULL CHECK (cantidad BETWEEN 1 AND 999),
    fecha_entrega  TEXT NOT NULL,
    estado         TEXT NOT NULL DEFAULT 'Pendiente'
                   CHECK (estado IN ('Pendiente', 'Entregado', 'Cancelado')),
    registrado_por TEXT NOT NULL,
    creado         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ventas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    numero        INTEGER NOT NULL UNIQUE,
    pedido_id     INTEGER REFERENCES pedidos(id),
    pedido_codigo TEXT,
    cliente_id    INTEGER REFERENCES clientes(id),
    tipo          TEXT NOT NULL,
    razon_social  TEXT,
    ruc           TEXT,
    dni           TEXT NOT NULL,
    cliente       TEXT NOT NULL,
    direccion     TEXT,
    fecha         TEXT NOT NULL,
    subtotal      REAL NOT NULL,
    igv           REAL NOT NULL,
    total         REAL NOT NULL,
    usuario       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS detalle_venta (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id     INTEGER NOT NULL REFERENCES ventas(id) ON DELETE CASCADE,
    producto_id  INTEGER,
    descripcion  TEXT NOT NULL,
    cantidad     INTEGER NOT NULL,
    precio       REAL NOT NULL,
    importe      REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_pedidos_cliente ON pedidos (cliente_id);
CREATE INDEX IF NOT EXISTS ix_ventas_cliente ON ventas (cliente_id);
