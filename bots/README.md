# 🧰 Tipos de bot

[← README](../README.md)

Cada tipo vive en su carpeta, con su explicación, su configuración y un laboratorio para probarlo. El motor (cola, reintentos, auditoría) es común y está en [`ubf/`](../ubf).

| # | Tipo | Qué hace | ¿Usa IA? |
|---|---|---|---|
| 01 | [⏱️ Jobs](01-jobs/README.md) | Tareas por cron, intervalo, evento o a mano | No |
| 02 | [📡 Monitoreo](02-monitoreo/README.md) | Avisa cuando una web cae y cuando vuelve | No |
| 03 | [🔄 ETL](03-etl/README.md) | Valida un CSV, lo carga a SQLite y reporta las filas malas | No |
| 04 | [💾 Backup](04-backup/README.md) | Comprime una carpeta y verifica cada archivo | No |

Los bots con un motor de IA en medio están diseñados pero **todavía no implementados**: ver [Conceptos](../docs/conceptos.md).

Los laboratorios usan `lab-data/` como carpeta de trabajo, que Git ignora.

## Reglas comunes

- URLs y rutas salen **solo de la configuración**, nunca del payload de un evento.
- Las rutas de origen son relativas a `<root>/data/` y no pueden salir de ahí.
- Los resultados se escriben en `<root>/artifacts/`. Ninguna acción borra ni modifica sus orígenes.
- La configuración es de confianza: quien puede editarla decide qué se lee y a qué URL se llama.

## Agregar un tipo nuevo

Crea `bots/NN-nombre/` con `README.md` y `bots.json`, agrega sus pruebas en `tests/` y súmalo a esta tabla. El CI valida que cada `bots.json` cargue.
