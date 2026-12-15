-- Propuesta: ejecutar solo en una base de laboratorio autorizada.
CREATE TABLE dbo.BotOutbox (
    event_id uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    event_type nvarchar(80) NOT NULL,
    correlation_id uniqueidentifier NOT NULL,
    payload nvarchar(max) NOT NULL CHECK (ISJSON(payload) = 1),
    created_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),
    delivered_at datetime2 NULL
);
CREATE INDEX IX_BotOutbox_Pending ON dbo.BotOutbox(created_at) WHERE delivered_at IS NULL;
-- Insertar dentro de la transacción de negocio. Ejemplo ilustrativo.
-- El relay externo debe enviar event_id y correlation_id como texto GUID.
INSERT INTO dbo.BotOutbox(event_type, correlation_id, payload)
VALUES (N'order.created', NEWID(), N'{"order_id":"SQL-DEMO","status":"confirmed"}');
