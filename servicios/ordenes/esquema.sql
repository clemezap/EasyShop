-- Esquema relacional del servicio de órdenes e inventario

CREATE TABLE IF NOT EXISTS clientes (
  id         SERIAL PRIMARY KEY,
  nombre     VARCHAR(100) NOT NULL,
  email      VARCHAR(150) NOT NULL UNIQUE,
  creado_en  TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inventario (
  producto_id VARCHAR(24) PRIMARY KEY,
  stock       INT NOT NULL CHECK (stock >= 0)
);

CREATE TABLE IF NOT EXISTS ordenes (
  id          SERIAL PRIMARY KEY,
  cliente_id  INT NOT NULL REFERENCES clientes(id),
  total       NUMERIC(10,2) NOT NULL,
  creada_en   TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS orden_detalle (
  id              SERIAL PRIMARY KEY,
  orden_id        INT NOT NULL REFERENCES ordenes(id),
  producto_id     VARCHAR(24) NOT NULL REFERENCES inventario(producto_id),
  cantidad        INT NOT NULL CHECK (cantidad > 0),
  precio_unitario NUMERIC(10,2) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ordenes_cliente ON ordenes(cliente_id);
