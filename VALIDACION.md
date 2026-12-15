# 🧪 Validación de la versión 0.1.0

[← README](README.md)

Entorno efectivo: Linux, Python 3.13.5, SQLite de la biblioteca estándar. Se ejecutó `python -m unittest discover -s tests -v`: 10 pruebas exitosas (cadena causal, propagación de campos, deduplicación y filtros, pausa/cancelación, persistencia de intervalos, captura de archivos, reintentos y checkpoints, recuperación de lease, validación y límite causal).

Se ejecutó `uv run python -m ubf --root /tmp/ubf-uv-check demo` y una demo previa con Python directo: dos eventos, dos ejecuciones, cinco acciones; dos archivos JSON finales. Se probó HTTP en loopback con puerto temporal: panel 200, POST no autenticado 401, POST autenticado 202 y traza con dos eventos, dos ejecuciones exitosas y cinco acciones. No se enviaron notificaciones reales ni se accedió a servicios externos.

No se comprobó en Windows, macOS, ChromeOS, SQL Server real o servicios externos; la portabilidad es una meta de diseño, no una certificación. No es una auditoría de seguridad ni de escalabilidad.
