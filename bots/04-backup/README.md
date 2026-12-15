# 💾 Backup verificado

[← Tipos de bot](../README.md)

![El ZIP se relee y se compara por SHA-256 antes de publicarse](../../docs/assets/bot-04-backup.svg)

Comprime una carpeta en un ZIP, **vuelve a leer el ZIP y compara el SHA-256 de cada archivo** antes de darlo por bueno. Si algo falla o se cancela, no queda un ZIP a medias.

```json
{"type":"backup","name":"documentos","source":"documentos"}
```

| Campo | Notas |
|---|---|
| `source` | Carpeta relativa a `<root>/data/` |
| `name` | Parte del nombre del ZIP en `<root>/artifacts/` |

El bot de ejemplo corre todos los días a las 03:00 de `America/Santiago` mientras `daemon` o `serve` estén activos, y también a mano.

## 🧪 Laboratorio

```sh
python -m ubf --root lab-data --config bots/04-backup/bots.json init
mkdir lab-data/data/documentos
echo "contenido importante" > lab-data/data/documentos/notas.txt
python -m ubf --root lab-data --config bots/04-backup/bots.json run backup-documentos
python -m ubf --root lab-data --config bots/04-backup/bots.json work
```

En `lab-data/artifacts/` aparece un `.zip`. El resultado de la acción (visible con `trace`) incluye `verified: true`, la cantidad de archivos y la huella del ZIP.

## Límites

- **No borra backups antiguos.** La retención es tuya; vigila el espacio en disco.
- No sigue enlaces simbólicos (se cuentan en `skipped`) ni guarda carpetas vacías.
- No cifra ni copia a otro equipo. Un backup en el mismo disco no protege de perder el disco.
- No congela los archivos: si cambian mientras se leen, se guarda lo que se alcanzó a leer. Para bases de datos en uso, exporta primero.
- No incluye restauración automática; se restaura descomprimiendo.
