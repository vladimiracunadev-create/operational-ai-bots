# 🤝 Contribuir

Gracias por tu interés. Para cambios grandes, abre primero un issue.

## Flujo

1. Crea una rama desde `main`.
2. Haz un cambio acotado, con pruebas si toca comportamiento.
3. Verifica localmente lo mismo que corre el CI:

```sh
uv run --locked python -m unittest discover -s tests -v
uv run --locked python -m ubf --root demo-data demo
```

4. Actualiza la documentación afectada y el [CHANGELOG](CHANGELOG.md).
5. Abre el pull request explicando qué cambia y cómo lo comprobaste.

## Criterios

- Sin dependencias nuevas salvo necesidad justificada.
- Sin ejecución de código o shell recibido desde eventos.
- Sin secretos, datos personales ni bases `.ubf/` en commits.
- No documentar como disponible lo que no está implementado y probado.
