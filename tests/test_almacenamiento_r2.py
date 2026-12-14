# -*- coding: utf-8 -*-
"""Tests del cliente de R2 (pieza 10) - CARRO_DATA_VE.

Sin red, sin credenciales y sin ficheros: el transporte se inyecta.
Cada test declara en su docstring QUE CASO CUBRE. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import json
import subprocess
import sys
import unittest
import urllib.error
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.almacenamiento import r2 as r  # noqa: E402

FECHA = date(2026, 12, 10)
ID_CORRIDA = "corrida-de-prueba"

ACCESO = "AKIDPRUEBA123"
SECRETO = "secreto-de-prueba"
CUENTA = "cuenta-de-prueba"
ENDPOINT = "https://cuenta-de-prueba.r2.cloudflarestorage.com"


class _Transporte:
    """Transporte falso: captura la llamada y devuelve lo que se le pida."""

    def __init__(self, status=200, cabeceras=None, cuerpo=b"", error=None):
        self.status = status
        self.cabeceras = dict(cabeceras or {})
        self.cuerpo = cuerpo
        self.error = error
        self.llamadas = []

    def __call__(self, metodo, url, cabeceras, cuerpo):
        self.llamadas.append({
            "metodo": metodo,
            "url": url,
            "cabeceras": dict(cabeceras),
            "cuerpo": cuerpo,
        })
        if self.error is not None:
            raise self.error
        return r.RespuestaR2(self.status, self.cabeceras, self.cuerpo)


def _cliente(transporte):
    return r.ClienteR2(
        ACCESO, SECRETO, CUENTA, endpoint=ENDPOINT, transportador=transporte
    )


class TestClaves(unittest.TestCase):
    """R1 y R2: claves del crudo y del publico."""

    def test_clave_crudo_catalogo_y_ventas(self):
        """1. clave_crudo del catalogo y de ventas con una fecha fija (D-052)."""
        self.assertEqual(r.clave_crudo("catalogo", FECHA, ID_CORRIDA),
                         "raw/catalogo/2026-12-10/corrida-de-prueba.json")
        self.assertEqual(r.clave_crudo("ventas", FECHA, ID_CORRIDA),
                         "raw/ventas/2026-12-10/corrida-de-prueba.json")

    def test_dos_corridas_del_mismo_dia_dan_claves_distintas(self):
        """1b. Dos corridas del mismo dia dan dos claves distintas (D-052)."""
        self.assertNotEqual(
            r.clave_crudo("catalogo", FECHA, "corrida-a"),
            r.clave_crudo("catalogo", FECHA, "corrida-b"),
        )

    def test_la_clave_nueva_no_cambia_de_bucket(self):
        """1c. La clave con la corrida sigue yendo al bucket privado (D-052)."""
        cliente = _cliente(_Transporte())
        resultado = cliente.subir_crudo("catalogo", FECHA, b'{"data":[]}', "corrida-a")
        self.assertEqual(resultado.bucket, config.R2_BUCKET_RAW)
        self.assertTrue(resultado.clave.startswith("raw/"))

    def test_clave_crudo_origen_invalido(self):
        """2. clave_crudo con origen invalido -> error."""
        with self.assertRaises(ValueError):
            r.clave_crudo("otra_cosa", FECHA, ID_CORRIDA)

    def test_clave_crudo_con_id_vacio_es_error(self):
        """2b. clave_crudo con id de corrida vacio -> error (D-052)."""
        with self.assertRaises(ValueError):
            r.clave_crudo("catalogo", FECHA, "  ")

    def test_clave_publica_three_names(self):
        """3. clave_publica de los tres nombres; nombre invalido -> error."""
        self.assertEqual(r.clave_publica("latest.json"), "publico/latest.json")
        self.assertEqual(r.clave_publica("history.json"), "publico/history.json")
        self.assertEqual(r.clave_publica("health.json"), "publico/health.json")
        with self.assertRaises(ValueError):
            r.clave_publica("otro.json")


class TestHashYSerializacion(unittest.TestCase):
    """R4 y R6: SHA-256 y serializacion determinista."""

    def test_sha256_conocido(self):
        """4. sha256_bytes(b'abc') da el valor conocido."""
        self.assertEqual(
            r.sha256_bytes(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_serializar_json_determinista_y_utf8(self):
        """5. serializar_json: determinista, sin espacios, UTF-8 y rechaza NaN."""
        datos = {"b": 1, "a": [2, 3], "texto": "Jos" + chr(233)}
        primero = r.serializar_json(datos)
        segundo = r.serializar_json(datos)
        self.assertEqual(primero, segundo)
        self.assertNotIn(b" ", primero)
        self.assertNotIn(b", ", primero)
        self.assertNotIn(b"\n", primero)
        self.assertFalse(primero.startswith(b"\xef"))
        # UTF-8: la tilde ocupa dos bytes y se conserva.
        self.assertIn(b"Jos", primero)
        self.assertEqual(json.loads(primero.decode("utf-8"))["texto"],
                         "Jos" + chr(233))
        with self.assertRaises(ValueError):
            r.serializar_json({"x": float("nan")})


class TestFirma(unittest.TestCase):
    """R9: AWS Signature V4 con los dos vectores anclados."""

    def test_vector_a(self):
        """6. La firma da EXACTAMENTE el Authorization del vector A."""
        cabeceras = r.firmar_peticion(
            "GET",
            "https://example.amazonaws.com/",
            {"host": "example.amazonaws.com",
             "x-amz-date": "20150830T123600Z"},
            b"",
            "AKIDEXAMPLE",
            "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY",
            "20150830T123600Z",
            region="us-east-1",
            servicio="service",
        )
        self.assertEqual(
            cabeceras["Authorization"],
            "AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/20150830/us-east-1/service/"
            "aws4_request, SignedHeaders=host;x-amz-date, "
            "Signature=5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31",
        )

    def test_vector_b(self):
        """7. La firma da EXACTAMENTE el Authorization del vector B (PUT R2)."""
        cuerpo = b'{"data":[]}'
        cabeceras = r.firmar_peticion(
            "PUT",
            "https://1234567890abcdef1234567890abcdef.r2.cloudflarestorage.com/"
            "conduce-raw/raw/catalogo/2026-12-10.json",
            {
                "host": "1234567890abcdef1234567890abcdef.r2.cloudflarestorage.com",
                "x-amz-content-sha256": r.sha256_bytes(cuerpo),
                "x-amz-date": "20261210T030000Z",
            },
            cuerpo,
            "AKIAEJEMPLO1234567890",
            "secretoDeEjemploParaLasPruebasNoUsarEnProduccion",
            "20261210T030000Z",
            region="auto",
            servicio="s3",
        )
        self.assertEqual(
            cabeceras["Authorization"],
            "AWS4-HMAC-SHA256 Credential=AKIAEJEMPLO1234567890/20261210/auto/s3/"
            "aws4_request, SignedHeaders=host;x-amz-content-sha256;x-amz-date, "
            "Signature=ce6c421e0ca2d6231280725406df2639db19b223952e51065c641316dd7b9528",
        )


class TestSubida(unittest.TestCase):
    """R1, R5, R9 y R10: subir bytes con PUT y firma."""

    def test_subir_bytes_put_y_firma(self):
        """8. subir_bytes usa PUT, URL estilo ruta, firma correcta y cuerpo exacto."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        cuerpo = b'{"data":[]}'
        resultado = cliente.subir_bytes(
            "raw/catalogo/2026-12-10.json", cuerpo, "application/json"
        )
        self.assertEqual(len(transporte.llamadas), 1)
        llamada = transporte.llamadas[0]
        self.assertEqual(llamada["metodo"], "PUT")
        self.assertEqual(
            llamada["url"],
            ENDPOINT + "/conduce-raw/raw/catalogo/2026-12-10.json",
        )
        self.assertEqual(llamada["cuerpo"], cuerpo)
        cabeceras = llamada["cabeceras"]
        self.assertEqual(cabeceras["x-amz-content-sha256"], r.sha256_bytes(cuerpo))
        amz_date = cabeceras["x-amz-date"]
        esperado = r.firmar_peticion(
            "PUT",
            llamada["url"],
            {"x-amz-content-sha256": r.sha256_bytes(cuerpo),
             "x-amz-date": amz_date},
            cuerpo,
            ACCESO,
            SECRETO,
            amz_date,
            region="auto",
            servicio="s3",
        )
        self.assertEqual(cabeceras["Authorization"], esperado["Authorization"])
        self.assertEqual(resultado.status, 200)

    def test_resultado_subida_sha_y_etag(self):
        """9. ResultadoSubida lleva el sha256 del contenido y el etag sin comillas."""
        transporte = _Transporte(cabeceras={"etag": '"abc123"'})
        cliente = _cliente(transporte)
        cuerpo = b"contenido-de-prueba"
        resultado = cliente.subir_bytes(
            "raw/ventas/2026-12-10/corrida-de-prueba.json", cuerpo, "application/json"
        )
        self.assertEqual(resultado.sha256, r.sha256_bytes(cuerpo))
        self.assertEqual(resultado.etag, "abc123")
        self.assertEqual(resultado.bytes_subidos, len(cuerpo))
        self.assertEqual(resultado.clave, "raw/ventas/2026-12-10/corrida-de-prueba.json")
        self.assertEqual(resultado.bucket, config.R2_BUCKET_RAW)

    def test_subir_crudo_bucket_privado(self):
        """10. subir_crudo sube a conduce-raw con raw/<origen>/<fecha>/<corrida>.json."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        resultado = cliente.subir_crudo("catalogo", FECHA, b'{"data":[]}', ID_CORRIDA)
        self.assertEqual(resultado.bucket, config.R2_BUCKET_RAW)
        self.assertEqual(
            transporte.llamadas[0]["url"],
            ENDPOINT + "/conduce-raw/raw/catalogo/2026-12-10/corrida-de-prueba.json",
        )

    def test_publicar_bucket_publico(self):
        """11. publicar sube a conduce-publico con publico/<nombre>.json."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        resultado = cliente.publicar("latest.json", {"a": 1})
        self.assertEqual(resultado.bucket, config.R2_BUCKET_PUBLICO)
        self.assertEqual(
            transporte.llamadas[0]["url"],
            ENDPOINT + "/conduce-publico/publico/latest.json",
        )


class TestPublicarLote(unittest.TestCase):
    """R7: serializa los tres antes de subir y respeta el orden."""

    def test_orden_latest_history_health(self):
        """12. publicar_lote sube los tres en el orden latest, history, health."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        cliente.publicar_lote({
            "health.json": {"estado": "ok"},
            "latest.json": {"a": 1},
            "history.json": {"b": 2},
        })
        urls = [llamada["url"] for llamada in transporte.llamadas]
        self.assertEqual(len(urls), 3)
        self.assertTrue(urls[0].endswith("/publico/latest.json"))
        self.assertTrue(urls[1].endswith("/publico/history.json"))
        self.assertTrue(urls[2].endswith("/publico/health.json"))

    def test_nombre_invalido_no_sube_nada(self):
        """13. publicar_lote con un nombre que no es de los tres -> error, nada."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        with self.assertRaises(r.ErrorR2):
            cliente.publicar_lote({
                "latest.json": {},
                "history.json": {},
                "health.json": {},
                "otro.json": {},
            })
        self.assertEqual(transporte.llamadas, [])

    def test_falta_un_nombre_no_sube_nada(self):
        """13b. publicar_lote con un nombre de menos -> error, nada."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        with self.assertRaises(r.ErrorR2):
            cliente.publicar_lote({"latest.json": {}, "history.json": {}})
        self.assertEqual(transporte.llamadas, [])

    def test_payload_nan_no_sube_nada(self):
        """14. Si un payload falla al serializar, publicar_lote no sube ninguno."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        with self.assertRaises(r.ErrorR2):
            cliente.publicar_lote({
                "latest.json": {"x": float("nan")},
                "history.json": {},
                "health.json": {},
            })
        self.assertEqual(transporte.llamadas, [])


class TestBucketPublico(unittest.TestCase):
    """R2: en conduce-publico solo pueden vivir los tres JSON."""

    def test_clave_publica_no_admitida_en_el_bucket_publico(self):
        """18. subir_bytes con una clave publica que no es de los tres -> error."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        with self.assertRaises(r.ErrorR2):
            cliente.subir_bytes("publico/otro.json", b"{}", "application/json")
        self.assertEqual(transporte.llamadas, [])

    def test_las_tres_claves_publicas_si_pasan(self):
        """18b. Las tres claves publicas del contrato si se pueden subir."""
        transporte = _Transporte()
        cliente = _cliente(transporte)
        for nombre in ("latest.json", "history.json", "health.json"):
            cliente.subir_bytes("publico/" + nombre, b"{}", "application/json")
        self.assertEqual(len(transporte.llamadas), 3)


class TestErrorClave(unittest.TestCase):
    """El error de clave invalida es a la vez ErrorR2 y ValueError."""

    def test_error_clave_es_error_r2_y_value_error(self):
        """19. clave_crudo con origen invalido -> error capturable como ErrorR2."""
        with self.assertRaises(r.ErrorR2):
            r.clave_crudo("otra_cosa", FECHA, ID_CORRIDA)
        with self.assertRaises(ValueError):
            r.clave_crudo("otra_cosa", FECHA, ID_CORRIDA)
        with self.assertRaises(r.ErrorR2):
            r.clave_publica("otro.json")


class TestFalloParcial(unittest.TestCase):
    """R8: si un PUT falla a mitad, el error dice que claves quedaron escritas."""

    def test_el_error_dice_que_claves_quedaron(self):
        """20. Fallo en el segundo PUT: el error nombra latest.json como escrita."""
        class _FallaEnElSegundo(_Transporte):
            def __call__(self, metodo, url, cabeceras, cuerpo):
                self.llamadas.append({
                    "metodo": metodo, "url": url,
                    "cabeceras": dict(cabeceras), "cuerpo": cuerpo,
                })
                if len(self.llamadas) >= 2:
                    return r.RespuestaR2(500, {}, b"fallo del servidor")
                return r.RespuestaR2(200, {}, b"")

        transporte = _FallaEnElSegundo()
        cliente = _cliente(transporte)
        with self.assertRaises(r.ErrorHTTP) as contexto:
            cliente.publicar_lote({
                "latest.json": {"a": 1},
                "history.json": {"b": 2},
                "health.json": {"c": 3},
            })
        mensaje = str(contexto.exception)
        self.assertIn("latest.json", mensaje)
        self.assertIn("history.json", mensaje)
        # Lo que se escribio ANTES del fallo no se borra.
        self.assertEqual(len(transporte.llamadas), 2)


class TestErrores(unittest.TestCase):
    """R10: 403 -> ErrorHTTP; fallo de red -> ErrorRed."""

    def test_403_es_error_http(self):
        """15a. Un status 403 produce ErrorHTTP."""
        transporte = _Transporte(status=403, cuerpo=b"SignatureDoesNotMatch")
        cliente = _cliente(transporte)
        with self.assertRaises(r.ErrorHTTP) as contexto:
            cliente.subir_crudo("catalogo", FECHA, b"x", ID_CORRIDA)
        self.assertIn("403", str(contexto.exception))

    def test_fallo_de_red_es_error_red(self):
        """15b. Un URLError produce ErrorRed."""
        transporte = _Transporte(error=urllib.error.URLError("sin red"))
        cliente = _cliente(transporte)
        with self.assertRaises(r.ErrorRed):
            cliente.subir_crudo("catalogo", FECHA, b"x", ID_CORRIDA)


class TestCredenciales(unittest.TestCase):
    """El cliente se construye desde el entorno."""

    def test_tres_variables(self):
        """16a. Con las tres variables se construye el ClienteR2."""
        cliente = r.cliente_desde_entorno({
            "R2_ACCESS_KEY_ID": ACCESO,
            "R2_SECRET_ACCESS_KEY": SECRETO,
            "CF_ACCOUNT_ID": CUENTA,
        })
        self.assertIsInstance(cliente, r.ClienteR2)
        self.assertEqual(cliente.account_id, CUENTA)

    def test_falta_una_nombra_sin_valor(self):
        """16b. Sin una variable -> ErrorCredenciales nombra la variable, no el valor."""
        with self.assertRaises(r.ErrorCredenciales) as contexto:
            r.cliente_desde_entorno({
                "R2_ACCESS_KEY_ID": "VALOR_QUE_NO_DEBE_SALIR",
                "R2_SECRET_ACCESS_KEY": "OTRO_VALOR_QUE_NO_DEBE_SALIR",
            })
        mensaje = str(contexto.exception)
        self.assertIn("CF_ACCOUNT_ID", mensaje)
        self.assertNotIn("VALOR_QUE_NO_DEBE_SALIR", mensaje)
        self.assertNotIn("OTRO_VALOR_QUE_NO_DEBE_SALIR", mensaje)


class TestScript(unittest.TestCase):
    """El modulo se puede ejecutar y devuelve codigo 0."""

    def test_modulo_se_ejecuta(self):
        """17. python src\\almacenamiento\\r2.py devuelve codigo 0."""
        result = subprocess.run(
            [sys.executable, "src/almacenamiento/r2.py"],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).resolve().parents[1]),
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        self.assertIn("R2 OK", result.stdout)


class TestAscii(unittest.TestCase):
    """Los dos ficheros son ASCII puro (D-042)."""

    def test_r2_sin_tildes(self):
        path = Path(__file__).resolve().parents[1] / "src" / "almacenamiento" / "r2.py"
        self.assertFalse(any(b > 127 for b in path.read_bytes()))

    def test_test_sin_tildes(self):
        path = Path(__file__).resolve()
        self.assertFalse(any(b > 127 for b in path.read_bytes()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
