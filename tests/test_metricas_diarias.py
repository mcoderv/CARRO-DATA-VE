# -*- coding: utf-8 -*-
"""Tests de las metricas diarias (pieza 7) - CARRO_DATA_VE.

Cada test declara en su docstring QUE CASO CUBRE. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.calidad import reglas as r  # noqa: E402
from src.metricas import diarias as m  # noqa: E402

FECHA = date(2026, 12, 8)


def _vehiculo(**campos):
    """Vehiculo de prueba con precio propio, para no disparar R12."""
    base = dict(r.VEHICULO_OK, id="1", slug="test-1", price="18500")
    base.update(campos)
    return base


class TestConteos(unittest.TestCase):
    """Los cuatro conteos del bloque `mercado`."""

    def test_lote_vacio_da_ceros(self):
        """Sin vehiculos: todos los conteos a 0 y las medianas a null."""
        metricas = m.calcular([], fecha=FECHA)
        self.assertEqual(metricas.total_vehiculos, 0)
        self.assertEqual(metricas.sin_errores, 0)
        self.assertEqual(metricas.con_errores, 0)
        self.assertEqual(metricas.con_advertencias, 0)
        self.assertEqual(metricas.ventas_reales_total, 0)
        self.assertIsNone(metricas.mediana_pedido_usd)
        self.assertIsNone(metricas.mediana_cierre_usd)
        self.assertEqual(metricas.reglas, ())

    def test_invariante_del_contrato(self):
        """total = sin_errores + con_errores, siempre."""
        metricas = m.calcular([
            _vehiculo(id="1", slug="a-1", price="18500"),
            _vehiculo(id="2", slug="a-2", price="20000", model=""),
            _vehiculo(id="3", slug="a-3", price="21000", version="-"),
        ], fecha=FECHA)
        self.assertEqual(metricas.total_vehiculos, 3)
        self.assertEqual(metricas.sin_errores + metricas.con_errores,
                         metricas.total_vehiculos)

    def test_error_prevalece_sobre_advertencia(self):
        """Un vehiculo con ERROR y ADVERTENCIA cuenta como error:
        con_advertencias es subconjunto de sin_errores."""
        metricas = m.calcular([
            _vehiculo(id="1", slug="a-1", price="18500", model="", version="-"),
        ], fecha=FECHA)
        self.assertEqual(metricas.con_errores, 1)
        self.assertEqual(metricas.con_advertencias, 0)
        self.assertEqual(metricas.sin_errores, 0)

    def test_id_duplicado_cuenta_una_vez(self):
        """Un id repetido cuenta una vez en el total (criterio de R02)."""
        metricas = m.calcular([
            _vehiculo(id="7", slug="a-7", price="18500"),
            _vehiculo(id="7", slug="a-7", price="18500"),
        ], fecha=FECHA)
        self.assertEqual(metricas.total_vehiculos, 1)
        self.assertEqual(metricas.con_errores, 1)

    def test_tres_errores_cuentan_una_vez(self):
        """CRITERIO DE ACEPTACION: un vehiculo con tres errores cuenta una vez."""
        metricas = m.calcular([
            _vehiculo(id="1", slug="", price="18500", model="", image="foto.jpg"),
        ], fecha=FECHA)
        self.assertEqual(metricas.con_errores, 1)
        self.assertEqual(metricas.total_vehiculos, 1)


class TestMedianas(unittest.TestCase):
    """Las dos medianas del reporte."""

    def test_mediana_de_pedido_dentro_del_rango(self):
        """La mediana sale de los precios dentro del rango de config."""
        metricas = m.calcular([
            _vehiculo(id="1", slug="a-1", price="10000"),
            _vehiculo(id="2", slug="a-2", price="20000"),
            _vehiculo(id="3", slug="a-3", price="30000"),
        ], fecha=FECHA)
        self.assertEqual(metricas.mediana_pedido_usd, 20000)

    def test_r10_queda_fuera_de_la_mediana(self):
        """El alquiler de $100 (R10) no entra en la mediana de pedido."""
        metricas = m.calcular([
            _vehiculo(id="1", slug="a-1", price="100"),
            _vehiculo(id="2", slug="a-2", price="20000"),
        ], fecha=FECHA)
        self.assertEqual(metricas.mediana_pedido_usd, 20000)

    def test_mediana_nula_sin_precios_validos(self):
        """Sin precios validos, la mediana es null (la web muestra -)."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1", price="100")],
                               fecha=FECHA)
        self.assertIsNone(metricas.mediana_pedido_usd)

    def test_mediana_de_cierre_del_feed_de_ventas(self):
        """La mediana de cierre sale del feed de ventas, no del catalogo."""
        metricas = m.calcular(
            [_vehiculo(id="1", slug="a-1", price="18500")],
            ventas=[{"slug": "v-1", "price": "15000", "sold_date": "2026-12-01"},
                    {"slug": "v-2", "price": "17000", "sold_date": "2026-12-02"}],
            fecha=FECHA)
        self.assertEqual(metricas.mediana_cierre_usd, 16000)
        self.assertEqual(metricas.ventas_reales_total, 2)

    def test_mediana_de_cierre_nula_sin_ventas(self):
        """Sin feed de ventas, la mediana de cierre es null."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1")], fecha=FECHA)
        self.assertIsNone(metricas.mediana_cierre_usd)
        self.assertEqual(metricas.ventas_reales_total, 0)

    def test_base_mediana_cuenta_la_muestra(self):
        """base_mediana es cuantos vehiculos entran en la mediana de pedido."""
        metricas = m.calcular([
            _vehiculo(id="1", slug="a-1", price="10000"),
            _vehiculo(id="2", slug="a-2", price="20000"),
            _vehiculo(id="3", slug="a-3", price="30000"),
            _vehiculo(id="4", slug="a-4", price="100"),
        ], fecha=FECHA)
        self.assertEqual(metricas.base_mediana, 3)
        self.assertEqual(metricas.mediana_pedido_usd, 20000)
        self.assertEqual(metricas.mercado()["base_mediana"], 3)

    def test_base_mediana_cero_sin_precios_validos(self):
        """Sin precios en rango: la mediana es null y la muestra es 0."""
        metricas = m.calcular(
            [_vehiculo(id="1", slug="a-1", price="100")], fecha=FECHA)
        self.assertEqual(metricas.base_mediana, 0)
        self.assertIsNone(metricas.mediana_pedido_usd)

    def test_rango_de_la_mediana_publicado(self):
        """El rango usado en la mediana se publica con las cifras."""
        metricas = m.calcular([], fecha=FECHA)
        self.assertEqual(metricas.rango_mediana,
                         {"min_usd": config.PRECIO_MIN,
                          "max_usd": config.PRECIO_MAX})


class TestTechoAnclado(unittest.TestCase):
    """D-032: el techo de R03 sale de la fecha del snapshot."""

    def test_techo_de_la_fecha_del_snapshot(self):
        """Con snapshot de 2026-12-08 el techo es 2027: el 2028 es ERROR."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1", year="2028")],
                               fecha=FECHA)
        self.assertEqual(metricas.con_errores, 1)

    def test_otro_snapshot_mueve_el_techo(self):
        """Con snapshot de 2027-12-08 el techo es 2028: el 2028 ya no es ERROR."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1", year="2028")],
                               fecha=date(2027, 12, 8))
        self.assertEqual(metricas.con_errores, 0)

    def test_reprocesar_da_el_mismo_resultado(self):
        """El mismo snapshot con la misma fecha da siempre las mismas cifras."""
        lote = [_vehiculo(id="1", slug="a-1", year="2028", price="18500")]
        primero = m.calcular(lote, fecha=FECHA)
        segundo = m.calcular(lote, fecha=FECHA)
        self.assertEqual(primero.mercado(), segundo.mercado())


class TestGemelos(unittest.TestCase):
    """P-006: un duplicado de identidad no es un gemelo."""

    def test_gemelos_son_advertencia(self):
        """RAV4 Luxury 2026 Caracas $56.000 (ids 11619 y 11620) -> R12."""
        metricas = m.calcular([dict(r.RAV4_A), dict(r.RAV4_B)], fecha=FECHA)
        codigos = {regla.codigo for regla in metricas.reglas}
        self.assertIn("R12", codigos)
        self.assertEqual(metricas.con_advertencias, 2)
        self.assertEqual(metricas.con_errores, 0)

    def test_duplicado_no_es_gemelo(self):
        """El mismo id repetido activa R02, no R12."""
        metricas = m.calcular([dict(r.RAV4_A), dict(r.RAV4_A)], fecha=FECHA)
        codigos = {regla.codigo for regla in metricas.reglas}
        self.assertIn("R02", codigos)
        self.assertNotIn("R12", codigos)


class TestDesglosePorRegla(unittest.TestCase):
    """El bloque `calidad` del contrato v1."""

    def test_solo_las_reglas_que_se_activaron(self):
        """Las reglas que no detectaron nada no aparecen."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1", price="18500")],
                               fecha=FECHA)
        self.assertEqual(metricas.reglas, ())

    def test_ordenado_por_codigo(self):
        """El desglose va ordenado por codigo de regla."""
        metricas = m.calcular([
            _vehiculo(id="1", slug="a-1", price="18500", model="", version="-"),
        ], fecha=FECHA)
        codigos = [regla.codigo for regla in metricas.reglas]
        self.assertEqual(codigos, sorted(codigos))

    def test_maximo_tres_ejemplos(self):
        """Cada regla lleva hasta 3 slugs de ejemplo."""
        metricas = m.calcular([
            _vehiculo(id=str(i), slug=f"slug-{i}", price=f"{20000 + i}",
                       version="-") for i in range(5)
        ], fecha=FECHA)
        r08 = [regla for regla in metricas.reglas if regla.codigo == "R08"][0]
        self.assertEqual(r08.vehiculos_afectados, 5)
        self.assertEqual(len(r08.ejemplos), config.LIMITE_EJEMPLOS_POR_REGLA)
        self.assertEqual(r08.ejemplos[0], "slug-0")

    def test_vehiculos_afectados_se_cuentan_una_vez(self):
        """Un vehiculo con tres errores cuenta una vez en el desglose."""
        metricas = m.calcular([
            _vehiculo(id="1", slug="", price="18500", model="", image="foto.jpg"),
        ], fecha=FECHA)
        for regla in metricas.reglas:
            self.assertEqual(regla.vehiculos_afectados, 1)


class TestContrato(unittest.TestCase):
    """La forma que consume la capa de publicacion."""

    def test_bloque_mercado(self):
        """El bloque `mercado` tiene exactamente las claves del contrato v1."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1")], fecha=FECHA)
        self.assertEqual(set(metricas.mercado()), {
            "total_vehiculos", "sin_errores", "con_errores", "con_advertencias",
            "mediana_pedido_usd", "mediana_cierre_usd", "ventas_reales_total",
            "base_mediana"})

    def test_bloque_calidad(self):
        """El bloque `calidad` tiene las cuatro claves de cada entrada."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1", version="-")],
                               fecha=FECHA)
        for entrada in metricas.calidad():
            self.assertEqual(set(entrada), {"codigo", "nivel",
                                            "vehiculos_afectados", "ejemplos"})

    def test_fecha_reporte_en_formato_de_contrato(self):
        """`fecha_reporte` es una fecha AAAA-MM-DD."""
        metricas = m.calcular([], fecha=FECHA)
        self.assertEqual(metricas.fecha_reporte, "2026-12-08")

    def test_no_hay_decimales_innecesarios(self):
        """El contrato v1 no admite 24500.00: el numero sale entero."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1", price="24500")],
                               fecha=FECHA)
        self.assertEqual(metricas.mediana_pedido_usd, 24500)
        self.assertIsInstance(metricas.mediana_pedido_usd, int)

    def test_la_pieza_no_escribe_nada(self):
        """La pieza 7 es pura: solo devuelve los dos bloques del contrato."""
        metricas = m.calcular([_vehiculo(id="1", slug="a-1")], fecha=FECHA)
        self.assertEqual(set(metricas.a_dict()), {"mercado", "calidad"})
