create table trades (
  id bigint generated always as identity primary key,
  fecha date not null, hora text not null, cuenta text not null, activo text not null,
  direccion text, sesion text, riesgo float8 not null check (riesgo > 0), pnl float8 not null,
  setup text, plan boolean, error text, entrada float8, sl float8, tp float8, lote float8,
  grafico text, nota text
);
create table activos (simbolo text primary key);
insert into activos values ('XAUUSD'),('NAS100'),('US500'),('US30'),('EURUSD'),('GBPUSD'),('USDJPY'),('EURJPY'),('GBPJPY');
-- Bloquea el acceso público; la app entra con la clave secreta
alter table trades enable row level security;
alter table activos enable row level security;
