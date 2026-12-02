"""EJEMPLO con datos inventados: adaptar a los datos reales. Pruebas (unittest, stdlib). Ejecutar: python test_mutacion.py
Mutacion = estropear UNA cifra a proposito y comprobar que el validador FALLA. Si un validador no falla con la mutacion, no sirve."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path

import auditar_excel as ae
import generar_datos_demo as gd
from ids_es import cif_ok, dni_ok, hacer_cif, hacer_dni, iban_es_ok, nie_ok

def preparar():
    d = gd.limpio()
    tmp = Path(tempfile.mkdtemp())
    gd.escribir(d, tmp / "l.xlsx")
    return d, tmp


class TestIds(unittest.TestCase):
    def test_validos_e_invalidos(self):
        self.assertTrue(dni_ok("12345678Z") and not dni_ok("12345678A"))
        self.assertTrue(nie_ok("X1234567L") and not nie_ok("X1234567A"))
        self.assertTrue(cif_ok("A58818501") and cif_ok(hacer_cif("B", 1234567)) and not cif_ok("A58818502"))
        self.assertTrue(dni_ok(hacer_dni(1)) and iban_es_ok("ES9121000418450200051332"))
        self.assertFalse(iban_es_ok("ES9121000418450200051333"))


class TestAuditor(unittest.TestCase):
    def test_limpio_sin_hallazgos(self):
        _, tmp = preparar()
        self.assertEqual(ae.auditar(ae.leer(tmp / "l.xlsx")), [])

    def test_detecta_todo_lo_sembrado(self):
        d = gd.ensuciar(gd.limpio())
        tmp = Path(tempfile.mkdtemp())
        gd.escribir(d, tmp / "s.xlsx")
        cods = {h["codigo"] for h in ae.auditar(ae.leer(tmp / "s.xlsx"))}
        self.assertEqual(gd.SEMBRADOS - cods, set(), "no detecta: %s" % (gd.SEMBRADOS - cods))

    def test_mutacion_una_cifra(self):
        d = gd.limpio()
        d["Facturas"][7]["total"] += 0.05  # mas que la tolerancia de 0,01
        tmp = Path(tempfile.mkdtemp())
        gd.escribir(d, tmp / "m.xlsx")
        self.assertIn("V01", {h["codigo"] for h in ae.auditar(ae.leer(tmp / "m.xlsx"))})

    def test_importes(self):
        self.assertEqual(ae.a_importe("1.234,56"), (1234.56, "texto"))
        self.assertEqual(ae.a_importe("1,234.56"), (1234.56, "texto"))
        self.assertEqual(ae.a_importe("1.234")[1], "ambiguo")
        self.assertEqual(ae.a_fecha("31/02/2024")[1], "imposible")


if __name__ == "__main__":
    unittest.main(verbosity=1)
