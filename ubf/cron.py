"""Expresiones cron de 5 campos, con zona horaria. Solo biblioteca estándar.

Soporta `*`, listas, rangos y pasos numéricos. Domingo es 0 o 7. Si día del mes y día de
la semana están ambos restringidos, basta que coincida uno (semántica de Vixie cron).
Cambios de hora: una hora local inexistente se omite y una repetida dispara una sola vez.
"""
from datetime import datetime, timezone

RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
HORIZON = 9 * 366 * 86400  # cubre un 29 de febrero incluso en un salto de 8 años


def _field(text, low, high):
    values = set()
    for part in text.split(','):
        base, slash, step_text = part.partition('/')
        if slash and (not step_text.isdecimal() or int(step_text) < 1):
            raise ValueError(f'Paso cron inválido: {part!r}')
        step = int(step_text) if slash else 1
        if base == '*':
            start, end = low, high
        else:
            a, dash, b = base.partition('-')
            if not a.isdecimal() or (dash and not b.isdecimal()):
                raise ValueError(f'Campo cron inválido: {part!r}')
            start = int(a)
            end = int(b) if dash else (high if slash else start)
        if not low <= start <= end <= high:
            raise ValueError(f'Valor cron fuera de rango: {part!r}')
        values.update(range(start, end + 1, step))
    return frozenset(values)


def get_zone(name):
    if name == 'UTC':
        return timezone.utc
    from zoneinfo import ZoneInfo
    try:
        return ZoneInfo(name)
    except Exception as exc:
        raise ValueError(f'Zona horaria no disponible: {name!r} (en Windows puede requerir tzdata)') from exc


class Cron:
    def __init__(self, expr, tz='UTC'):
        if not isinstance(expr, str) or not isinstance(tz, str) or len(expr.split()) != 5:
            raise ValueError('Cron requiere 5 campos: minuto hora día mes día-semana')
        fields = expr.split()
        self.minute, self.hour, self.day, self.month, dow = (
            _field(f, *r) for f, r in zip(fields, RANGES))
        self.weekday = frozenset(d % 7 for d in dow)
        self.any_day = fields[2].startswith('*')
        self.any_weekday = fields[4].startswith('*')
        self.zone = get_zone(tz)

    def _date_ok(self, local):
        if local.month not in self.month:
            return False
        dom = local.day in self.day
        dow = local.isoweekday() % 7 in self.weekday
        return (dom and dow) if (self.any_day or self.any_weekday) else (dom or dow)

    def next_after(self, ts):
        """Primer instante (epoch) estrictamente posterior a ts que cumple la expresión."""
        t = (int(ts) // 60 + 1) * 60
        limit = t + HORIZON
        while t < limit:
            local = datetime.fromtimestamp(t, self.zone)
            if not self._date_ok(local) or local.hour not in self.hour:
                t += (60 - local.minute) * 60
            elif local.minute not in self.minute or local.fold:
                t += 60
            else:
                return float(t)
        raise ValueError('La expresión cron nunca se cumple')
