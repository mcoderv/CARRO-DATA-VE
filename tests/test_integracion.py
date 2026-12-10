# -*- coding: utf-8 -*-
"""Tests de integracion del orquestador (pieza 13) - CARRO_DATA_VE.

Una corrida completa sobre un fixture local (sin red) produce los tres JSON
del contrato v1 y escribe las 6 tablas de datos con las columnas de d1.py.
Cada test declara en su docstring QUE CASO CUBRE. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import main  # noqa: E402
from src.almacenamiento import d1  # noqa: E402
from src.publicacion import reporte  # noqa: E402

DIA_1 = date(2026, 12, 9)
DIA_2 = date(2026, 12, 10)
DIA_1_STR = "2026-12-09"
DIA_2_STR = "2026-12-10"

TABLAS_DATOS = (
    "reporte_diario",
    "metricas_modelo",
    "reglas_diarias",
    "cambios_precio",
    "vehiculos_vistos",
    "ventas_reales",
)


def _catalogo(precio_corolla, version_yaris=""):
    """Fixture local: 4 vehiculos, uno con la version vacia (R08)."""
    return [
        main._vehiculo_ejemplo(1, "toyota-corolla-2024-caracas", "Toyota",
                               "Corolla", precio_corolla),
        main._vehiculo_ejemplo(2, "toyota-4runner-2023-caracas", "Toyota",
                               "4Runner", 42000, "2023"),
        main._vehiculo_ejemplo(3, "chevrolet-silverado-2020-caracas",
                               "Chevrolet", "Silverado", 30000, "2020"),
        dict(main._vehiculo_ejemplo(5, "toyota-yaris-2022-caracas", "Toyota",
                                    "Yaris", 15000, "2022"),
             version=version_yaris),
    ]


def _correr(fecha, api, r2f, d1f):
    return main.correr(
        fecha=fecha,
        cliente_api=api,
        cliente_r2=r2f,
        cliente_d1=d1f,
        ahora=main._reloj_fijo(),
    )


class TestIntegracion(unittest.TestCase):
    """La corrida completa de dos dias sobre el fixture local."""

    def _dos_dias(self):
        """Corre el dia 1 y el dia 2 (el Corolla baja de 18500 a 18000)."""
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        dia_1 = _catalogo(18500)
        dia_2 = _catalogo(18000)
        _correr(DIA_1, main._APIFalsa(dia_1, []), r2f, d1f)
        resultado = _correr(
            DIA_2, main._APIFalsa(dia_2, main._ventas_ejemplo()), r2f, d1f
        )
        return resultado, r2f, d1f

    def test_corrida_completa_produce_los_3_json(self):
        """5. La corrida produce los 3 JSON del contrato v1."""
        resultado, r2f, _d1f = self._dos_dias()
        self.assertEqual(resultado.estado, "ok")
        self.assertEqual(set(resultado.latest), set(reporte.BLOQUES_LATEST))
        self.assertEqual(resultado.history["meta"]["dias"], 2)
        self.assertEqual(resultado.health["estado"], "ok")
        self.assertEqual(r2f.publicados["latest.json"]["meta"]["fecha_reporte"],
                         DIA_2_STR)
        self.assertEqual(r2f.publicados["health.json"]["estado"], "ok")
        self.assertIn("history.json", r2f.publicados)

    def test_json_pasa_los_validadores(self):
        """6. Los 3 JSON pasan validar_latest, validar_history y validar_health."""
        resultado, r2f, _d1f = self._dos_dias()
        reporte.validar_latest(resultado.latest)
        reporte.validar_history(resultado.history)
        reporte.validar_health(resultado.health)
        reporte.validar_latest(r2f.publicados["latest.json"])
        reporte.validar_history(r2f.publicados["history.json"])
        reporte.validar_health(r2f.publicados["health.json"])

    def test_escribe_las_6_tablas_con_sus_columnas(self):
        """7. La corrida escribe las 6 tablas con las columnas de d1.py."""
        _resultado, _r2f, d1f = self._dos_dias()
        for tabla in TABLAS_DATOS:
            filas = d1f.tablas[tabla]
            self.assertTrue(filas, "la tabla " + tabla + " esta vacia")
            for fila in filas:
                self.assertEqual(
                    set(fila), set(d1.ESQUEMA[tabla]),
                    "columnas inesperadas en " + tabla,
                )
        # reglas_diarias tiene R08 (version vacia) y cambios_precio la bajada.
        self.assertIn(
            "R08",
            {fila["codigo_regla"] for fila in d1f.tablas["reglas_diarias"]},
        )
        self.assertEqual(len(d1f.tablas["cambios_precio"]), 1)
        # corridas es auditoria: sus columnas son un subconjunto del esquema.
        for fila in d1f.tablas["corridas"]:
            self.assertTrue(
                set(fila) <= set(d1.ESQUEMA["corridas"]),
                "columnas inesperadas en corridas",
            )

    def test_reportes_del_dia_y_de_ayer(self):
        """El dia 2 declara su fecha de comparacion y el movimiento."""
        resultado, _r2f, _d1f = self._dos_dias()
        self.assertEqual(resultado.latest["meta"]["fecha_comparacion"],
                         DIA_1_STR)
        self.assertIsNotNone(resultado.latest["movimiento"])
        self.assertEqual(resultado.latest["movimiento"]["nuevos"], 0)
        self.assertEqual(resultado.latest["movimiento"]["desaparecidos"], 0)
        self.assertEqual(resultado.latest["cambios_precio"],
                         {"total": 1, "bajadas": 1, "subidas": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
