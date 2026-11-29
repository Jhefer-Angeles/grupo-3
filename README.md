# Cervecería Cajacha – Tienda virtual

Sistema de registro de pedidos y ventas en Python (Tkinter + SQLite). Solo usa la biblioteca estándar.

## Cómo ejecutar

```
python main.py
```

1. La primera vez aparece **Configuración inicial**: cree la cuenta del **dueño**.
2. El dueño crea a los **trabajadores** en la pestaña *Usuarios*.
3. Los **clientes** se registran solos en *Registrarse*.
4. Todos entran por el mismo **Iniciar sesión**; cada rol ve una interfaz distinta.

## Roles

| Rol | Qué ve y qué puede hacer |
|---|---|
| Dueño | Acceso a todo: Pedidos (registrar, editar, eliminar, exportar), Ventas, Productos (incluido eliminar), Clientes (ver, editar y eliminar), Usuarios con los datos personales de cada cuenta (activar, desactivar y eliminar) y Árbol de problemas |
| Trabajador | La primera vez que inicia sesión registra sus datos personales. Luego: registrar productos y stock, ver pedidos y clientes con teléfono y dirección protegidos, y emitir ventas |
| Cliente | Hacer, editar, cancelar y eliminar sus pedidos no entregados; descargar sus boletas en PDF |

Los permisos se revisan en la interfaz **y** en la capa de negocio.

El botón **Editar perfil**, junto a *Cerrar sesión*, funciona como interruptor: muestra el perfil
para cambiar la clave y actualizar los datos personales del trabajador o del cliente; luego vuelve a la tienda.

## Ventas

- **Atender pedido pendiente**: lista de pedidos pendientes; al elegir uno se emite la boleta con los datos de ese cliente.
- **Venta directa**: primero los datos personales del comprador; recién entonces se habilita el carrito.
- **Boletas emitidas**: cada boleta muestra el pedido atendido y los productos.

Eliminar un producto lo quita del catálogo sin borrar pedidos ni boletas anteriores.
Eliminar un pedido no borra su boleta: la boleta conserva el código del pedido.
Eliminar un cliente borra también sus pedidos y su cuenta; sus boletas se conservan.

## Estructura por capas

```
Cajacha/
├── main.py                 punto de entrada
├── config.py               empresa, roles y permisos, departamentos, productos, límites
├── errores.py              errores propios
├── base_datos/cajacha.db   la base de datos (se crea sola, separada del código)
├── datos/                  CAPA DE DATOS
│   ├── esquema.sql         tablas y reglas CHECK
│   ├── conexion.py         abre la BD y crea las tablas
│   ├── semilla.py          25 productos, 30 clientes y 50 pedidos de ejemplo
│   └── repositorios.py     todo el SQL (siempre con parámetros ?)
├── negocio/                CAPA DE NEGOCIO
│   ├── validaciones.py     DNI, RUC, teléfono, fechas, textos (máx. 100 caracteres)
│   ├── seguridad.py        claves con PBKDF2 + sal, sesión y permisos
│   ├── recursividad.py     suma, conteo, filtro, merge sort, búsqueda binaria, número a letras
│   ├── arbol.py            árbol de problemas y resolución recursiva
│   └── servicios.py        reglas del negocio por rol
├── exportacion/            CAPA DE EXPORTACIÓN
│   ├── pdf.py              PDF propio y boleta con el modelo SUNAT
│   ├── excel.py            .xlsx propio
│   ├── formatos.py         CSV, TXT, JSON, HTML, XML
│   └── documentos.py       arma cada documento y lo guarda en el formato elegido
└── presentacion/           CAPA DE PRESENTACIÓN (Tkinter)
    ├── componentes.py      campos con error inmediato, calendario, tablas, diálogo de formato
    ├── acceso.py           login único y registro de clientes
    ├── vistas_personal.py  pestañas del dueño y del trabajador
    ├── vistas_cliente.py   pestañas del cliente
    ├── perfil.py           editar perfil y cambiar clave
    └── app.py              ventana principal según el rol
```

## Reglas de los datos

- Todos los campos: máximo 100 caracteres, UTF-8, el carácter no permitido se rechaza al teclear.
- Clave: de 8 a 20 caracteres, con letras, números y al menos un carácter especial, por ejemplo `Cajacha#2026`.
- Nuevo pedido: el producto, la cantidad, la fecha y el botón Guardar quedan bloqueados hasta completar los datos personales del cliente.
- DNI: exactamente 8 dígitos.
- Persona jurídica: primero la razón social; el RUC se habilita después. RUC de 11 dígitos que empieza con 10, 15 o 20.
- Teléfono: 9 dígitos y siempre empieza con 9.
- Fecha de entrega: solo con calendario, desde hoy hasta 1 año.
- Código de pedido según departamento: `CAJ-76151565`, `LIM-…`, `ARE-…` (aleatorio y único).
- En Venta directa no se puede usar el carrito sin completar antes los datos personales del comprador.

## Exportaciones (carpeta `exportaciones/`)

- Registro completo de pedidos: Excel (.xlsx).
- Pedido seleccionado y boletas: el usuario elige PDF, Excel, CSV, TXT, JSON, HTML o XML.
- Boleta en PDF: distribución del modelo SUNAT (cliente: siempre PDF).

Los datos de la empresa (RUC, dirección, teléfono) están en `config.py` y son de ejemplo.
