"""Prueba del cliente JSON-2 contra un servidor FALSO local (no hay Odoo aqui). Ejecutar: python test_odoo_client.py
Comprueba la forma de la peticion segun la doc 19.0: POST /json/2/<modelo>/<metodo>, cabecera Authorization: bearer,
parametros por nombre, ids y context en el cuerpo. EJEMPLO: adaptar. NO prueba que Odoo 19 responda asi (eso solo se ve contra un Odoo real)."""
import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import odoo_client  # noqa: E402

VISTO = []


class Falso(BaseHTTPRequestHandler):
    def do_POST(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        VISTO.append((self.path, dict(self.headers), cuerpo))
        if self.path.endswith("/fallo"):
            self.send_response(422)
            self.end_headers()
            self.wfile.write(b'{"name":"odoo.exceptions.ValidationError","message":"x"}')
            return
        r = {"search_count": 3, "create": [7], "search_read": [{"id": 1, "name": "Empresa A"}]}.get(self.path.rsplit("/", 1)[1], True)
        if self.path == "/json/2/account.move/search_read":
            r = [{"name": "INV/2025/00001", "amount_untaxed": 100.0, "amount_tax": 21.0, "amount_total": 121.0, "state": "posted"}]
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(r).encode())

    def log_message(self, *a):
        pass


class TestCliente(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Falso)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        odoo_client.URL = "http://127.0.0.1:%d" % cls.srv.server_port
        odoo_client.KEY = "clave-de-prueba"
        odoo_client.DB = "demo"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        VISTO.clear()

    def test_ruta_cabeceras_y_cuerpo(self):
        self.assertEqual(odoo_client.create("res.partner", [{"name": "Ana"}], company_id=2), [7])
        ruta, cab, cuerpo = VISTO[0]
        self.assertEqual(ruta, "/json/2/res.partner/create")
        self.assertEqual(cab["Authorization"], "bearer clave-de-prueba")
        self.assertEqual(cab["X-Odoo-Database"], "demo")
        self.assertEqual(cuerpo, {"vals_list": [{"name": "Ana"}], "context": {"allowed_company_ids": [2]}})

    def test_write_con_ids(self):
        odoo_client.write("res.partner", [5], {"phone": "600"})
        self.assertEqual(VISTO[0][2], {"ids": [5], "vals": {"phone": "600"}})

    def test_impuesto_se_busca_en_ingles(self):
        import ejemplos_api
        self.assertEqual(ejemplos_api.tax_id(2, 21, "services"), 1)
        ruta, _, cuerpo = VISTO[0]
        self.assertEqual(ruta, "/json/2/account.tax/search_read")
        self.assertEqual(cuerpo["context"], {"allowed_company_ids": [2], "lang": "en_US"})
        self.assertIn(["description", "ilike", "services"], cuerpo["domain"])
        self.assertIn(["amount", "=", 21], cuerpo["domain"])

    def test_error_http_legible(self):
        with self.assertRaises(odoo_client.OdooError) as e:
            odoo_client.call("res.partner", "fallo")
        self.assertIn("HTTP 422", str(e.exception))


if __name__ == "__main__":
    unittest.main(verbosity=1)
