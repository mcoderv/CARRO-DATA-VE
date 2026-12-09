# -*- coding: utf-8 -*-
"""Tests de la capa de extraccion - CARRO_DATA_VE.

Este fichero es el que hace que la suite toque src/extracto/: hasta ahora
NINGUN test importaba el cliente HTTP ni las fuentes, de modo que una
regresion en la capa de red pasaba el control previo al commit (D-036).

Todo corre SIN red y SIN esperas de verdad: el transporte, el reloj y la
espera se inyectan.

Corre desde la raiz del proyecto:
    python -m unittest discover -s tests -v
"""

import base64
import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.extracto import cliente_api  # noqa: E402
from src.extracto import fuentes  # noqa: E402

AHORA = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


def _cuerpo(slug="a", precio=10000):
    """Cuerpo JSON de ejemplo, con los campos que espera la API."""
    return json.dumps({
        "success": True,
        "data": [{
            "id": 1, "slug": slug, "price": precio, "year": "2020",
            "brand": "Toyota", "model": "Corolla", "vehicle_type": "car",
        }],
    }).encode("utf-8")


class TestCacheExacta(unittest.TestCase):
    """La cache guarda el crudo tal cual, byte a byte (D-030)."""

    def test_lo_guardado_son_los_bytes_originales(self):
        """El archivo de cache guarda los bytes EXACTOS, sin deformarlos.

        Con la decodificacion con replaces, un cuerpo que no es UTF-8 valido
        se guardaba con caracteres de sustitucion: los bytes del crudo
        cambiaban y su SHA-256 ya no era el del original.
        """
        crudo = b'{"success":true,"data":[{"slug":"a\xff\xfe"}]}'
        with tempfile.TemporaryDirectory() as carpeta:
            cliente = cliente_api.ClienteAPI(
                cache=True, directorio_cache=carpeta,
                transportador=lambda *a: None,  # no se usa
                dormir=lambda segundos: None, ahora=lambda: AHORA,
            )
            url = "https://ejemplo.test/crudo"
            cliente._guardar_cache(url, crudo, {})
            registro = json.loads(
                cliente._ruta_cache(url).read_text(encoding="utf-8"))
            self.assertNotIn("cuerpo", registro)
            guardado = base64.b64decode(registro["cuerpo_b64"])
            self.assertEqual(guardado, crudo)
            self.assertEqual(
                hashlib.sha256(guardado).hexdigest(),
                hashlib.sha256(crudo).hexdigest(),
            )

    def test_la_via_publica_devuelve_el_mismo_cuerpo(self):
        """La segunda llamada sale de la cache con los mismos bytes."""
        cuerpo = _cuerpo(slug="\u00f1-and\u00fa")
        guion = [cliente_api.RespuestaCruda(
            200, {cliente_api.CABECERA_REMAINING: "199",
                  cliente_api.CABECERA_LIMITE: "200"}, cuerpo)]

        def transporte(url, timeout, user_agent):
            return guion.pop(0)

        with tempfile.TemporaryDirectory() as carpeta:
            cliente = cliente_api.ClienteAPI(
                cache=True, directorio_cache=carpeta, transportador=transporte,
                dormir=lambda segundos: None, ahora=lambda: AHORA,
            )
            primera = cliente.obtener_json(
                "https://ejemplo.test/cache",
                campos_esperados=("slug", "price", "year"))
            segunda = cliente.obtener_json(
                "https://ejemplo.test/cache",
                campos_esperados=("slug", "price", "year"))
            self.assertFalse(primera.desde_cache)
            self.assertTrue(segunda.desde_cache)
            self.assertEqual(segunda.cuerpo, primera.cuerpo)
            self.assertEqual(segunda.cuerpo, cuerpo)
            self.assertEqual(
                hashlib.sha256(segunda.cuerpo).hexdigest(),
                hashlib.sha256(cuerpo).hexdigest(),
            )

    def test_la_cache_restaura_el_limite_de_tasa(self):
        """Servir de la cache no deja el limite de tasa en un dato viejo.

        Sin esto, la pausa proporcional de la peticion siguiente se decidiria
        con el remaining de otra respuesta.
        """
        guion = [cliente_api.RespuestaCruda(
            200, {cliente_api.CABECERA_REMAINING: "199",
                  cliente_api.CABECERA_LIMITE: "200"}, _cuerpo())]

        def transporte(url, timeout, user_agent):
            return guion.pop(0)

        with tempfile.TemporaryDirectory() as carpeta:
            cliente = cliente_api.ClienteAPI(
                cache=True, directorio_cache=carpeta, transportador=transporte,
                dormir=lambda segundos: None, ahora=lambda: AHORA,
            )
            cliente.obtener_json("https://ejemplo.test/cache",
                                 campos_esperados=("slug",))
            otro = cliente_api.ClienteAPI(
                cache=True, directorio_cache=carpeta, transportador=transporte,
                dormir=lambda segundos: None, ahora=lambda: AHORA,
            )
            respuesta = otro.obtener_json("https://ejemplo.test/cache",
                                          campos_esperados=("slug",))
            self.assertTrue(respuesta.desde_cache)
            self.assertEqual(respuesta.remaining, 199)
            self.assertEqual(respuesta.limite, 200)
            self.assertEqual(
                respuesta.cabeceras.get(cliente_api.CABECERA_REMAINING), "199")

    def test_una_cache_corrupta_no_tumba_la_corrida(self):
        """Si el archivo de cache esta roto, se vuelve a pedir el dato."""
        with tempfile.TemporaryDirectory() as carpeta:
            cliente = cliente_api.ClienteAPI(
                cache=True, directorio_cache=carpeta,
                transportador=lambda url, timeout, user_agent:
                    cliente_api.RespuestaCruda(200, {}, _cuerpo()),
                dormir=lambda segundos: None, ahora=lambda: AHORA,
            )
            url = "https://ejemplo.test/cache"
            ruta = cliente._ruta_cache(url)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(
                json.dumps({"url": url, "fecha_utc": AHORA.isoformat(),
                            "cuerpo_b64": base64.b64encode(b"no soy json"
                                                           ).decode("ascii")}),
                encoding="utf-8")
            respuesta = cliente.obtener_json(url, campos_esperados=("slug",))
            self.assertFalse(respuesta.desde_cache)
            self.assertEqual(respuesta.status, 200)

    def test_una_cache_vieja_se_ignora(self):
        """Pasada la vida de la cache, se vuelve a pedir el dato."""
        with tempfile.TemporaryDirectory() as carpeta:
            cliente = cliente_api.ClienteAPI(
                cache=True, directorio_cache=carpeta,
                transportador=lambda url, timeout, user_agent:
                    cliente_api.RespuestaCruda(200, {}, _cuerpo()),
                dormir=lambda segundos: None, ahora=lambda: AHORA,
            )
            url = "https://ejemplo.test/cache"
            cliente._guardar_cache(url, _cuerpo(), {})
            mas_tarde = datetime(2026, 12, 9, 20, 0, tzinfo=timezone.utc)
            cliente._ahora = lambda: mas_tarde
            respuesta = cliente.obtener_json(url, campos_esperados=("slug",))
            self.assertFalse(respuesta.desde_cache)


class TestRetryAfter(unittest.TestCase):
    """El Retry-After se respeta en los dos formatos que manda la API."""

    def _cliente(self, guion, esperas):
        def transporte(url, timeout, user_agent):
            return guion.pop(0)

        return cliente_api.ClienteAPI(
            cache=False, transportador=transporte,
            dormir=esperas.append, ahora=lambda: AHORA)

    def test_retry_after_en_formato_fecha(self):
        """Un Retry-After en formato HTTP-date se convierte a segundos."""
        guion = [
            cliente_api.RespuestaCruda(
                429, {"retry-after": "Wed, 09 Dec 2026 12:00:30 GMT"}, b""),
            cliente_api.RespuestaCruda(200, {}, _cuerpo()),
        ]
        esperas = []
        cliente = self._cliente(guion, esperas)
        respuesta = cliente.obtener_json("https://ejemplo.test/ventas",
                                          campos_esperados=("slug",))
        self.assertEqual(respuesta.status, 200)
        self.assertEqual(len(esperas), 1)
        self.assertAlmostEqual(esperas[0], 30.0, delta=1.0)

    def test_retry_por_encima_del_tope_corta_la_corrida(self):
        """Un Retry-After enorme corta la corrida en vez de colgar el cron."""
        guion = [cliente_api.RespuestaCruda(
            429, {"retry-after": "9999"}, b"")]
        esperas = []
        cliente = self._cliente(guion, esperas)
        with self.assertRaises(cliente_api.ErrorClienteAPI):
            cliente.obtener_json("https://ejemplo.test/ventas",
                                 campos_esperados=("slug",))
        self.assertEqual(esperas, [])


class TestFuentesConectadas(unittest.TestCase):
    """Las fuentes, comprobadas desde la suite y no solo desde su modulo."""

    def test_las_urls_salen_de_la_configuracion(self):
        """Las URLs se construyen con las constantes de config."""
        self.assertEqual(fuentes.URL_CATALOGO,
                         config.API_BASE_URL + config.ENDPOINT_CATALOG)
        self.assertEqual(fuentes.URL_VENTAS,
                         config.API_BASE_URL + config.ENDPOINT_SALE_PRICES)

    def test_la_ruta_de_ventas_es_data_sales(self):
        """La primera lista de /sale-prices NO es la de ventas (trampa 12)."""
        self.assertEqual(fuentes.RUTA_CATALOGO, ("data",))
        self.assertEqual(fuentes.RUTA_VENTAS, ("data", "sales"))

    def test_el_catalogo_sale_verbatim_del_transporte(self):
        """El vehiculo llega tal cual: sin copias ni limpiezas."""
        vehiculo = {
            "id": 10775, "slug": "chevrolet-silverado-1415",
            "url": "https://conduceapp.com/listing/chevrolet-silverado-1415",
            "image": "", "year": "1415", "brand": "Chevrolet",
            "model": "Silverado", "version": "", "vehicle_type": "car",
            "city_id": None, "city_name": "None", "country_id": None,
            "price": 0,
        }
        cuerpo = json.dumps({"success": True, "data": [vehiculo]}).encode("utf-8")

        def transporte(url, timeout, user_agent):
            return cliente_api.RespuestaCruda(200, {}, cuerpo)

        cliente = cliente_api.ClienteAPI(
            cache=False, transportador=transporte,
            dormir=lambda segundos: None)
        recibidos = fuentes.catalogo(cliente)
        self.assertEqual(recibidos, [vehiculo])
        self.assertEqual(recibidos[0]["city_name"], "None")
        self.assertEqual(recibidos[0]["price"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
