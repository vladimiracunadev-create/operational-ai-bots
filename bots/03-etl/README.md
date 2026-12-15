# 🔄 CSV a SQLite con validación

[← Tipos de bot](../README.md)

![Cada fila se valida: las buenas van a SQLite y las malas a un reporte](../../docs/assets/bot-03-etl.svg)

Lee un CSV UTF-8 con encabezado, valida cada fila contra los tipos declarados y genera una base SQLite nueva. Las filas inválidas se cuentan y se reportan con su línea, sin detener la carga.

```json
{"type":"csv_to_sqlite","name":"ventas","source":"ventas.csv","table":"ventas","columns":{"producto":"text","cantidad":"int","precio":"float"}}
```

| Campo | Notas |
|---|---|
| `source` | Ruta relativa a `<root>/data/` |
| `table` | Nombre de la tabla a crear |
| `columns` | Columna → `text`, `int` o `float`. Todas son obligatorias; las columnas extra del CSV se ignoran |

## 🧪 Laboratorio

```sh
python -m ubf --root lab-data --config bots/03-etl/bots.json init
cp bots/03-etl/ventas.csv lab-data/data/
python -m ubf --root lab-data --config bots/03-etl/bots.json run etl-ventas
python -m ubf --root lab-data --config bots/03-etl/bots.json work
```

El CSV de ejemplo tiene cuatro filas y una mala a propósito (`té,muchos,900`). En `lab-data/artifacts/` queda un `.sqlite` con tres filas. Con `trace` y el `event_id` que imprimió `run`, verás `loaded: 3`, `rejected: 1` y la línea del error.

## Límites

- Un valor vacío invalida la fila. No hay columnas opcionales ni fechas.
- Separador coma. Se guardan las primeras 20 descripciones de error.
- Si falta una columna declarada, la ejecución falla y no deja archivo.
- Cada ejecución crea su propia base; no hace cargas incrementales.
