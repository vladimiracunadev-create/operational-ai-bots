# 🗄️ Integración SQL Server (diseño, no conector ejecutado)

[← README](../../README.md)

SQL Server Agent es un administrador de trabajos. Un Job Step podría ejecutar un procedimiento que inserta un evento en una tabla outbox y un proceso puente externo podría consumir esa tabla y llamar al webhook local. No guardar secretos en T-SQL ni ejecutar comandos de shell desde la base. El proyecto no necesita una instancia de SQL Server.

Contrato recomendado: una transacción de negocio escribe el cambio y una fila outbox; un relay con identidad de mínimo privilegio lee registros pendientes, los entrega con un ID estable y marca `delivered_at` tras HTTP 202. Si falla después del envío y antes de marcar, reenvía el mismo ID; el runtime deduplica. HTTP 202 significa evento persistido/aceptado, no que el bot terminó. Guardar id y correlation_id para rastrear la ejecución. Un relay en otra máquina requiere un gateway autenticado/TLS que no se incluye en v0.1.0.

`outbox.sql` es un ejemplo de esquema para una base de laboratorio; no ejecutarlo en producción sin revisión. No se ha ejecutado contra SQL Server. No se implementa el relay todavía.
