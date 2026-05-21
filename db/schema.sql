-- Catálogo de categorías definidas por el usuario
CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    descripcion TEXT
);

-- Cada transacción importada desde el Excel CMR
CREATE TABLE IF NOT EXISTS gastos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha DATE NOT NULL,
    descripcion TEXT NOT NULL,
    titular TEXT,
    monto REAL NOT NULL,
    cuotas_pendientes INTEGER,
    valor_cuota INTEGER,
    id_categoria INTEGER,
    categorizado_por TEXT CHECK(categorizado_por IN ('regla', 'claude', 'manual', NULL)),
    tipo TEXT NOT NULL DEFAULT 'gasto' CHECK(tipo IN ('gasto', 'pago', 'devolucion', 'comision')),
    FOREIGN KEY (id_categoria) REFERENCES categorias(id),
    UNIQUE (fecha, descripcion, monto)
);

-- Configuración general de la aplicación
CREATE TABLE IF NOT EXISTS config (
    clave TEXT PRIMARY KEY,
    valor TEXT
);

-- Ahorro real registrado por mes
CREATE TABLE IF NOT EXISTS ahorro_mensual (
    mes  TEXT PRIMARY KEY,
    monto REAL NOT NULL DEFAULT 0
);

-- Metas de ahorro
CREATE TABLE IF NOT EXISTS metas_ahorro (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre          TEXT NOT NULL,
    monto_objetivo  REAL NOT NULL,
    monto_actual    REAL NOT NULL DEFAULT 0,
    fecha_objetivo  DATE,
    descripcion     TEXT,
    completada      INTEGER NOT NULL DEFAULT 0
);

-- Patrones de texto para categorización automática
CREATE TABLE IF NOT EXISTS reglas_categoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patron TEXT NOT NULL,
    id_categoria INTEGER NOT NULL,
    prioridad INTEGER DEFAULT 0,
    FOREIGN KEY (id_categoria) REFERENCES categorias(id)
);