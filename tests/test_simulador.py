"""Cada bot del catálogo corre de punta a punta en el simulador, sin red externa."""
import json
import unittest

from ubf import simulador


class Simulador(unittest.TestCase):
    def test_hay_un_escenario_por_bot(self):
        carpetas = sorted(p.parent.name for p in simulador.BOTS.glob('*/bots.json'))
        self.assertEqual([e[0] for e in simulador.ESCENARIOS], carpetas)

    def test_todos_corren_sin_errores(self):
        for escenario in simulador.ESCENARIOS:
            with self.subTest(bot=escenario[0]):
                r = simulador.simular(escenario[0][:2])
                self.assertEqual([e for p in r['pasos'] for e in p['errores']], [])
                self.assertTrue(any(p['acciones'] for p in r['pasos']))

    def test_monitoreo_avisa_solo_en_los_cambios(self):
        pasos = simulador.simular('02')['pasos']
        self.assertEqual([[t for t in p['eventos'] if t.startswith('service.')] for p in pasos],
                         [[], ['service.down'], [], ['service.up']])

    def test_ticket_urgente_se_escala(self):
        paso = simulador.simular('05')['pasos'][0]
        self.assertIn('ticket.clasificado', paso['eventos'])
        self.assertIn('urgente', json.dumps(paso['archivos']))

    def test_bot_desconocido(self):
        with self.assertRaises(ValueError):
            simulador.simular('99')


if __name__ == '__main__':
    unittest.main()
