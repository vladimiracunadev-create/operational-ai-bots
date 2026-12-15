# 🧰 Catálogo de bots

[← Índice](../README.md)

| Familia | Acción | Ficha y laboratorio |
|---|---|---|
| 📡 Monitoreo | `http_check` | [Health check con alerta](monitoreo.md) |
| 🔄 Datos / ETL | `csv_to_sqlite` | [CSV a SQLite con validación](etl.md) |
| 💾 DevOps | `backup` | [Backup verificado](backup.md) |

Los tres están definidos en [`examples/bots-v03.json`](../../examples/bots-v03.json). Los laboratorios usan `lab-data/` como carpeta de trabajo, que Git ignora.

## Reglas comunes

- URLs y rutas salen **solo de la configuración**, nunca del payload de un evento.
- Las rutas de origen son relativas a `<root>/data/` y no pueden salir de ahí.
- Los resultados se escriben en `<root>/artifacts/`. Ninguna acción borra ni modifica sus orígenes.
- La configuración es de confianza: quien puede editarla decide qué se lee y a qué URL se llama.
