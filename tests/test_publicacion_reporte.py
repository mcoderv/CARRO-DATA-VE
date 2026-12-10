# -*- coding: utf-8 -*-
"""Tests del reporte publico (pieza 12) - CARRO_DATA_VE.

Sin red, sin disco, sin credenciales y sin reloj real: todo entra por
argumentos. Cada test declara en su docstring QUE CASO CUBRE. Corre desde
la raiz:

    python -m unittest discover -s tests -v
"""

import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.publicacion import reporte  # noqa: E402

GENERADO = "2026-12-10T06:30:00Z"


def _mercado(**cambios):
    """Bloque mercado valido de 8 campos."""
    base = {
        "total_vehiculos": 100,
        "sin_errores": 95,
        "con_errores": 5,
        "con_advertencias": 20,
        "mediana_pedido_usd": 24500,
        "mediana_cierre_usd": 15900,
        "ventas_reales_total": 470,
        "base_mediana": 80,
    }
    base.update(cambios)
    return base


def _modelo(**cambios):
    """Fila valida de modelos (8 campos)."""
    base = {
        "marca": "Toyota",
        "modelo": "Corolla",
        "activos": 10,
        "nuevos": 1,
        "desaparecidos": 2,
        "desaparecidos_vendidos": 1,
        "desaparecidos_retirados": 1,
        "mediana_pedido_usd": 18500,
    }
    base.update(cambios)
    return base


def _movimiento(**cambios):
    """Bloque movimiento valido de 4 campos."""
    base = {
        "nuevos": 3,
        "desaparecidos": 2,
        "desaparecidos_vendidos": 1,
        "desaparecidos_retirados": 1,
    }
    base.update(cambios)
    return base


def _cambios(**campos):
    """Bloque cambios_precio valido de 3 campos."""
    base = {"total": 3, "bajadas": 2, "subidas": 1}
    base.update(campos)
    return base


def _fila(fecha, **cambios):
    """Fila valida de D1 reporte_diario (13 campos + fecha)."""
    base = {
        "fecha_reporte": fecha,
        "total_vehiculos": 10,
        "sin_errores": 9,
        "con_errores": 1,
        "con_advertencias": 2,
        "mediana_pedido_usd": 10000,
        "mediana_cierre_usd": 9000,
        "nuevos": 1,
        "desaparecidos": 1,
        "desaparecidos_vendidos": 1,
        "desaparecidos_retirados": 0,
        "cambios_bajadas": 1,
        "cambios_subidas": 0,
        "generado_utc": GENERADO,
    }
    base.update(cambios)
    return base


def _modelo_fila(fecha, **cambios):
    """Fila valida de D1 metricas_modelo."""
    base = {
        "fecha_reporte": fecha,
        "marca": "Toyota",
        "modelo": "Corolla",
        "activos": 10,
        "nuevos": 1,
        "desaparecidos": 2,
        "desaparecidos_vendidos": 1,
        "desaparecidos_retirados": 1,
        "mediana_pedido_usd": 18500,
    }
    base.update(cambios)
    return base


class _Metricas:
    """Objeto minimo con la interfaz que usa armar_latest."""

    def __init__(self, fecha="2026-12-10", mercado=None, calidad=None,
                 rango=None):
        self.fecha_reporte = fecha
        self._mercado = _mercado() if mercado is None else mercado
        self._calidad = [] if calidad is None else calidad
        self.rango_mediana = (
            rango if rango is not None
            else {"min_usd": config.PRECIO_MIN, "max_usd": config.PRECIO_MAX}
        )

    def mercado(self):
        return dict(self._mercado)

    def calidad(self):
        return [dict(entrada) for entrada in self._calidad]


class _Presencia:
    """Objeto minimo con la interfaz que usa armar_latest."""

    def __init__(self, movimiento="defecto", modelos=None):
        if movimiento == "defecto":
            movimiento = _movimiento()
        self._movimiento = movimiento
        self._modelos = [_modelo()] if modelos is None else modelos

    def bloque_movimiento(self):
        if self._movimiento is None:
            return None
        return dict(self._movimiento)

    def bloque_modelos(self):
        return [dict(fila) for fila in self._modelos]


def _armar(metricas=None, presencia=None, cambios=None,
           fecha_comparacion="2026-12-09"):
    return reporte.armar_latest(
        metricas if metricas is not None else _Metricas(),
        presencia if presencia is not None else _Presencia(),
        cambios if cambios is not None else _cambios(),
        fecha_comparacion,
        GENERADO,
    )


class TestLatest(unittest.TestCase):
    """Los 6 bloques de latest.json."""

    def test_seis_bloques_y_57_campos(self):
        """1. latest sale con los 6 bloques y el contrato tiene 57 campos."""
        latest = _armar(metricas=_Metricas(calidad=[
            {"codigo": "R10", "nivel": "advertencia",
             "vehiculos_afectados": 2, "ejemplos": []},
        ]))
        self.assertEqual(set(latest), set(reporte.BLOQUES_LATEST))
        self.assertEqual(reporte.TOTAL_CAMPOS_CONTRATO, 57)
        total = (
            len(reporte.CAMPOS_META_LATEST)
            + len(reporte.CAMPOS_MERCADO)
            + len(reporte.CAMPOS_MOVIMIENTO)
            + len(reporte.CAMPOS_CAMBIOS)
            + len(reporte.CAMPOS_MODELO)
            + len(reporte.CAMPOS_CALIDAD)
            + len(reporte.CAMPOS_META_HISTORY)
            + len(reporte.CAMPOS_SERIE)
            + len(reporte.CAMPOS_HEALTH)
        )
        self.assertEqual(total, 57)

    def test_mercado_tal_cual(self):
        """2. mercado sale tal cual de las metricas, sin recalcular."""
        mercado = _mercado(mediana_pedido_usd=24500, base_mediana=80)
        latest = _armar(metricas=_Metricas(mercado=mercado))
        self.assertEqual(latest["mercado"], mercado)

    def test_calidad_ordenada_y_solo_activadas(self):
        """3. calidad sale ordenada por codigo y solo con las activadas."""
        metricas = _Metricas(calidad=[
            {"codigo": "R10", "nivel": "advertencia",
             "vehiculos_afectados": 2, "ejemplos": []},
            {"codigo": "R03", "nivel": "error",
             "vehiculos_afectados": 1, "ejemplos": []},
        ])
        latest = _armar(metricas=metricas)
        codigos = [entrada["codigo"] for entrada in latest["calidad"]]
        self.assertEqual(codigos, ["R03", "R10"])

    def test_codigo_regla_a_codigo(self):
        """4. el mapeo codigo_regla -> codigo funciona."""
        metricas = _Metricas(calidad=[
            {"codigo_regla": "R03", "nivel": "error",
             "vehiculos_afectados": 1, "ejemplos": []},
        ])
        latest = _armar(metricas=metricas)
        entrada = latest["calidad"][0]
        self.assertEqual(entrada["codigo"], "R03")
        self.assertNotIn("codigo_regla", entrada)

    def test_primer_dia_movimiento_null(self):
        """5. Primer dia: movimiento null y fecha_comparacion null."""
        latest = reporte.armar_latest(
            _Metricas(), _Presencia(), _cambios(), None, GENERADO)
        self.assertIsNone(latest["movimiento"])
        self.assertIsNone(latest["meta"]["fecha_comparacion"])

    def test_con_ayer_movimiento_completo(self):
        """6. Con ayer: movimiento trae los 4 campos."""
        latest = _armar(fecha_comparacion="2026-12-09")
        self.assertIsNotNone(latest["movimiento"])
        self.assertEqual(set(latest["movimiento"]),
                         set(reporte.CAMPOS_MOVIMIENTO))

    def test_primer_dia_modelos_a_cero(self):
        """7. Primer dia: los 4 campos de movimiento de modelos van en 0."""
        presencia = _Presencia(modelos=[_modelo(
            nuevos=9, desaparecidos=9,
            desaparecidos_vendidos=5, desaparecidos_retirados=4)])
        latest = reporte.armar_latest(
            _Metricas(), presencia, _cambios(), None, GENERADO)
        for campo in reporte.CAMPOS_MOVIMIENTO:
            self.assertEqual(latest["modelos"][0][campo], 0)

    def test_sin_modelos(self):
        """15. Sin modelos vigilados: modelos es []."""
        latest = _armar(presencia=_Presencia(modelos=[]))
        self.assertEqual(latest["modelos"], [])

    def test_sin_reglas(self):
        """16. Sin reglas activadas: calidad es []."""
        latest = _armar(metricas=_Metricas(calidad=[]))
        self.assertEqual(latest["calidad"], [])

    def test_numeros_sin_decimales(self):
        """14. Los numeros salen sin decimales innecesarios."""
        latest = _armar(metricas=_Metricas(
            mercado=_mercado(mediana_pedido_usd=24500.0)))
        self.assertEqual(latest["mercado"]["mediana_pedido_usd"], 24500)
        self.assertIsInstance(latest["mercado"]["mediana_pedido_usd"], int)


class TestOrdenModelos(unittest.TestCase):
    """El orden de modelos es el de config.py en latest y en la serie."""

    def test_series_orden_config(self):
        """La serie publica Corolla antes que 4Runner aunque lleguen al reves."""
        filas = [
            _modelo_fila("2026-12-09", modelo="4Runner"),
            _modelo_fila("2026-12-09", modelo="Corolla"),
        ]
        history = reporte.armar_history(
            [_fila("2026-12-09")], filas, generado_utc=GENERADO)
        pares = [(m["marca"], m["modelo"])
                 for m in history["serie"][0]["modelos"]]
        self.assertEqual(pares, [("Toyota", "Corolla"),
                                 ("Toyota", "4Runner")])

    def test_mismo_orden_en_latest_y_serie(self):
        """latest y la serie publican los modelos en el mismo orden."""
        presencia = _Presencia(modelos=[
            _modelo(modelo="4Runner"),
            _modelo(modelo="Corolla"),
        ])
        latest = _armar(presencia=presencia)
        filas = [
            _modelo_fila("2026-12-09", modelo="4Runner"),
            _modelo_fila("2026-12-09", modelo="Corolla"),
        ]
        history = reporte.armar_history(
            [_fila("2026-12-09")], filas, generado_utc=GENERADO)
        pares_latest = [(m["marca"], m["modelo"])
                        for m in latest["modelos"]]
        pares_historia = [(m["marca"], m["modelo"])
                          for m in history["serie"][0]["modelos"]]
        self.assertEqual(pares_latest, pares_historia)
        self.assertEqual(pares_latest, [("Toyota", "Corolla"),
                                        ("Toyota", "4Runner")])

    def test_modelo_desconocido_al_final(self):
        """Un modelo que no esta en config sale al final, sin perderlo."""
        presencia = _Presencia(modelos=[
            _modelo(marca="Otra", modelo="Rara"),
            _modelo(modelo="4Runner"),
            _modelo(modelo="Corolla"),
        ])
        latest = _armar(presencia=presencia)
        pares = [(m["marca"], m["modelo"]) for m in latest["modelos"]]
        self.assertEqual(pares, [("Toyota", "Corolla"),
                                 ("Toyota", "4Runner"),
                                 ("Otra", "Rara")])
        self.assertEqual(len(latest["modelos"]), 3)


class TestHistory(unittest.TestCase):
    """La serie historica de history.json."""

    def test_dos_dias_orden_ascendente(self):
        """8. Historial de 2 dias: orden ascendente y meta.dias = 2."""
        history = reporte.armar_history(
            [_fila("2026-12-10"), _fila("2026-12-09")], [],
            generado_utc=GENERADO)
        self.assertEqual([fila["fecha"] for fila in history["serie"]],
                         ["2026-12-09", "2026-12-10"])
        self.assertEqual(history["meta"]["dias"], 2)

    def test_fecha_repetida_no_duplica(self):
        """9. La misma fecha dos veces en las filas no duplica la serie."""
        filas = [
            _fila("2026-12-09"),
            _fila("2026-12-09"),
            _fila("2026-12-10"),
        ]
        history = reporte.armar_history(filas, [], generado_utc=GENERADO)
        fechas = [fila["fecha"] for fila in history["serie"]]
        self.assertEqual(len(fechas), 2)
        self.assertEqual(len(set(fechas)), 2)

    def test_cambios_bajadas_y_subidas(self):
        """10. La serie usa cambios_bajadas y cambios_subidas."""
        history = reporte.armar_history(
            [_fila("2026-12-09", cambios_bajadas=4, cambios_subidas=2)],
            [], generado_utc=GENERADO)
        fila = history["serie"][0]
        self.assertEqual(fila["cambios_bajadas"], 4)
        self.assertEqual(fila["cambios_subidas"], 2)
        self.assertNotIn("total", fila)
        self.assertNotIn("bajadas", fila)
        self.assertNotIn("subidas", fila)

    def test_agrupa_modelos_por_fecha(self):
        """La serie agrupa las filas de metricas_modelo por su fecha."""
        history = reporte.armar_history(
            [_fila("2026-12-09"), _fila("2026-12-10")],
            [_modelo_fila("2026-12-09"),
             _modelo_fila("2026-12-10", modelo="4Runner")],
            generado_utc=GENERADO)
        self.assertEqual(history["serie"][0]["modelos"][0]["modelo"],
                         "Corolla")
        self.assertEqual(history["serie"][1]["modelos"][0]["modelo"],
                         "4Runner")

    def test_numeros_sin_decimales(self):
        """14b. La serie publica 24500, no 24500.0."""
        history = reporte.armar_history(
            [_fila("2026-12-09", mediana_pedido_usd=24500.0)],
            [], generado_utc=GENERADO)
        valor = history["serie"][0]["mediana_pedido_usd"]
        self.assertEqual(valor, 24500)
        self.assertIsInstance(valor, int)

    def test_sin_generado_utc_es_error(self):
        """Fallo 2: history sin filas y sin generado_utc -> ErrorContrato."""
        with self.assertRaises(reporte.ErrorContrato) as contexto:
            reporte.armar_history([], [])
        self.assertIn("generado_utc", str(contexto.exception))


class TestHealth(unittest.TestCase):
    """health.json."""

    def test_health_ok(self):
        """11. health ok: estado 'ok' y mensaje_error null."""
        health = reporte.armar_health(
            "ok", "2026-12-10", GENERADO, GENERADO, None)
        self.assertEqual(health["estado"], "ok")
        self.assertIsNone(health["mensaje_error"])
        self.assertEqual(health["version_pipeline"],
                         config.VERSION_PIPELINE)

    def test_health_fallo(self):
        """12. health fallo: estado 'fallo' y mensaje_error con el texto."""
        health = reporte.armar_health(
            "fallo", "2026-12-09", GENERADO, GENERADO,
            "TimeoutError: sin respuesta")
        self.assertEqual(health["estado"], "fallo")
        self.assertIn("TimeoutError", health["mensaje_error"])


class TestValidacion(unittest.TestCase):
    """Las invariantes del contrato."""

    def test_invariante_rota(self):
        """13. total != sin_errores + con_errores produce un error claro."""
        with self.assertRaises(reporte.ErrorContrato) as contexto:
            _armar(metricas=_Metricas(
                mercado=_mercado(total_vehiculos=999)))
        self.assertIn("total_vehiculos", str(contexto.exception))

    def test_health_fallo_sin_mensaje(self):
        """Un fallo sin mensaje_error es un error claro."""
        with self.assertRaises(reporte.ErrorContrato):
            reporte.armar_health("fallo", None, None, GENERADO, None)

    def test_valida_health_con_claves_de_mas(self):
        """validar_health rechaza una clave que no es del contrato."""
        with self.assertRaises(reporte.ErrorContrato):
            reporte.validar_health({"estado": "ok"})

    def test_fecha_reporte_invalida(self):
        """Fallo 3: una fecha_reporte que no es AAAA-MM-DD -> ErrorContrato."""
        with self.assertRaises(reporte.ErrorContrato):
            _armar(metricas=_Metricas(fecha="10/12/2026"))

    def test_generado_utc_sin_z(self):
        """Fallo 3: un generado_utc que no termina en Z -> ErrorContrato."""
        with self.assertRaises(reporte.ErrorContrato):
            reporte.armar_latest(
                _Metricas(), _Presencia(), _cambios(), "2026-12-09",
                "2026-12-10T06:30:00")

    def test_fecha_serie_invalida(self):
        """Fallo 3: una fecha de la serie que no es AAAA-MM-DD -> ErrorContrato."""
        with self.assertRaises(reporte.ErrorContrato):
            reporte.armar_history(
                [_fila("10/12/2026")], [], generado_utc=GENERADO)

    def test_calidad_nivel_invalido(self):
        """Fallo 4: un nivel de calidad que no es error/advertencia -> error."""
        metricas = _Metricas(calidad=[
            {"codigo": "R10", "nivel": "WARNING",
             "vehiculos_afectados": 1, "ejemplos": []},
        ])
        with self.assertRaises(reporte.ErrorContrato):
            _armar(metricas=metricas)

    def test_calidad_codigo_invalido(self):
        """Fallo 4: un codigo de calidad vacio o nulo -> ErrorContrato."""
        for codigo in (None, ""):
            metricas = _Metricas(calidad=[
                {"codigo": codigo, "nivel": "error",
                 "vehiculos_afectados": 1, "ejemplos": []},
            ])
            with self.assertRaises(reporte.ErrorContrato):
                _armar(metricas=metricas)

    def test_numero_con_coma_no_se_malinterpreta(self):
        """Recomendado: '19.500,50' no se convierte a 19.5."""
        valor = reporte._numero_publicable("19.500,50")
        self.assertNotEqual(valor, 19.5)
        self.assertEqual(valor, "19.500,50")

    def test_health_instante_invalido(self):
        """Fallo 3: un instante de health sin Z -> ErrorContrato."""
        with self.assertRaises(reporte.ErrorContrato):
            reporte.armar_health(
                "ok", "2026-12-10", "no-es-un-instante", GENERADO, None)

    def test_health_fecha_invalida(self):
        """Fallo 3: una fecha de health que no es AAAA-MM-DD -> ErrorContrato."""
        with self.assertRaises(reporte.ErrorContrato):
            reporte.armar_health(
                "ok", "10/12/2026", GENERADO, GENERADO, None)


class TestPureza(unittest.TestCase):
    """El modulo no toca red, disco ni el reloj real."""

    def test_sin_red_ni_disco(self):
        """17. No hay red, disco ni hora real: el tiempo se inyecta."""
        codigo = Path(reporte.__file__).read_text(encoding="utf-8")
        prohibidos = (
            "urllib", "requests", "boto3", "socket",
            "import time", "import datetime", "from datetime", "open(",
        )
        for token in prohibidos:
            self.assertNotIn(token, codigo)

    def test_el_instante_se_inyecta(self):
        """El generado_utc es exactamente el que se pasa."""
        latest = _armar()
        self.assertEqual(latest["meta"]["generado_utc"], GENERADO)


class TestIntegracion(unittest.TestCase):
    """Compatibilidad con los objetos reales de las piezas 7, 8 y 9."""

    def test_con_modulos_reales(self):
        from src.calidad import reglas as R
        from src.metricas import cambios_precio, diarias, presencia

        vehiculos = [dict(R.VEHICULO_OK, id="1", slug="a-1", price="18500")]
        metricas = diarias.calcular(vehiculos, fecha=date(2026, 12, 10))
        presencia_obj = presencia.calcular(
            vehiculos, None, (), fecha=date(2026, 12, 10))
        cambios = cambios_precio.calcular(
            vehiculos, {}, {}, fecha=date(2026, 12, 10)
        ).bloque_cambios_precio()
        latest = reporte.armar_latest(
            metricas, presencia_obj, cambios, None, GENERADO)
        self.assertEqual(latest["meta"]["fecha_reporte"], "2026-12-10")
        self.assertIsNone(latest["movimiento"])
        self.assertEqual(latest["cambios_precio"],
                         {"total": 0, "bajadas": 0, "subidas": 0})


class TestScript(unittest.TestCase):
    """El modulo se ejecuta solo."""

    def test_modulo_se_ejecuta(self):
        """18. python src\\publicacion\\reporte.py devuelve codigo 0."""
        resultado = subprocess.run(
            [sys.executable, "src/publicacion/reporte.py"],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).resolve().parents[1]),
        )
        self.assertEqual(resultado.returncode, 0,
                         f"stderr: {resultado.stderr}")
        self.assertIn("REPORTE OK", resultado.stdout)


class TestAscii(unittest.TestCase):
    """Los dos ficheros son ASCII puro (D-042)."""

    def test_reporte_sin_tildes(self):
        ruta = (Path(__file__).resolve().parents[1]
                / "src" / "publicacion" / "reporte.py")
        self.assertFalse(any(byte > 127 for byte in ruta.read_bytes()))

    def test_test_sin_tildes(self):
        ruta = Path(__file__).resolve()
        self.assertFalse(any(byte > 127 for byte in ruta.read_bytes()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
