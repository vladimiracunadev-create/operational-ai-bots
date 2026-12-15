import unittest
from datetime import datetime, timezone
from ubf.cron import Cron, get_zone


def ts(*args, tz=timezone.utc):
    return datetime(*args, tzinfo=tz).timestamp()


class CronTests(unittest.TestCase):
    def test_step(self):
        self.assertEqual(Cron('*/15 * * * *').next_after(ts(2026, 1, 1, 10, 7)), ts(2026, 1, 1, 10, 15))

    def test_strictly_after(self):
        self.assertEqual(Cron('0 10 * * *').next_after(ts(2026, 1, 1, 10)), ts(2026, 1, 2, 10))

    def test_weekdays(self):
        self.assertEqual(Cron('0 9 * * 1-5').next_after(ts(2026, 1, 2, 10)), ts(2026, 1, 5, 9))

    def test_sunday_as_seven(self):
        self.assertEqual(Cron('0 0 * * 7').next_after(ts(2026, 1, 1)), ts(2026, 1, 4))

    def test_day_or_weekday(self):
        self.assertEqual(Cron('0 0 20 * 1').next_after(ts(2026, 1, 1)), ts(2026, 1, 5))

    def test_leap_day(self):
        self.assertEqual(Cron('0 0 29 2 *').next_after(ts(2026, 1, 1)), ts(2028, 2, 29))

    def test_impossible(self):
        with self.assertRaises(ValueError):
            Cron('0 0 31 2 *').next_after(ts(2026, 1, 1))

    def test_invalid(self):
        for expr in ('', '* * * *', '61 * * * *', '*/0 * * * *', 'a * * * *', '5-1 * * * *'):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                Cron(expr)

    def test_unknown_zone(self):
        with self.assertRaises(ValueError):
            Cron('* * * * *', 'Marte/Olympus')


class DstTests(unittest.TestCase):
    """Propiedades en America/Santiago, sin fijar fechas que dependan de la versión de tzdata."""

    def setUp(self):
        self.tz = get_zone('America/Santiago')

    def test_local_hour_is_stable_across_the_year(self):
        cron, t = Cron('30 9 * * *', 'America/Santiago'), ts(2026, 1, 1, 12, tz=self.tz)
        offsets = set()
        for _ in range(365):
            t = cron.next_after(t)
            local = datetime.fromtimestamp(t, self.tz)
            self.assertEqual((local.hour, local.minute), (9, 30))
            offsets.add(local.utcoffset())
        self.assertEqual(len(offsets), 2)

    def test_never_fires_twice_for_the_same_wall_time(self):
        cron, t, seen = Cron('30 23 * * *', 'America/Santiago'), ts(2026, 1, 1, tz=self.tz), set()
        for _ in range(365):
            t = cron.next_after(t)
            wall = datetime.fromtimestamp(t, self.tz).replace(tzinfo=None, fold=0)
            self.assertNotIn(wall, seen)
            seen.add(wall)


if __name__ == '__main__':
    unittest.main()
