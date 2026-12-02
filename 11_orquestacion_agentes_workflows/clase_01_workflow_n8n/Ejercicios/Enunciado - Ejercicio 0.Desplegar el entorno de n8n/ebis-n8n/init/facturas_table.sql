CREATE TABLE IF NOT EXISTS facturas (
  numero text PRIMARY KEY, proveedor text, cif text, fecha text,
  base numeric, iva numeric, total numeric, estado text,
  creado timestamptz DEFAULT now()
);
