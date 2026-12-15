# 🔒 Seguridad

## Alcance

Operational AI Bots 0.5.x es un proyecto de laboratorio para uso local. No ha pasado una auditoría de seguridad.

## Modelo actual

- El servidor está pensado para `127.0.0.1`. No lo expongas a una red.
- El panel y `/api/status` son de lectura **sin autenticación**.
- `/api/trace` y `/api/events` requieren `Authorization: Bearer <token>`, con el token definido en `UBF_WEBHOOK_TOKEN`.
- Los payloads se almacenan sin cifrar en SQLite. Usa solo datos de prueba.
- El directorio de trabajo y el archivo de configuración deben ser de confianza: la configuración decide qué URLs se consultan y qué carpetas de `data/` se leen.

- Las claves y tokens se leen de variables de entorno `UBF_*` y no se guardan en la base. El proceso ve todas las variables de su entorno: dale solo las que necesita.
- El bot `llm` con `provider: anthropic` envía a la API los campos o el archivo que declare la config. El texto que procesa un modelo es entrada no confiable.
- Los bots que actúan hacia afuera tienen consideraciones propias: ver [Uso responsable](docs/uso-responsable.md), y [Redes y canales](docs/redes.md) para permisos, prohibiciones y qué hacer si se filtra un token.
- El simulador (`ubf simular`) escucha solo en `127.0.0.1`, revisa `Host` y `Origin` y solo corre los escenarios incluidos.

## Reportar una vulnerabilidad

Usa **Report a vulnerability** en la pestaña Security del repositorio si está disponible. Si no, abre un issue pidiendo un canal privado, sin publicar detalles explotables, tokens ni datos.
