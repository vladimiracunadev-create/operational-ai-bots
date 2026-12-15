# 🔒 Seguridad

## Alcance

Universal Bot Framework 0.3.x es un proyecto de laboratorio para uso local. No ha pasado una auditoría de seguridad.

## Modelo actual

- El servidor está pensado para `127.0.0.1`. No lo expongas a una red.
- El panel y `/api/status` son de lectura **sin autenticación**.
- `/api/trace` y `/api/events` requieren `Authorization: Bearer <token>`, con el token definido en `UBF_WEBHOOK_TOKEN`.
- Los payloads se almacenan sin cifrar en SQLite. Usa solo datos de prueba.
- El directorio de trabajo y el archivo de configuración deben ser de confianza: la configuración decide qué URLs se consultan y qué carpetas de `data/` se leen.

## Reportar una vulnerabilidad

Usa **Report a vulnerability** en la pestaña Security del repositorio si está disponible. Si no, abre un issue pidiendo un canal privado, sin publicar detalles explotables, tokens ni datos.
