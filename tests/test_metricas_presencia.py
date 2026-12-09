# -*- coding: utf-8 -*-
"""
Tests de la presencia (pieza 8) - CARRO_DATA_VE.

Cada test declara en su docstring QUE CASO CUBRE. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.metricas import presencia as p  # noqa: E402

FECHA = date(2026, 12, 8)


def _vehiculo(identificador, slug, marca="Toyota", modelo="Corolla",
               precio="18500"):
    """Vehiculo de prueba completo, con precio y modelo propios."""
    return {
        "id": identificador,
        "slug": slug,
        "url": f"https://conduceapp.com/vehiculo/{slug}",
        "brand": marca,
        "model": modelo,
        "year": "2024",
        "price": precio,
        "city_name": "Caracas",
        "city_id": "1",
        "image": f"https://cdn.conduceapp.com/fotos/{identificador}.jpg",
        "version": "LE",
        "vehicle_type": "car",
        "country_id": "5",
    }


class TestMovimiento(unittest.TestCase):
    """El bloque movimiento: nuevos, desaparecidos, vendidos y retirados."""

    def test_nuevos_y_desaparecidos(self):
        """Un id nuevo hoy y uno que ya no esta: 1 de cada."""
        ayer = [_vehiculo("1", "a-1"), _vehiculo("2", "a-2")]
        hoy = [_vehiculo("1", "a-1"), _vehiculo("3", "a-3")]
        movimiento = p.calcular(hoy, ayer, fecha=FECHA).movimiento
        self.assertIsNotNone(movimiento)
        self.assertEqual(movimiento.nuevos, 1)
        self.assertEqual(movimiento.desaparecidos, 1)

    def test_vendido_si_el_slug_esta_en_el_feed(self):
        """D-018: la venta se confirma por slug contra el feed de ventas."""
        ayer = [_vehiculo("2", "toyota-4runner-2023-caracas", modelo="4Runner")]
        hoy = []
        ventas = [{"slug": "toyota-4runner-2023-caracas", "price": "41000",
                   "sold_date": "2026-12-01"}]
        movimiento = p.calcular(hoy, ayer, ventas, fecha=FECHA).movimiento
        self.assertEqual(movimiento.desaparecidos, 1)
        self.assertEqual(movimiento.desaparecidos_vendidos, 1)
        self.assertEqual(movimiento.desaparecidos_retirados, 0)

    def test_retirado_sin_venta(self):
        """Desaparecido y sin venta en el feed: retirado, no vendido."""
        ayer = [_vehiculo("5", "toyota-hilux-2020-caracas", modelo="Hilux")]
        movimiento = p.calcular([], ayer, [], fecha=FECHA).movimiento
        self.assertEqual(movimiento.desaparecidos, 1)
        self.assertEqual(movimiento.desaparecidos_vendidos, 0)
        self.assertEqual(movimiento.desaparecidos_retirados, 1)

    def test_invariante_del_contrato(self):
        """desaparecidos = vendidos + retirados, siempre."""
        ayer = [_vehiculo("1", "a-1"), _vehiculo("2", "a-2"),
                _vehiculo("3", "a-3")]
        hoy = [_vehiculo("1", "a-1")]
        ventas = [{"slug": "a-2", "price": "15000"}]
        movimiento = p.calcular(hoy, ayer, ventas, fecha=FECHA).movimiento
        self.assertEqual(movimiento.desaparecidos,
                         movimiento.desaparecidos_vendidos
                         + movimiento.desaparecidos_retirados)

    def test_sin_ayer_el_bloque_es_null(self):
        """El primer dia no hay bloque movimiento: es null, no ceros."""
        presencia = p.calcular([_vehiculo("1", "a-1")], fecha=FECHA)
        self.assertIsNone(presencia.movimiento)
        self.assertIsNone(presencia.bloque_movimiento())
        self.assertIsNone(presencia.a_dict()["movimiento"])

    def test_ayer_vacio_da_ceros(self):
        """Un catalogo de ayer vacio SI es una comparacion: todo nuevo."""
        presencia = p.calcular([_vehiculo("1", "a-1")], [], fecha=FECHA)
        movimiento = presencia.movimiento
        self.assertIsNotNone(movimiento)
        self.assertEqual(movimiento.nuevos, 1)
        self.assertEqual(movimiento.desaparecidos, 0)

    def test_vehiculo_sin_id_no_cuenta_como_nuevo(self):
        """Sin id no se puede saber si estaba ayer: no cuenta como nuevo."""
        sin_id = _vehiculo("1", "a-1")
        sin_id.pop("id")
        ayer = [_vehiculo("2", "a-2")]
        hoy = [sin_id]
        movimiento = p.calcular(hoy, ayer, fecha=FECHA).movimiento
        self.assertEqual(movimiento.nuevos, 0)
        self.assertEqual(movimiento.desaparecidos, 1)

    def test_id_duplicado_cuenta_una_vez(self):
        """Un id repetido es el mismo vehiculo: cuenta una vez (R02)."""
        ayer = []
        hoy = [_vehiculo("7", "a-7"), _vehiculo("7", "a-7")]
        movimiento = p.calcular(hoy, ayer, fecha=FECHA).movimiento
        self.assertEqual(movimiento.nuevos, 1)

    def test_el_bloque_tiene_las_claves_del_contrato(self):
        """El bloque movimiento tiene las cuatro claves del contrato v1."""
        presencia = p.calcular([_vehiculo("1", "a-1")],
                               [_vehiculo("2", "a-2")], fecha=FECHA)
        self.assertEqual(set(presencia.bloque_movimiento()),
                         {"nuevos", "desaparecidos", "desaparecidos_vendidos",
                          "desaparecidos_retirados"})


class TestModelos(unittest.TestCase):
    """El desglose por modelo vigilado."""

    def test_activos_por_modelo(self):
        """Activos: los vehiculos de cada modelo que hay hoy."""
        hoy = [_vehiculo("1", "a-1", modelo="Corolla"),
               _vehiculo("2", "a-2", modelo="Corolla"),
               _vehiculo("3", "a-3", modelo="4Runner")]
        presencia = p.calcular(hoy, [], fecha=FECHA)
        por_modelo = {mo.modelo: mo for mo in presencia.modelos}
        self.assertEqual(por_modelo["Corolla"].activos, 2)
        self.assertEqual(por_modelo["4Runner"].activos, 1)

    def test_corolla_cross_no_es_corolla(self):
        """D-027: la coincidencia es por igualdad, no por subcadena."""
        hoy = [_vehiculo("1", "a-1", modelo="Corolla Cross")]
        presencia = p.calcular(hoy, [], fecha=FECHA)
        por_modelo = {mo.modelo: mo for mo in presencia.modelos}
        self.assertEqual(por_modelo["Corolla"].activos, 0)
        self.assertEqual(por_modelo["4Runner"].activos, 0)

    def test_nuevos_por_modelo(self):
        """Los nuevos del dia, contados por modelo."""
        ayer = [_vehiculo("1", "a-1", modelo="Corolla")]
        hoy = [_vehiculo("1", "a-1", modelo="Corolla"),
               _vehiculo("2", "a-2", modelo="Corolla"),
               _vehiculo("3", "a-3", modelo="4Runner")]
        presencia = p.calcular(hoy, ayer, fecha=FECHA)
        por_modelo = {mo.modelo: mo for mo in presencia.modelos}
        self.assertEqual(por_modelo["Corolla"].nuevos, 1)
        self.assertEqual(por_modelo["4Runner"].nuevos, 1)

    def test_desaparecidos_por_modelo(self):
        """Los desaparecidos del dia, contados por modelo."""
        ayer = [_vehiculo("1", "a-1", modelo="Corolla"),
                _vehiculo("2", "a-2", modelo="4Runner")]
        hoy = [_vehiculo("1", "a-1", modelo="Corolla")]
        presencia = p.calcular(hoy, ayer, fecha=FECHA)
        por_modelo = {mo.modelo: mo for mo in presencia.modelos}
        self.assertEqual(por_modelo["Corolla"].desaparecidos, 0)
        self.assertEqual(por_modelo["4Runner"].desaparecidos, 1)

    def test_vendidos_por_modelo(self):
        """De los desaparecidos de un modelo, cuantos tienen venta."""
        ayer = [_vehiculo("2", "toyota-4runner-2023-caracas", modelo="4Runner")]
        hoy = []
        ventas = [{"slug": "toyota-4runner-2023-caracas", "price": "41000"}]
        presencia = p.calcular(hoy, ayer, ventas, fecha=FECHA)
        runner = [mo for mo in presencia.modelos if mo.modelo == "4Runner"][0]
        self.assertEqual(runner.desaparecidos, 1)
        self.assertEqual(runner.desaparecidos_vendidos, 1)
        self.assertEqual(runner.desaparecidos_retirados, 0)

    def test_mediana_del_modelo_con_las_mismas_reglas(self):
        """La mediana del modelo usa las reglas de la mediana general (D-017)."""
        hoy = [_vehiculo("1", "a-1", modelo="Corolla", precio="18500"),
               _vehiculo("2", "a-2", modelo="Corolla", precio="19000"),
               _vehiculo("3", "a-3", modelo="Corolla", precio="600000")]
        presencia = p.calcular(hoy, [], fecha=FECHA)
        corolla = [mo for mo in presencia.modelos if mo.modelo == "Corolla"][0]
        self.assertEqual(corolla.mediana_pedido_usd, 18750)

    def test_mediana_nula_sin_vehiculos_del_modelo(self):
        """Un modelo sin vehiculos hoy: mediana nula (la web muestra -)."""
        presencia = p.calcular([_vehiculo("1", "a-1", modelo="Corolla")], [],
                               fecha=FECHA)
        runner = [mo for mo in presencia.modelos if mo.modelo == "4Runner"][0]
        self.assertIsNone(runner.mediana_pedido_usd)

    def test_orden_segun_config(self):
        """El bloque modelos sale en el orden de config.py."""
        presencia = p.calcular([], [], fecha=FECHA)
        esperados = [(mo.marca, mo.modelo) for mo in config.MODELOS_VIGILADOS]
        self.assertEqual([(mo.marca, mo.modelo) for mo in presencia.modelos],
                         esperados)

    def test_el_bloque_tiene_las_claves_del_contrato(self):
        """Cada fila del bloque modelos tiene las ocho claves del contrato."""
        presencia = p.calcular([], [], fecha=FECHA)
        esperadas = {"marca", "modelo", "activos", "nuevos", "desaparecidos",
                     "desaparecidos_vendidos", "desaparecidos_retirados",
                     "mediana_pedido_usd"}
        for fila in presencia.bloque_modelos():
            self.assertEqual(set(fila), esperadas)


class TestContrato(unittest.TestCase):
    """La forma de lo que publica esta pieza."""

    def test_a_dict_tiene_las_dos_claves(self):
        """La pieza 8 es pura: solo devuelve los dos bloques del contrato."""
        presencia = p.calcular([_vehiculo("1", "a-1")],
                               [_vehiculo("2", "a-2")], fecha=FECHA)
        self.assertEqual(set(presencia.a_dict()), {"movimiento", "modelos"})

    def test_fecha_reporte_en_formato_de_contrato(self):
        """fecha_reporte es una fecha AAAA-MM-DD."""
        presencia = p.calcular([], [], fecha=FECHA)
        self.assertEqual(presencia.fecha_reporte, "2026-12-08")

    def test_sin_ayer_los_modelos_pujan_ceros(self):
        """Sin comparacion, los cuatro campos de movimiento de un modelo son 0."""
        presencia = p.calcular([_vehiculo("1", "a-1")], None, fecha=FECHA)
        for modelo in presencia.modelos:
            self.assertEqual(modelo.nuevos, 0)
            self.assertEqual(modelo.desaparecidos, 0)
            self.assertEqual(modelo.desaparecidos_vendidos, 0)
            self.assertEqual(modelo.desaparecidos_retirados, 0)
