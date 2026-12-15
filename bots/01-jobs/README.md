# ⏱️ Bot 01 · Jobs programados y por eventos

[← Tipos de bot](../README.md)

![Un disparador lanza un intento que se reintenta con backoff y acaba en la DLQ](../../docs/assets/bot-01-jobs.svg)

El bot base: se activa por cron, por intervalo, por un evento o a mano, y ejecuta una lista de acciones con reintentos, timeout y auditoría. Los demás tipos se apoyan en este mismo motor.

[`bots.json`](bots.json) trae tres:

| Bot | Muestra |
|---|---|
| `informe-habil` | Cron de lunes a viernes a las 09:00 de Santiago, con `misfire: skip` |
| `tarea-lenta` | Una ejecución de 30 segundos que se puede cancelar |
| `tarea-con-limite` | Timeout de 3 segundos, reintentos con backoff y caída en la DLQ |

## 🧪 Laboratorio

Desde la raíz del repositorio:

```sh
python -m ubf --root lab-data --config bots/01-jobs/bots.json run tarea-con-limite
python -m ubf --root lab-data --config bots/01-jobs/bots.json work
```

Repite `work` dejando unos segundos entre cada vez. Al tercer intento fallido, la ejecución aparece aquí:

```sh
python -m ubf --root lab-data --config bots/01-jobs/bots.json dlq list
```

Para probar la cancelación, lanza `tarea-lenta`, ejecuta `work` y desde otra terminal usa `status` para ver su `id` y `cancel ID_EJECUCION`.

## Límites

- Solo corre mientras `daemon`, `serve` o `work` estén activos.
- Timeout y cancelación son cooperativos: se revisan entre acciones y durante `wait`.
