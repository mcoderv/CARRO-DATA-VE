# -*- coding: utf-8 -*-
"""Tests del evaluador de calidad (pieza 6) - CARRO_DATA_VE.

Cada test declara en su docstring QUE CASO CUBRE. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.calidad import evaluador as e  # noqa: E402
from src.calidad import reglas as r  # noqa: E402


class TestVeredictoPorVehiculo(unittest.TestCase):
    """Clasificacion de un vehiculo con las 12 reglas por vehiculo."""

    def test_vehiculo_completo_es_ok(self):
        """Ficha completa, ninguna regla activada -> veredicto ok."""
        veredicto = e.evaluar_vehiculo(dict(r.VEHICULO_OK), config)
        self.assertEqual(veredicto.veredicto, e.VEREDICTO_OK)
        self.assertEqual(veredicto.codigos, ())
        self.assertEqual(veredicto.detalles, {})

    def test_version_ausente_es_advertencia(self):
        """version '-' -> R08 (advertencia) -> veredicto advertencia."""
        veredicto = e.evaluar_vehiculo(dict(r.VEHICULO_OK, version="-"), config)
        self.assertEqual(veredicto.veredicto, e.VEREDICTO_ADVERTENCIA)
        self.assertEqual(veredicto.codigos, ("R08",))

    def test_modelo_ausente_es_error(self):
        """model vacio -> R05 (error) -> veredicto error."""
        veredicto = e.evaluar_vehiculo(dict(r.VEHICULO_OK, model=""), config)
        self.assertEqual(veredicto.veredicto, e.VEREDICTO_ERROR)
        self.assertEqual(veredicto.codigos, ("R05",))

    def test_tres_errores_cuentan_una_vez(self):
        """CRITERIO DE ACEPTACION de la pieza: un vehiculo con tres reglas
        de nivel ERROR produce UN veredicto con los tres codigos, no tres
        veredictos."""
        tres = dict(r.VEHICULO_OK, slug="", model="", image="foto.jpg")
        veredicto = e.evaluar_vehiculo(tres, config)
        self.assertEqual(veredicto.veredicto, e.VEREDICTO_ERROR)
        self.assertEqual(len(veredicto.codigos), 3)
        self.assertEqual(veredicto.codigos, ("R01", "R05", "R07"))

    def test_error_prevalece_sobre_advertencia(self):
        """R05 (error) mas R08 (advertencia) -> el veredicto es error."""
        mixto = dict(r.VEHICULO_OK, model="", version="-")
        veredicto = e.evaluar_vehiculo(mixto, config)
        self.assertEqual(veredicto.veredicto, e.VEREDICTO_ERROR)
        self.assertEqual(veredicto.codigos, ("R05", "R08"))

    def test_vehiculo_sin_id_usa_clave_de_indice(self):
        """Un vehiculo sin id recibe la clave '#indice' y R01 lo marca."""
        veredictos = e.evaluar_lote([dict(r.VEHICULO_OK, id="")], config)
        self.assertIn("#0", veredictos)
        self.assertEqual(veredictos["#0"].veredicto, e.VEREDICTO_ERROR)
        self.assertIn("R01", veredictos["#0"].codigos)


class TestReglasDeLote(unittest.TestCase):
    """R02 (duplicados) y R12 (gemelos), que son reglas de LOTE."""

    def test_r02_duplicado_marca_error(self):
        """Dos filas con el mismo id -> R02 se activa y el veredicto es error."""
        veredictos = e.evaluar_lote([dict(r.VEHICULO_OK), dict(r.VEHICULO_OK)], config)
        veredicto = list(veredictos.values())[0]
        self.assertEqual(veredicto.veredicto, e.VEREDICTO_ERROR)
        self.assertIn("R02", veredicto.codigos)

    def test_r02_duplicado_cuenta_una_vez(self):
        """Un id duplicado da UNA entrada en el mapa: cuenta una vez."""
        veredictos = e.evaluar_lote([dict(r.VEHICULO_OK), dict(r.VEHICULO_OK)], config)
        self.assertEqual(len(veredictos), 1)

    def test_r12_gemelos_marca_advertencia(self):
        """RAV4 Luxury 2026 Caracas $56.000 (ids 11619 y 11620) -> R12,"
        veredicto advertencia, una entrada por gemelo."""
        veredictos = e.evaluar_lote([dict(r.RAV4_A), dict(r.RAV4_B)], config)
        self.assertEqual(len(veredictos), 2)
        for veredicto in veredictos.values():
            self.assertEqual(veredicto.veredicto, e.VEREDICTO_ADVERTENCIA)
            self.assertIn("R12", veredicto.codigos)

    def test_gemelos_no_son_duplicados(self):
        """Los gemelos tienen id y slug distintos: R02 no se activa."""
        veredictos = e.evaluar_lote([dict(r.RAV4_A), dict(r.RAV4_B)], config)
        for veredicto in veredictos.values():
            self.assertNotIn("R02", veredicto.codigos)

    def test_codigos_siguen_el_orden_del_registro(self):
        """R02 (lote) se coloca antes que R05 aunque se detecte despues."""
        veredictos = e.evaluar_lote(
            [dict(r.VEHICULO_OK, model="", price="18500"),
             dict(r.VEHICULO_OK, model="", price="20000")], config)
        veredicto = list(veredictos.values())[0]
        self.assertEqual(veredicto.codigos, ("R02", "R05"))

    def test_duplicado_con_misma_clave_activa_r12(self):
        """COMPORTAMIENTO ACTUAL, PENDIENTE DE DECISION (P-006)."""
        veredictos = e.evaluar_lote([dict(r.VEHICULO_OK), dict(r.VEHICULO_OK)], config)
        veredicto = list(veredictos.values())[0]
        self.assertIn("R02", veredicto.codigos)
        self.assertIn("R12", veredicto.codigos)
        # El catalogo define R12 como vehiculos DISTINTOS (id diferente), pero su
        # implementacion agrupa por la clave sin comprobar el id. Un duplicado
        # de identidad con la misma marca, modelo, precio y ciudad activa
        # tambien R12. Hoy no se manifiesta (R02 = 0 en la linea base del
        # 30-nov-2026), pero inflaria el conteo de R12 si hubiera duplicados.


class TestNormalizacion(unittest.TestCase):
    """Paso 1 del proceso: normalizar antes de evaluar."""

    def test_recorta_espacios(self):
        """Los textos se recortan; los numeros ya numericos no se tocan."""
        normalizado = e.normalizar_vehiculo(
            {"slug": "  toyota-corolla  ", "city_name": " Caracas ",
             "year": 2024, "price": 18500})
        self.assertEqual(normalizado["slug"], "toyota-corolla")
        self.assertEqual(normalizado["city_name"], "Caracas")
        self.assertEqual(normalizado["year"], 2024)

    def test_convierte_year_y_price(self):
        """year y price pasan a numero cuando son convertibles."""
        normalizado = e.normalizar_vehiculo({"year": " 2024 ", "price": " 18500 "})
        self.assertEqual(normalizado["year"], 2024)
        self.assertEqual(normalizado["price"], 18500.0)

    def test_valor_no_convertible_se_queda(self):
        """Si no es convertible, el valor se deja: que lo marque la regla."""
        normalizado = e.normalizar_vehiculo({"year": "sin dato", "price": "None"})
        self.assertEqual(normalizado["year"], "sin dato")
        self.assertEqual(normalizado["price"], "None")

    def test_no_modifica_el_original(self):
        """La normalizacion devuelve una copia: el vehiculo no cambia."""
        original = dict(r.VEHICULO_OK, price=" 18500 ")
        copia = dict(original)
        e.normalizar_vehiculo(original)
        self.assertEqual(original, copia)


class TestContrato(unittest.TestCase):
    """La forma del veredicto que consumen las capas de arriba."""

    def test_detalles_siempre_texto(self):
        """Cada codigo activado lleva su razon como texto."""
        veredictos = e.evaluar_lote([dict(r.VEHICULO_OK, model="")], config)
        for veredicto in veredictos.values():
            for codigo, detalle in veredicto.detalles.items():
                self.assertIsInstance(detalle, str)
                self.assertTrue(detalle, f"{codigo}: detalle vacio")

    def test_el_veredicto_no_cuenta_nada(self):
        """El veredicto no lleva contadores: contar es de metricas/diarias.py."""
        self.assertEqual(len(e.Veredicto._fields), 5)
        for campo in e.Veredicto._fields:
            self.assertNotIn("conteo", campo)
            self.assertNotIn("total", campo)

    def test_veredicto_es_inmutable(self):
        """El veredicto es un NamedTuple: no se puede mutar."""
        veredicto = e.evaluar_vehiculo(dict(r.VEHICULO_OK), config)
        with self.assertRaises(AttributeError):
            veredicto.veredicto = "otro"
