# -*- coding: utf-8 -*-
"""Tests del cliente de D1 (pieza 11) - CARRO_DATA_VE.

Sin red, sin credenciales y sin ficheros: el transporte y el reloj se
inyectan. Cada test declara en su docstring QUE CASO CUBRE. Corre desde la
raiz:

    python -m unittest discover -s tests -v
"""

import json
import subprocess
import sys
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.almacenamiento import d1  # noqa: E402
from src.almacenamiento.r2 import RespuestaR2  # noqa: E402

TOKEN = "token-de-prueba-123"
CUENTA = "cuenta-de-prueba"
BASE = "base-de-prueba"
URL_QUERY = config.D1_API_BASE.format(
    account_id=CUENTA, database_id=BASE) + "/query"
URL_RAW = config.D1_API_BASE.format(
    account_id=CUENTA, database_id=BASE) + "/raw"

COLUMNAS19 = list(d1.ESQUEMA["reporte_diario"])


def _respuesta(datos, status=200):
    """RespuestaR2 de ejemplo con un cuerpo JSON dado."""
    if isinstance(datos, (bytes, bytearray)):
        cuerpo = bytes(datos)
    else:
        cuerpo = json.dumps(datos).encode("utf-8")
    return RespuestaR2(status=status, cabeceras={}, cuerpo=cuerpo)


def _fila19(indice):
    """Fila completa de reporte_diario (19 columnas)."""
    return {columna: indice for columna in COLUMNAS19}


class _Transporte:
    """Transporte de guion: captura la llamada y devuelve lo que toque."""

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []

    def __call__(self, metodo, url, cabeceras, cuerpo):
        self.llamadas.append({
            "metodo": metodo,
            "url": url,
            "cabeceras": dict(cabeceras),
            "cuerpo": cuerpo,
        })
        if not self.respuestas:
            raise AssertionError("el guion de respuestas esta vacio")
        elemento = self.respuestas.pop(0)
        if isinstance(elemento, Exception):
            raise elemento
        return elemento


def _cliente(transporte, dormir=None, reintentos=None):
    argumentos = {"transportador": transporte,
                  "dormir": dormir or (lambda segundos: None)}
    if reintentos is not None:
        argumentos["reintentos"] = reintentos
    return d1.ClienteD1(TOKEN, CUENTA, BASE, **argumentos)


class TestUrlYCabeceras(unittest.TestCase):
    """R1, R9 y construccion del endpoint."""

    def test_url_query_y_raw(self):
        """1. La URL de /query y la de /raw salen de config.D1_API_BASE."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": [{"results": []}]}),
            _respuesta({"success": True,
                        "result": [{"results": {"columns": [], "rows": []}}]}),
        ])
        cliente = _cliente(transporte)
        cliente.leer("SELECT 1")
        cliente.escribir_filas("corridas", ["id_corrida"],
                               [{"id_corrida": "x"}],
                               clave_primaria=["id_corrida"])
        self.assertEqual(transporte.llamadas[0]["url"], URL_QUERY)
        self.assertEqual(transporte.llamadas[1]["url"], URL_RAW)

    def test_authorization_y_content_type(self):
        """2. La peticion lleva Authorization Bearer y Content-Type."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": [{"results": []}]}),
        ])
        cliente = _cliente(transporte)
        cliente.leer("SELECT 1")
        cabeceras = transporte.llamadas[0]["cabeceras"]
        self.assertEqual(cabeceras["Authorization"], "Bearer " + TOKEN)
        self.assertEqual(cabeceras["Content-Type"], "application/json")

    def test_cuerpo_de_query(self):
        """3. El cuerpo JSON de /query es {"sql": ..., "params": [...]}."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": [{"results": []}]}),
        ])
        cliente = _cliente(transporte)
        cliente.leer("SELECT * FROM corridas WHERE id_corrida = ?", ["x"])
        cuerpo = json.loads(transporte.llamadas[0]["cuerpo"])
        self.assertEqual(cuerpo["sql"],
                         "SELECT * FROM corridas WHERE id_corrida = ?")
        self.assertEqual(cuerpo["params"], ["x"])

    def test_cuerpo_de_raw(self):
        """4. El cuerpo JSON de /raw es {"batch": [...]}."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        cliente.escribir_filas("corridas", ["id_corrida"],
                               [{"id_corrida": "x"}])
        cuerpo = json.loads(transporte.llamadas[0]["cuerpo"])
        self.assertIn("batch", cuerpo)
        self.assertIsInstance(cuerpo["batch"], list)
        self.assertEqual(len(cuerpo["batch"]), 1)


class TestLectura(unittest.TestCase):
    """R11: filas como diccionarios."""

    def test_leer_devuelve_filas(self):
        """5. leer devuelve las filas como lista de diccionarios."""
        transporte = _Transporte([
            _respuesta({
                "success": True,
                "result": [{"results": [{"a": 1}, {"a": 2}]}],
            }),
        ])
        cliente = _cliente(transporte)
        respuesta = cliente.leer("SELECT a FROM t")
        self.assertEqual(respuesta.filas, ({"a": 1}, {"a": 2}))
        self.assertTrue(respuesta.exito)

    def test_leer_sin_filas(self):
        """6. leer devuelve las filas vacias sin error cuando no hay ninguna."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": [{"results": []}]}),
        ])
        cliente = _cliente(transporte)
        respuesta = cliente.leer("SELECT a FROM t")
        self.assertEqual(respuesta.filas, ())
        self.assertTrue(respuesta.exito)


class TestErrores(unittest.TestCase):
    """R6, R9 y R10: success=false, 403, 429, 400 y red."""

    def test_success_false_es_error_sql(self):
        """7. success=false produce ErrorSQL con el mensaje de D1 (HTTP 200)."""
        transporte = _Transporte([
            _respuesta({"success": False,
                        "errors": [{"code": 7500,
                                    "message": "no such table: x"}],
                        "result": []}),
        ])
        cliente = _cliente(transporte)
        with self.assertRaises(d1.ErrorSQL) as contexto:
            cliente.leer("SELECT * FROM x")
        self.assertIn("no such table", str(contexto.exception))

    def test_elemento_con_success_false_es_error_sql(self):
        """28. un elemento del batch con success=false produce ErrorSQL."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": [
                {"success": False,
                 "results": {"columns": [], "rows": []}},
            ]}),
        ])
        cliente = _cliente(transporte)
        with self.assertRaises(d1.ErrorSQL) as contexto:
            cliente.leer("SELECT 1")
        self.assertIn("success=false", str(contexto.exception))

    def test_403_es_error_http_sin_token(self):
        """8. un 403 produce ErrorHTTP con su mensaje y sin el token."""
        transporte = _Transporte([_respuesta(b"denegado", status=403)])
        cliente = _cliente(transporte)
        with self.assertRaises(d1.ErrorHTTP) as contexto:
            cliente.leer("SELECT 1")
        mensaje = str(contexto.exception)
        self.assertIn("token invalido o expirado", mensaje)
        self.assertNotIn(TOKEN, mensaje)

    def test_429_se_reintenta(self):
        """9. un 429 se reintenta y a la segunda va bien (sin esperar)."""
        esperas = []
        transporte = _Transporte([
            RespuestaR2(429, {}, b""),
            _respuesta({"success": True, "result": [{"results": []}]}),
        ])
        cliente = _cliente(transporte, dormir=lambda s: esperas.append(s))
        respuesta = cliente.leer("SELECT 1")
        self.assertTrue(respuesta.exito)
        self.assertEqual(len(transporte.llamadas), 2)
        self.assertEqual(len(esperas), 1)
        self.assertGreater(esperas[0], 0)

    def test_400_no_se_reintenta(self):
        """10. un 400 NO se reintenta (el transportador solo recibe una llamada)."""
        transporte = _Transporte([
            _respuesta({"success": False,
                        "errors": [{"code": 1, "message": "peticion mal formada"}]},
                       status=400),
        ])
        cliente = _cliente(transporte)
        with self.assertRaises(d1.ErrorHTTP):
            cliente.leer("SELECT 1")
        self.assertEqual(len(transporte.llamadas), 1)

    def test_fallo_de_red_agota_reintentos(self):
        """11. un fallo de red agota los reintentos y produce ErrorRed."""

        class _SiempreFalla:
            def __init__(self):
                self.llamadas = 0

            def __call__(self, metodo, url, cabeceras, cuerpo):
                self.llamadas += 1
                raise urllib.error.URLError("sin red")

        transporte = _SiempreFalla()
        cliente = _cliente(transporte)
        with self.assertRaises(d1.ErrorRed):
            cliente.leer("SELECT 1")
        self.assertEqual(transporte.llamadas, config.HTTP_REINTENTOS + 1)


class TestTroceado(unittest.TestCase):
    """R3, R4 y R5: filas por sentencia y lotes."""

    def test_19_columnas_cinco_filas(self):
        """12. escribir_filas con 19 columnas hace sentencias de 5 filas (R3)."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        cliente.escribir_filas("reporte_diario", COLUMNAS19,
                                [_fila19(i) for i in range(10)])
        cuerpo = json.loads(transporte.llamadas[0]["cuerpo"])
        sentencias = cuerpo["batch"]
        self.assertEqual(len(sentencias), 2)
        self.assertEqual(len(sentencias[0]["params"]), 5 * 19)
        self.assertEqual(len(sentencias[1]["params"]), 5 * 19)

    def test_2_columnas_50_filas(self):
        """13. escribir_filas con 2 columnas hace sentencias de 50 filas (R3)."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        filas = [{"slug": "s" + str(i), "precio_usd": i} for i in range(100)]
        cliente.escribir_filas("ventas_reales", ["slug", "precio_usd"], filas)
        cuerpo = json.loads(transporte.llamadas[0]["cuerpo"])
        sentencias = cuerpo["batch"]
        self.assertEqual(len(sentencias), 2)
        self.assertEqual(len(sentencias[0]["params"]), 50 * 2)
        self.assertEqual(len(sentencias[1]["params"]), 50 * 2)

    def test_200_filas_una_peticion(self):
        """14. 200 filas se van en UNA peticion a /raw, en varias sentencias (R4)."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        escritas = cliente.escribir_filas(
            "reporte_diario", COLUMNAS19, [_fila19(i) for i in range(200)])
        self.assertEqual(escritas, 200)
        self.assertEqual(len(transporte.llamadas), 1)
        cuerpo = json.loads(transporte.llamadas[0]["cuerpo"])
        self.assertEqual(len(cuerpo["batch"]), 40)

    def test_450_filas_tres_peticiones(self):
        """15. 450 filas se van en 3 peticiones (450 = 200 + 200 + 50) (R5)."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
            _respuesta({"success": True, "result": []}),
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        escritas = cliente.escribir_filas(
            "reporte_diario", COLUMNAS19, [_fila19(i) for i in range(450)])
        self.assertEqual(escritas, 450)
        self.assertEqual(len(transporte.llamadas), 3)
        tamanos = [
            len(json.loads(llamada["cuerpo"])["batch"])
            for llamada in transporte.llamadas
        ]
        self.assertEqual(tamanos, [40, 40, 10])


class TestSql(unittest.TestCase):
    """R1, R7: VALUES vinculados y UPSERT."""

    def test_values_vinculados(self):
        """16. los VALUES van con ? y los valores en params, nunca en el SQL."""
        valor = "robert'); drop table ventas_reales; --"
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        cliente.escribir_filas("ventas_reales", ["slug", "precio_usd"],
                                [{"slug": valor, "precio_usd": 1}])
        sentencia = json.loads(transporte.llamadas[0]["cuerpo"])["batch"][0]
        self.assertIn("?", sentencia["sql"])
        self.assertNotIn(valor, sentencia["sql"])
        self.assertIn(valor, sentencia["params"])

    def test_upsert_con_clave_primaria(self):
        """17. escribir_filas con clave primaria genera ON CONFLICT DO UPDATE (R7)."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        cliente.escribir_filas("corridas", ["id_corrida", "estado"],
                                [{"id_corrida": "x", "estado": "ok"}],
                                clave_primaria=["id_corrida"])
        sql = json.loads(transporte.llamadas[0]["cuerpo"])["batch"][0]["sql"]
        self.assertIn("ON CONFLICT (id_corrida)", sql)
        self.assertIn("DO UPDATE SET", sql)

    def test_insert_plano_sin_clave(self):
        """18. sin clave primaria genera un INSERT plano."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        cliente.escribir_filas("corridas", ["id_corrida"],
                                [{"id_corrida": "x"}], upsert=False)
        sql = json.loads(transporte.llamadas[0]["cuerpo"])["batch"][0]["sql"]
        self.assertNotIn("ON CONFLICT", sql)

    def test_sin_clave_usa_la_de_la_tabla(self):
        """24. sin clave_primaria se usa la PK de la tabla (reporte_diario)."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        cliente.escribir_filas("reporte_diario", COLUMNAS19, [_fila19(0)])
        sql = json.loads(transporte.llamadas[0]["cuerpo"])["batch"][0]["sql"]
        self.assertIn("ON CONFLICT (fecha_reporte)", sql)
        self.assertIn("DO UPDATE SET", sql)

    def test_sin_clave_compuesta_usa_la_del_esquema(self):
        """25. sin clave_primaria se usa la PK compuesta (cambios_precio)."""
        columnas = list(d1.ESQUEMA["cambios_precio"])
        fila = {
            "id_vehiculo": "1",
            "fecha": "2026-12-10",
            "precio_anterior": 1.0,
            "precio_nuevo": 2.0,
            "delta_pct": 100.0,
        }
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        cliente.escribir_filas("cambios_precio", columnas, [fila])
        sql = json.loads(transporte.llamadas[0]["cuerpo"])["batch"][0]["sql"]
        self.assertIn("ON CONFLICT (id_vehiculo, fecha)", sql)
        self.assertIn("DO UPDATE SET", sql)

    def test_sin_clave_y_sin_columna_pk_es_error(self):
        """26. sin la columna de la PK y sin clave -> ValueError, sin peticion."""
        columnas_sin_pk = [c for c in COLUMNAS19 if c != "fecha_reporte"]
        transporte = _Transporte([])
        cliente = _cliente(transporte)
        with self.assertRaises(ValueError):
            cliente.escribir_filas("reporte_diario", columnas_sin_pk,
                                    [_fila19(0)])
        self.assertEqual(transporte.llamadas, [])

    def test_clave_primaria_distinta_del_esquema_es_error(self):
        """27. una clave_primaria que no es la de la tabla -> ValueError, sin peticion."""
        transporte = _Transporte([])
        cliente = _cliente(transporte)
        with self.assertRaises(ValueError) as contexto:
            cliente.escribir_filas("reporte_diario", COLUMNAS19,
                                    [_fila19(0)],
                                    clave_primaria=["id_corrida"])
        self.assertIn("no coincide con la del esquema",
                      str(contexto.exception))
        self.assertEqual(transporte.llamadas, [])


class TestBorradoYEsquema(unittest.TestCase):
    """R7 y R12: borrar por fecha y DDL de las 7 tablas."""

    def test_borrar_por_fecha(self):
        """19. borrar_por_fecha borra con el valor vinculado y devuelve el numero."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": [{
                "results": {"columns": [], "rows": []},
                "meta": {"changes": 4},
            }]}),
        ])
        cliente = _cliente(transporte)
        borradas = cliente.borrar_por_fecha("2026-12-10", ["reporte_diario"])
        self.assertEqual(borradas, 4)
        sentencia = json.loads(transporte.llamadas[0]["cuerpo"])["batch"][0]
        self.assertEqual(sentencia["sql"],
                         "DELETE FROM reporte_diario WHERE fecha_reporte = ?")
        self.assertEqual(sentencia["params"], ["2026-12-10"])

    def test_crear_tablas(self):
        """20. crear_tablas genera el DDL de las 7 tablas con IF NOT EXISTS."""
        transporte = _Transporte([
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        creadas = cliente.crear_tablas()
        self.assertEqual(creadas, 7)
        cuerpo = json.loads(transporte.llamadas[0]["cuerpo"])
        self.assertEqual(len(cuerpo["batch"]), 7)
        for sentencia in cuerpo["batch"]:
            self.assertIn("CREATE TABLE IF NOT EXISTS", sentencia["sql"])


class TestMigracionIdCorridaBase(unittest.TestCase):
    """D-053: migracion idempotente de 18 a 19 columnas."""

    def _columnas(self, n):
        return [{"name": nombre} for nombre in COLUMNAS19[:n]]

    def test_migracion_18_a_19_hace_un_alter(self):
        """Detecta la columna ausente y lanza un solo ALTER TABLE."""
        transporte = _Transporte([
            _respuesta({"success": True,
                        "result": [{"results": self._columnas(18)}]}),
            _respuesta({"success": True, "result": []}),
        ])
        cliente = _cliente(transporte)
        self.assertTrue(cliente.asegurar_columna_id_corrida_base())
        self.assertEqual(len(transporte.llamadas), 2)
        sql = json.loads(transporte.llamadas[1]["cuerpo"])["batch"][0]["sql"]
        self.assertEqual(sql, d1.SQL_ALTER_ID_CORRIDA_BASE)

    def test_segunda_pasada_no_hace_alter(self):
        """Con la columna presente, solo consulta: no vuelve a migrar."""
        transporte = _Transporte([
            _respuesta({"success": True,
                        "result": [{"results": self._columnas(19)}]}),
        ])
        cliente = _cliente(transporte)
        self.assertTrue(cliente.asegurar_columna_id_corrida_base())
        self.assertEqual(len(transporte.llamadas), 1)

    def test_duplicate_column_name_se_tolera(self):
        """Un ALTER concurrente con 'duplicate column name' no falla."""
        transporte = _Transporte([
            _respuesta({"success": True,
                        "result": [{"results": self._columnas(18)}]}),
            _respuesta({"success": False, "result": [],
                        "errors": [{"code": 1,
                                    "message": "duplicate column name: id_corrida_base"}]},
                       status=400),
        ])
        cliente = _cliente(transporte)
        self.assertTrue(cliente.asegurar_columna_id_corrida_base())


class TestTokenYCredenciales(unittest.TestCase):
    """R9 y las credenciales de entorno."""

    def test_token_no_aparece_en_errores(self):
        """21. el token NO aparece en el mensaje de ningun error (R9)."""
        transporte_sql = _Transporte([
            _respuesta({"success": False,
                        "errors": [{"code": 7500, "message": "error de SQL"}],
                        "result": []}),
        ])
        cliente_sql = _cliente(transporte_sql)
        with self.assertRaises(d1.ErrorSQL) as contexto_sql:
            cliente_sql.leer("SELECT 1")
        self.assertNotIn(TOKEN, str(contexto_sql.exception))

        transporte_http = _Transporte([_respuesta(b"denegado", status=401)])
        cliente_http = _cliente(transporte_http)
        with self.assertRaises(d1.ErrorHTTP) as contexto_http:
            cliente_http.leer("SELECT 1")
        self.assertNotIn(TOKEN, str(contexto_http.exception))

    def test_cliente_desde_entorno(self):
        """22. cliente_desde_entorno con las tres variables; sin una -> error."""
        cliente = d1.cliente_desde_entorno({
            "CF_API_TOKEN": TOKEN,
            "CF_D1_DATABASE_ID": BASE,
            "CF_ACCOUNT_ID": CUENTA,
        })
        self.assertIsInstance(cliente, d1.ClienteD1)
        self.assertEqual(cliente.database_id, BASE)

        with self.assertRaises(d1.ErrorCredenciales) as contexto:
            d1.cliente_desde_entorno({
                "CF_API_TOKEN": "VALOR_QUE_NO_DEBE_SALIR",
                "CF_D1_DATABASE_ID": "OTRO_VALOR_QUE_NO_DEBE_SALIR",
            })
        mensaje = str(contexto.exception)
        self.assertIn("CF_ACCOUNT_ID", mensaje)
        self.assertNotIn("VALOR_QUE_NO_DEBE_SALIR", mensaje)
        self.assertNotIn("OTRO_VALOR_QUE_NO_DEBE_SALIR", mensaje)


class TestScript(unittest.TestCase):
    """El modulo se puede ejecutar y devuelve codigo 0."""

    def test_modulo_se_ejecuta(self):
        """23. python src\\almacenamiento\\d1.py devuelve codigo 0."""
        result = subprocess.run(
            [sys.executable, "src/almacenamiento/d1.py"],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).resolve().parents[1]),
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        self.assertIn("D1 OK", result.stdout)


class TestAscii(unittest.TestCase):
    """Los dos ficheros son ASCII puro (D-042)."""

    def test_d1_sin_tildes(self):
        path = Path(__file__).resolve().parents[1] / "src" / "almacenamiento" / "d1.py"
        self.assertFalse(any(b > 127 for b in path.read_bytes()))

    def test_test_sin_tildes(self):
        path = Path(__file__).resolve()
        self.assertFalse(any(b > 127 for b in path.read_bytes()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
