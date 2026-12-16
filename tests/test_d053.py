# -*- coding: utf-8 -*-
"""Tests de D-053: base de comparacion report-to-report - CARRO_DATA_VE.

Sin red, sin credenciales y sin ficheros: los tres clientes y el reloj se
inyectan. Cada test declara en su docstring QUE CASO CUBRE. Corre desde la
raiz:

    python -m unittest discover -s tests -v
"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import main  # noqa: E402
from src.almacenamiento import d1  # noqa: E402

DIA_1 = date(2026, 12, 9)
DIA_2 = date(2026, 12, 10)
DIA_1_STR = "2026-12-09"
DIA_2_STR = "2026-12-10"


def _correr(fecha, api, r2f, d1f):
    return main.correr(
        fecha=fecha,
        cliente_api=api,
        cliente_r2=r2f,
        cliente_d1=d1f,
        ahora=main._reloj_fijo(),
    )


def _un_vehiculo(identificador, precio):
    return [main._vehiculo_ejemplo(
        identificador, "vehiculo-" + str(identificador), "Toyota",
        "Corolla", precio,
    )]


def _dos_dias(precio_1, precio_2, catalogo_1=None, catalogo_2=None):
    """Corre el dia 1 y el dia 2 sobre un unico vehiculo."""
    r2f = main._R2Falsa()
    d1f = main._D1Falsa()
    _correr(DIA_1, main._APIFalsa(catalogo_1 or _un_vehiculo(1, precio_1),
                                  []), r2f, d1f)
    resultado = _correr(
        DIA_2, main._APIFalsa(catalogo_2 or _un_vehiculo(1, precio_2), []),
        r2f, d1f,
    )
    return resultado, r2f, d1f


class TestBaseReportToReport(unittest.TestCase):
    """La base es el crudo publicado, no la union de corridas."""

    def test_fila_guarda_id_corrida_base(self):
        """La fila del dia 2 apunta a la corrida del reporte del dia 1."""
        _resultado, _r2f, d1f = _dos_dias(10000, 12000)
        fila_1 = d1f.tablas["reporte_diario"][0]
        fila_2 = d1f.tablas["reporte_diario"][1]
        self.assertIsNone(fila_1["id_corrida_base"])
        self.assertEqual(fila_2["id_corrida_base"], fila_1["id_corrida"])

    def test_dia_uno_sin_previo(self):
        """Sin dia previo: movimiento null, cambios 0, sin fallo."""
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        resultado = _correr(DIA_1, main._APIFalsa(_un_vehiculo(1, 10000), []),
                            r2f, d1f)
        self.assertEqual(resultado.estado, "ok")
        self.assertIsNone(resultado.latest["movimiento"])
        self.assertIsNone(resultado.latest["meta"]["fecha_comparacion"])
        self.assertEqual(resultado.latest["cambios_precio"],
                         {"total": 0, "bajadas": 0, "subidas": 0})

    def test_movimiento_report_to_report(self):
        """Nuevos y desaparecidos salen del crudo del reporte anterior."""
        ayer = _un_vehiculo(1, 10000) + _un_vehiculo(2, 20000)
        hoy = _un_vehiculo(1, 10000) + _un_vehiculo(3, 30000)
        resultado, _r2f, _d1f = _dos_dias(10000, 10000, ayer, hoy)
        movimiento = resultado.latest["movimiento"]
        self.assertEqual(movimiento["nuevos"], 1)
        self.assertEqual(movimiento["desaparecidos"], 1)
        self.assertEqual(resultado.latest["meta"]["fecha_comparacion"],
                         DIA_1_STR)

    def test_precios_report_to_report(self):
        """Un cambio intra-dia no cuenta: se compara contra el reporte."""
        resultado, _r2f, d1f = _dos_dias(10000, 12000)
        self.assertEqual(resultado.latest["cambios_precio"],
                         {"total": 1, "bajadas": 0, "subidas": 1})
        filas = [f for f in d1f.tablas["cambios_precio"]
                 if f["fecha"] == DIA_2_STR]
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0]["precio_anterior"], 10000.0)

    def test_reejecucion_reutiliza_la_misma_base(self):
        """La segunda corrida del mismo dia da el mismo movimiento y precios."""
        resultado, r2f, d1f = _dos_dias(10000, 12000)
        segunda = _correr(
            DIA_2, main._APIFalsa(_un_vehiculo(1, 12000), []), r2f, d1f
        )
        self.assertEqual(segunda.latest["movimiento"],
                         resultado.latest["movimiento"])
        self.assertEqual(segunda.latest["cambios_precio"],
                         {"total": 1, "bajadas": 0, "subidas": 1})
        self.assertEqual(segunda.latest["meta"]["fecha_comparacion"],
                         DIA_1_STR)

    def test_fallo_al_leer_crudo_base(self):
        """Si el crudo base no se puede leer: health fallo y sin latest."""
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        _correr(DIA_1, main._APIFalsa(_un_vehiculo(1, 10000), []), r2f, d1f)
        # La publicacion del dia 1 ya existe; se limpia para observar solo el dia 2.
        r2f.publicados.clear()
        r2f.fallar_en = "leer"
        with self.assertRaises(main.ErrorCorrida):
            _correr(DIA_2, main._APIFalsa(_un_vehiculo(1, 12000), []),
                    r2f, d1f)
        self.assertEqual(r2f.publicados["health.json"]["estado"], "fallo")
        self.assertNotIn("latest.json", r2f.publicados)
        self.assertNotIn("history.json", r2f.publicados)

    def test_reejecucion_guarda_misma_base_y_nunca_hoy(self):
        """La base es igual en 1a y 2a pasada y nunca es la corrida de hoy."""
        primera, r2f, d1f = _dos_dias(10000, 12000)
        fila_1 = d1f.tablas["reporte_diario"][0]
        fila_2 = d1f.tablas["reporte_diario"][1]
        id_base_1 = fila_2["id_corrida_base"]
        self.assertEqual(id_base_1, fila_1["id_corrida"])
        self.assertNotEqual(id_base_1, primera.id_corrida)
        segunda = _correr(
            DIA_2, main._APIFalsa(_un_vehiculo(1, 12000), []), r2f, d1f
        )
        fila_2b = [f for f in d1f.tablas["reporte_diario"]
                   if f["fecha_reporte"] == DIA_2_STR][0]
        self.assertEqual(fila_2b["id_corrida_base"], id_base_1)
        self.assertEqual(fila_2b["id_corrida"], segunda.id_corrida)
        self.assertNotEqual(fila_2b["id_corrida_base"], segunda.id_corrida)
        self.assertEqual(len(d1f.tablas["reporte_diario"]), 2)

    def test_reejecucion_dia_uno_sigue_siendo_dia_uno(self):
        """Reejecutar el dia 1 mantiene movimiento null y cambios 0."""
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        primera = _correr(
            DIA_1, main._APIFalsa(_un_vehiculo(1, 10000), []), r2f, d1f
        )
        segunda = _correr(
            DIA_1, main._APIFalsa(_un_vehiculo(1, 10000), []), r2f, d1f
        )
        for resultado in (primera, segunda):
            self.assertEqual(resultado.estado, "ok")
            self.assertIsNone(resultado.latest["movimiento"])
            self.assertIsNone(resultado.latest["meta"]["fecha_comparacion"])
            self.assertEqual(resultado.latest["cambios_precio"],
                             {"total": 0, "bajadas": 0, "subidas": 0})
        fila = d1f.tablas["reporte_diario"][0]
        self.assertIsNone(fila["id_corrida_base"])
        self.assertEqual(len(d1f.tablas["reporte_diario"]), 1)

    def test_base_guardada_ilegible_falla_sin_fallback(self):
        """Si la base guardada de hoy no se lee, falla; no cae a dia 1."""
        _resultado, r2f, d1f = _dos_dias(10000, 12000)
        fila_2 = [f for f in d1f.tablas["reporte_diario"]
                  if f["fecha_reporte"] == DIA_2_STR][0]
        base = fila_2["id_corrida_base"]
        corrida_base = [c for c in d1f.tablas["corridas"]
                        if c["id_corrida"] == base][0]
        r2f.crudos.pop(corrida_base["clave_r2_catalogo"])
        r2f.publicados.clear()
        with self.assertRaises(main.ErrorCorrida):
            _correr(DIA_2, main._APIFalsa(_un_vehiculo(1, 12000), []), r2f, d1f)
        self.assertEqual(r2f.publicados["health.json"]["estado"], "fallo")
        self.assertNotIn("latest.json", r2f.publicados)
        fila_2b = [f for f in d1f.tablas["reporte_diario"]
                   if f["fecha_reporte"] == DIA_2_STR][0]
        self.assertEqual(fila_2b["id_corrida_base"], base)
        self.assertEqual(fila_2b["id_corrida"], fila_2["id_corrida"])

    def test_fila_hoy_pre_d053_usa_dia_anterior(self):
        """Una fila de hoy sin id_corrida_base usa el reporte anterior mas reciente."""
        _resultado, r2f, d1f = _dos_dias(10000, 12000)
        fila_2 = [f for f in d1f.tablas["reporte_diario"]
                  if f["fecha_reporte"] == DIA_2_STR][0]
        fila_2["id_corrida_base"] = None
        fila_2["fecha_comparacion"] = None
        fila_1 = d1f.tablas["reporte_diario"][0]
        resultado = _correr(
            DIA_2, main._APIFalsa(_un_vehiculo(1, 12000), []), r2f, d1f
        )
        fila_2b = [f for f in d1f.tablas["reporte_diario"]
                   if f["fecha_reporte"] == DIA_2_STR][0]
        self.assertEqual(fila_2b["id_corrida_base"], fila_1["id_corrida"])
        self.assertEqual(resultado.latest["meta"]["fecha_comparacion"],
                         DIA_1_STR)

    def test_clave_plana_heredada(self):
        """La base acepta la clave plana de antes de D-052."""
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        _correr(DIA_1, main._APIFalsa(_un_vehiculo(1, 10000), []), r2f, d1f)
        corrida_1 = d1f.tablas["corridas"][0]
        clave_plana = "raw/catalogo/" + DIA_1_STR + ".json"
        r2f.crudos[clave_plana] = r2f.crudos[
            corrida_1["clave_r2_catalogo"]
        ]
        corrida_1["clave_r2_catalogo"] = clave_plana
        resultado = _correr(
            DIA_2, main._APIFalsa(_un_vehiculo(1, 12000), []), r2f, d1f
        )
        self.assertEqual(resultado.estado, "ok")
        self.assertEqual(resultado.latest["cambios_precio"],
                         {"total": 1, "bajadas": 0, "subidas": 1})

    def test_invariante_aditivo_cuadra(self):
        """total_ayer + nuevos - desaparecidos = total_hoy."""
        ayer = _un_vehiculo(1, 10000) + _un_vehiculo(2, 20000)
        hoy = _un_vehiculo(1, 10000) + _un_vehiculo(3, 30000)
        resultado, _r2f, _d1f = _dos_dias(10000, 10000, ayer, hoy)
        movimiento = resultado.latest["movimiento"]
        total_ayer = 2
        self.assertEqual(
            total_ayer + movimiento["nuevos"] - movimiento["desaparecidos"],
            resultado.latest["mercado"]["total_vehiculos"],
        )

    def test_invariante_roto_falla_sin_publicar(self):
        """Si el invariante no cuadra, la corrida falla y no publica latest."""
        original = main._verificar_invariante

        def roto(catalogo_base, mercado, movimiento):
            raise main.ErrorCorrida("invariante rota de prueba")

        main._verificar_invariante = roto
        try:
            r2f = main._R2Falsa()
            d1f = main._D1Falsa()
            with self.assertRaises(main.ErrorCorrida):
                _dos_dias(10000, 12000, r2f=r2f, d1f=d1f) if False else (
                    _correr(DIA_1, main._APIFalsa(_un_vehiculo(1, 10000), []),
                            r2f, d1f),
                    _correr(DIA_2, main._APIFalsa(_un_vehiculo(1, 12000), []),
                            r2f, d1f),
                )
            self.assertEqual(r2f.publicados["health.json"]["estado"], "fallo")
            self.assertNotIn("latest.json", r2f.publicados)
        finally:
            main._verificar_invariante = original

    def test_columnas_reporte_diario(self):
        """reporte_diario tiene 19 columnas y la ultima es id_corrida_base."""
        columnas = d1.ESQUEMA["reporte_diario"]
        self.assertEqual(len(columnas), 19)
        self.assertEqual(columnas[-1], "id_corrida_base")


if __name__ == "__main__":
    unittest.main(verbosity=2)
