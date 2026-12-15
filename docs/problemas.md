# 🩺 Solución de problemas

[← Índice](README.md)

| Qué ves | Causa probable | Qué hacer |
|---|---|---|
| Emití un evento y no pasa nada | Nadie está procesando la cola | `python -m ubf work`, o deja corriendo `daemon` |
| El cron no dispara | `daemon` o `serve` no están activos, o el equipo estaba apagado | Déjalo corriendo. Con `misfire: skip`, un atraso mayor que `grace_seconds` se omite a propósito |
| El cron dispara a otra hora | `timezone` es `UTC` por defecto | Declara la zona, por ejemplo `America/Santiago` |
| `Zona horaria no disponible` en Windows | Python no encuentra la base de zonas horarias | Instala `tzdata` o usa `UTC` |
| `Bot no habilitado para disparo manual` | Está pausado o no tiene disparador `manual` | `enable BOT`, o agrega `{"type":"manual"}` |
| Una ejecución queda en `running` | El proceso murió a mitad | Se recupera sola cuando vence el lease (60 s) y vuelve a correr `work` |
| `cancel` respondió `cancel_requested` y sigue corriendo | La cancelación es cooperativa | Espera al siguiente punto de control, entre acciones |
| Una ejecución terminó en `failed` | Agotó sus intentos | `dlq list` para ver el error; corrige y `dlq retry ID` |
| `ID de evento reutilizado con datos distintos` | Se repitió un `--id` con otro payload | Usa un ID nuevo |
| El webhook responde 401 | Falta el token o no coincide | Define `UBF_WEBHOOK_TOKEN` en ambas terminales, con 16 caracteres o más |
| El monitoreo no avisó | El estado no cambió desde la última consulta | Es intencional: solo avisa en transiciones |
| `youtube_like solo admite disparador manual` | El bot tiene cron, intervalo o evento | Deja solo `{"type":"manual"}`. Es intencional: lo exigen las políticas de YouTube |
| `Un intento anterior … quedó sin confirmar` | No se supo si un mensaje o publicación salió | Míralo en la plataforma. No se reenvía solo para no duplicarlo |
| El panel no responde un rato | `serve` usa un hilo y hay una acción larga en curso | Espera, o corre los bots largos con `daemon` |
