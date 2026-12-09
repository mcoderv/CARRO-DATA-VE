# -*- coding: utf-8 -*-
"""
Tests de la capa de extraccion - CARRO_DATA_VE.

La suite no importaba NADA de src/extracto/: los dos modulos de red solo se
ejercitaban porque el gate los lanzaba como script. Aqui se cubren con el
transporte inyectado: sin red y sin dormir de verdad.

Cubre el cliente HTTP (reintentos, Retry-After numerico y en formato fecha
HTTP, tope de espera, 403 sin reintento, error de red, esquema y cache) y las
dos fuentes (verbatim y la trampa de /sale-prices, que trae dos listas).

Corre desde la raiz del proyecto:

    python -m unittest discover -s tests -v
"""

import base64
import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib import error as urllib_error

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.extracto import cliente_api as ca  # noqa: E402
from src.extracto import fuentes as fu  # noqa: E402

AHORA = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)


def _cuerpo(registros: int = 2) -> bytes:
    """Cuerpo JSON de ejemplo, con los campos que espera la API."""
    datos = [
        {
            "id": 1 + indice,
            "slug": f"ejemplo-{indice}",
            "price": 10000 + indice,
            "year": "2020",
            "brand": "Toyota",
            "model": "Corolla",
            "vehicle_type": "car",
        }
        for indice in range(registros)
    ]
    return json.dumps({"success": True, "data": datos}).encode("utf-8")


class _ClienteFalso:
    """Cliente de pruebas para las fuentes: no toca la red."""

    def __init__(self, datos):
        self.datos = datos
        self.peticiones = []
        self.rutas = []

    def obtener_json(self, url, *, campos_esperados=(), ruta_items=("data",),
                     ttl_horas=None):
        self.peticiones.append(url)
        self.rutas.append(tuple(ruta_items))
        return ca.RespuestaAPI(
            url=url,
            status=200,
            datos=self.datos,
            cabeceras={},
            desde_cache=False,
            intentos=1,
            espera_s=0.0,
            remaining=None,
            limite=None,
            bytes_cuerpo=0,
            cuerpo=b"",
        )


class TestClienteHTTP(unittest.TestCase):
    """El cliente HTTP: reintentos, rate-limit, esquema y cache."""

    def _cliente(self, guion, cache=False, directorio=None, reloj=None,
                 esperas=None):
        """Cliente con transporte guionado, sin red y sin dormir de verdad."""

        def transporte(url, timeout, user_agent):
            if not guion:
                raise AssertionError("se pidio una respuesta que el guion no tiene")
            return guion.pop(0)

        def dormir(segundos):
            if esperas is not None:
                esperas.append(segundos)

        def ahora():
            return reloj[0] if reloj is not None else AHORA

        return ca.ClienteAPI(
            cache=cache,
            directorio_cache=directorio,
            transportador=transporte,
            dormir=dormir,
            ahora=ahora,
        )

    def test_una_respuesta_valida_se_acepta(self):
        """Una respuesta buena se devuelve con sus cabeceras de rate-limit."""
        cuerpo = _cuerpo()
        cliente = self._cliente([
            ca.RespuestaCruda(200, {ca.CABECERA_REMAINING: "199",
                                    ca.CABECERA_LIMITE: "200"}, cuerpo),
        ])
        respuesta = cliente.obtener_json(
            "https://ejemplo.test/catalogo",
            campos_esperados=("slug", "price", "year"),
        )
        self.assertEqual(respuesta.status, 200)
        self.assertTrue(respuesta.ok)
        self.assertIs(respuesta.datos["success"], True)
        self.assertEqual(respuesta.remaining, 199)
        self.assertEqual(respuesta.limite, 200)
        self.assertEqual(respuesta.intentos, 1)

    def test_el_cuerpo_vuelve_byte_a_byte(self):
        """El cuerpo crudo se devuelve tal cual: no se re-serializa."""
        cuerpo = _cuerpo()
        cliente = self._cliente([ca.RespuestaCruda(200, {}, cuerpo)])
        respuesta = cliente.obtener_json("https://ejemplo.test/catalogo")
        self.assertEqual(respuesta.cuerpo, cuerpo)

    def test_los_datos_no_se_transforman(self):
        """Los valores llegan verbatim: ni converts ni los tocas."""
        cliente = self._cliente([ca.RespuestaCruda(200, {}, _cuerpo())])
        respuesta = cliente.obtener_json("https://ejemplo.test/catalogo")
        primero = respuesta.datos["data"][0]
        self.assertEqual(primero["price"], 10000)
        self.assertIsInstance(primero["price"], int)
        self.assertEqual(primero["year"], "2020")

    def test_un_429_se_reintenta_con_retry_after(self):
        """Un 429 con Retry-After numerico espera lo que dice la API."""
        esperas = []
        cliente = self._cliente([
            ca.RespuestaCruda(429, {ca.CABECERA_RETRY_AFTER: "7"}, b""),
            ca.RespuestaCruda(200, {}, _cuerpo()),
        ], esperas=esperas)
        respuesta = cliente.obtener_json("https://ejemplo.test/catalogo")
        self.assertEqual(respuesta.intentos, 2)
        self.assertEqual(esperas, [7.0])

    def test_retry_after_en_formato_fecha_http(self):
        """Retry-After tambien puede ser una fecha HTTP: se traduce a segundos."""
        esperas = []
        momento = AHORA + timedelta(seconds=7)
        cliente = self._cliente([
            ca.RespuestaCruda(429, {
                ca.CABECERA_RETRY_AFTER: format_datetime(momento, usegmt=True),
            }, b""),
            ca.RespuestaCruda(200, {}, _cuerpo()),
        ], esperas=esperas)
        respuesta = cliente.obtener_json("https://ejemplo.test/catalogo")
        self.assertEqual(respuesta.intentos, 2)
        self.assertEqual(len(esperas), 1)
        self.assertGreater(esperas[0], 5.0)
        self.assertLess(esperas[0], 9.0)

    def test_un_retry_after_imposible_corta_la_corrida(self):
        """Si la API pide esperar de mas, se corta en vez de dejar el cron colgado."""
        cliente = self._cliente([
            ca.RespuestaCruda(429, {ca.CABECERA_RETRY_AFTER: "99999"}, b""),
        ])
        with self.assertRaises(ca.ErrorClienteAPI):
            cliente.obtener_json("https://ejemplo.test/catalogo")

    def test_un_403_no_se_reintenta(self):
        """El 403 no va a mejorar: se falla en el primer intento."""
        cliente = self._cliente([ca.RespuestaCruda(403, {}, b"denegado")])
        with self.assertRaises(ca.ErrorHTTP):
            cliente.obtener_json("https://ejemplo.test/catalogo")
        self.assertEqual(cliente.peticiones, 1)

    def test_un_error_de_red_agota_los_intentos(self):
        """Si la red falla siempre, se avisa tras todos los intentos."""
        def transporte_fallido(url, timeout, user_agent):
            raise urllib_error.URLError("no hay red")

        cliente = ca.ClienteAPI(
            transportador=transporte_fallido,
            dormir=lambda segundos: None,
            ahora=lambda: AHORA,
        )
        with self.assertRaises(ca.ErrorRed) as contexto:
            cliente.obtener_json("https://ejemplo.test/catalogo")
        intentos = config.HTTP_REINTENTOS + 1
        self.assertIn(f"tras {intentos} intentos", str(contexto.exception))

    def test_una_forma_equivocada_falla_con_error_de_esquema(self):
        """Si falta un campo esperado, falla con ErrorEsquema, no con ceros."""
        cuerpo = json.dumps({"success": True, "data": [{"id": 1}]}).encode("utf-8")
        cliente = self._cliente([ca.RespuestaCruda(200, {}, cuerpo)])
        with self.assertRaises(ca.ErrorEsquema):
            cliente.obtener_json(
                "https://ejemplo.test/catalogo",
                campos_esperados=("slug", "price"),
            )

    def test_la_cache_devuelve_los_mismos_datos(self):
        """La segunda peticion sale de la cache, sin tocar la red."""
        with tempfile.TemporaryDirectory() as carpeta:
            primero = self._cliente([ca.RespuestaCruda(200, {}, _cuerpo())],
                                    cache=True, directorio=carpeta)
            primero.obtener_json("https://ejemplo.test/catalogo")

            segundo = self._cliente([], cache=True, directorio=carpeta)
            respuesta = segundo.obtener_json("https://ejemplo.test/catalogo")
            self.assertTrue(respuesta.desde_cache)
            self.assertEqual(respuesta.datos["data"][0]["slug"], "ejemplo-0")

    def test_un_registro_caducado_no_se_sirve(self):
        """Pasada la vida de la cache, se vuelve a pedir."""
        with tempfile.TemporaryDirectory() as carpeta:
            reloj = [AHORA]
            primero = self._cliente([ca.RespuestaCruda(200, {}, _cuerpo())],
                                    cache=True, directorio=carpeta, reloj=reloj)
            primero.obtener_json("https://ejemplo.test/catalogo")

            reloj[0] = AHORA + timedelta(hours=config.HORAS_CACHE_LISTADOS + 1)
            segundo = self._cliente([ca.RespuestaCruda(200, {}, _cuerpo())],
                                    cache=True, directorio=carpeta, reloj=reloj)
            respuesta = segundo.obtener_json("https://ejemplo.test/catalogo")
            self.assertFalse(respuesta.desde_cache)

    def test_la_cache_se_puede_desactivar(self):
        """Con la cache apagada, cada peticion vuelve a la fuente."""
        with tempfile.TemporaryDirectory() as carpeta:
            cliente = self._cliente(
                [ca.RespuestaCruda(200, {}, _cuerpo()),
                 ca.RespuestaCruda(200, {}, _cuerpo())],
                cache=False, directorio=carpeta,
            )
            cliente.obtener_json("https://ejemplo.test/catalogo")
            respuesta = cliente.obtener_json("https://ejemplo.test/catalogo")
            self.assertFalse(respuesta.desde_cache)
            self.assertEqual(cliente.peticiones, 2)


class TestFuentes(unittest.TestCase):
    """Las dos fuentes: verbatim, y la trampa de /sale-prices."""

    def test_catalogo_devuelve_los_datos_verbatim(self):
        """catalogo() devuelve la lista tal cual, sin copias ni limpiezas."""
        registro = {"id": 1, "slug": "a-1", "price": 100, "city_name": "None"}
        cliente = _ClienteFalso({"success": True, "data": [registro]})
        datos = fu.catalogo(cliente)
        self.assertEqual(datos, [registro])
        self.assertIs(datos[0], registro)

    def test_ventas_lee_de_data_sales_y_no_de_data_models(self):
        """En /sale-prices hay dos listas: la de ventas es data.sales."""
        venta = {"slug": "v-1", "price": 9000, "sold_date": "2026-12-01"}
        cliente = _ClienteFalso({
            "success": True,
            "data": {
                "models": [{"model": "Corolla", "count": 10}],
                "sales": [venta],
            },
        })
        datos = fu.ventas(cliente)
        self.assertEqual(datos, [venta])

    def test_las_fuentes_piden_sus_urls(self):
        """Cada fuente pide su endpoint."""
        cliente_catalogo = _ClienteFalso({"success": True, "data": []})
        cliente_ventas = _ClienteFalso({"success": True, "data": {"sales": []}})
        fu.catalogo(cliente_catalogo)
        fu.ventas(cliente_ventas)
        self.assertIn("/landing/catalog", cliente_catalogo.peticiones[0])
        self.assertIn("/landing/sale-prices", cliente_ventas.peticiones[0])

    def test_las_fuentes_piden_las_rutas_de_items_correctas(self):
        """El catalogo lee data y las ventas leen data.sales."""
        cliente_catalogo = _ClienteFalso({"success": True, "data": []})
        cliente_ventas = _ClienteFalso({"success": True, "data": {"sales": []}})
        fu.catalogo(cliente_catalogo)
        fu.ventas(cliente_ventas)
        self.assertEqual(cliente_catalogo.rutas[0], ("data",))
        self.assertEqual(cliente_ventas.rutas[0], ("data", "sales"))


class TestCacheExacta(unittest.TestCase):
    """La cache guarda el crudo tal cual y no pierde el limite de tasa.

    Desde D-040 la suite completa corre dentro del gate: sin estas pruebas,
    una regresion en la capa de red pasaba el control previo al commit.
    """

    def _cliente(self, guion, cache=False, directorio=None):
        """Cliente con transporte guionado, sin red y sin dormir de verdad."""

        def transporte(url, timeout, user_agent):
            if not guion:
                raise AssertionError("se pidio una respuesta que el guion no tiene")
            return guion.pop(0)

        return ca.ClienteAPI(
            cache=cache,
            directorio_cache=directorio,
            transportador=transporte,
            dormir=lambda segundos: None,
            ahora=lambda: AHORA,
        )

    def test_la_cache_guarda_los_bytes_originales(self):
        """El archivo de cache guarda los bytes EXACTOS del crudo.

        Con la decodificacion con replaces, un cuerpo que no es UTF-8 valido
        se guardaba con caracteres de sustitucion: los bytes cambiaban y su
        SHA-256 ya no era el del original.
        """
        crudo = b'{"success":true,"data":[{"slug":"a\xff\xfe"}]}'
        with tempfile.TemporaryDirectory() as carpeta:
            cliente = self._cliente([], cache=True, directorio=carpeta)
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

    def test_la_cache_sirve_los_mismos_bytes(self):
        """La segunda peticion sale de la cache con los mismos bytes."""
        cuerpo = _cuerpo()
        with tempfile.TemporaryDirectory() as carpeta:
            primero = self._cliente([ca.RespuestaCruda(200, {}, cuerpo)],
                                    cache=True, directorio=carpeta)
            primera = primero.obtener_json("https://ejemplo.test/catalogo")
            segundo = self._cliente([], cache=True, directorio=carpeta)
            segunda = segundo.obtener_json("https://ejemplo.test/catalogo")
            self.assertFalse(primera.desde_cache)
            self.assertTrue(segunda.desde_cache)
            self.assertEqual(segunda.cuerpo, cuerpo)
            self.assertEqual(
                hashlib.sha256(segunda.cuerpo).hexdigest(),
                hashlib.sha256(cuerpo).hexdigest(),
            )

    def test_la_cache_restaura_el_limite_de_tasa(self):
        """Servir de la cache no deja el limite de tasa en un dato viejo."""
        with tempfile.TemporaryDirectory() as carpeta:
            primero = self._cliente([ca.RespuestaCruda(
                200, {ca.CABECERA_REMAINING: "199", ca.CABECERA_LIMITE: "200"},
                _cuerpo())], cache=True, directorio=carpeta)
            primero.obtener_json("https://ejemplo.test/catalogo")
            segundo = self._cliente([], cache=True, directorio=carpeta)
            respuesta = segundo.obtener_json("https://ejemplo.test/catalogo")
            self.assertTrue(respuesta.desde_cache)
            self.assertEqual(respuesta.remaining, 199)
            self.assertEqual(respuesta.limite, 200)

    def test_una_cache_corrupta_no_tumba_la_corrida(self):
        """Si el archivo de cache esta roto, se vuelve a pedir el dato."""
        with tempfile.TemporaryDirectory() as carpeta:
            cliente = self._cliente([ca.RespuestaCruda(200, {}, _cuerpo())],
                                    cache=True, directorio=carpeta)
            url = "https://ejemplo.test/catalogo"
            ruta = cliente._ruta_cache(url)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(
                json.dumps({"url": url, "fecha_utc": AHORA.isoformat(),
                            "cuerpo_b64": base64.b64encode(b"no soy json"
                                                           ).decode("ascii")}),
                encoding="utf-8")
            respuesta = cliente.obtener_json(url)
            self.assertFalse(respuesta.desde_cache)
            self.assertEqual(respuesta.status, 200)

    def test_las_urls_de_las_fuentes_salen_de_la_configuracion(self):
        """Las fuentes se construyen con las constantes de config."""
        self.assertEqual(fu.URL_CATALOGO,
                         config.API_BASE_URL + config.ENDPOINT_CATALOG)
        self.assertEqual(fu.URL_VENTAS,
                         config.API_BASE_URL + config.ENDPOINT_SALE_PRICES)
        self.assertEqual(fu.RUTA_CATALOGO, ("data",))
        self.assertEqual(fu.RUTA_VENTAS, ("data", "sales"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
