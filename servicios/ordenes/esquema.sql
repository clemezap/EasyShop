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

-- Integración (entrega final)
-- Contraseña de la cuenta del cliente (hash PBKDF2, nunca el texto).
ALTER TABLE clientes ADD COLUMN IF NOT EXISTS password_hash VARCHAR(200);
-- Nombre del producto al momento de la compra, igual que precio_unitario:
-- el historial no cambia si después se edita o elimina el producto del catálogo.
ALTER TABLE orden_detalle ADD COLUMN IF NOT EXISTS nombre VARCHAR(200);
-- PostgreSQL no indexa las llaves foráneas; el historial une por orden_id.
CREATE INDEX IF NOT EXISTS idx_detalle_orden ON orden_detalle(orden_id);
