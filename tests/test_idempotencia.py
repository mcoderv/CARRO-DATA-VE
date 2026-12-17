# -*- coding: utf-8 -*-
"""Tests de idempotencia del orquestador (pieza 13) - CARRO_DATA_VE.

Sin red, sin credenciales y sin ficheros: los tres clientes y el reloj se
inyectan. Cada test declara en su docstring QUE CASO CUBRE. Corre desde la
raiz:

    python -m unittest discover -s tests -v
"""

import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, main  # noqa: E402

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


def _sin_generado(datos):
    """Copia del JSON sin el instante de generacion (cambia en cada corrida)."""
    copia = json.loads(json.dumps(datos))
    copia.get("meta", {}).pop("generado_utc", None)
    return copia


class TestIdempotencia(unittest.TestCase):
    """Dos corridas del mismo dia convergen al mismo estado."""

    def test_dos_corridas_mismas_filas(self):
        """1. Dos corridas con la misma fecha dejan las mismas filas."""
        api = main._APIFalsa(main._catalogo_ejemplo(),
                             main._ventas_ejemplo())
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        primera = _correr(DIA_2, api, r2f, d1f)
        antes = main._instantanea(d1f)
        segunda = _correr(DIA_2, api, r2f, d1f)
        despues = main._instantanea(d1f)
        self.assertEqual(primera.estado, "ok")
        self.assertEqual(segunda.estado, "ok")
        self.assertEqual(antes, despues)
        self.assertEqual(_sin_generado(primera.latest),
                         _sin_generado(segunda.latest))
        self.assertEqual(_sin_generado(primera.history),
                         _sin_generado(segunda.history))

    def test_segunda_no_duplica_reporte_ni_serie(self):
        """2. La segunda corrida no duplica reporte_diario ni la serie."""
        api = main._APIFalsa(main._catalogo_ejemplo(),
                             main._ventas_ejemplo())
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        _correr(DIA_2, api, r2f, d1f)
        segunda = _correr(DIA_2, api, r2f, d1f)
        self.assertEqual(len(d1f.tablas["reporte_diario"]), 1)
        self.assertEqual(len(d1f.tablas["metricas_modelo"]),
                         len(config.MODELOS_VIGILADOS))
        self.assertEqual(len(segunda.history["serie"]), 1)
        self.assertEqual(len(d1f.tablas["vehiculos_vistos"]), 3)
        self.assertEqual(len(d1f.tablas["ventas_reales"]), 1)

    def test_no_borra_los_dias_anteriores(self):
        """3. La reejecucion no borra vehiculos_vistos de dias anteriores."""
        diario = main._catalogo_ejemplo()
        nuevo = main._vehiculo_ejemplo(
            4, "toyota-hilux-2022-caracas", "Toyota", "Hilux", 32000, "2022"
        )
        dia_2 = [diario[0], diario[2], nuevo]
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()

        _correr(DIA_1, main._APIFalsa(diario, []), r2f, d1f)
        _correr(DIA_2, main._APIFalsa(dia_2, main._ventas_ejemplo()),
                r2f, d1f)
        antes = main._instantanea(d1f)["vehiculos_vistos"]
        _correr(DIA_2, main._APIFalsa(dia_2, main._ventas_ejemplo()),
                r2f, d1f)
        despues = main._instantanea(d1f)["vehiculos_vistos"]

        self.assertEqual(antes, despues)
        por_id = {
            fila["id_vehiculo"]: fila
            for fila in d1f.tablas["vehiculos_vistos"]
        }
        self.assertEqual(len(por_id), 4)
        # El desaparecido conserva su primera y su ultima vista.
        self.assertEqual(por_id["2"]["primera_vista"], DIA_1_STR)
        self.assertEqual(por_id["2"]["ultima_vista"], DIA_1_STR)
        self.assertEqual(por_id["2"]["ultimo_estado"], "vendido")
        self.assertEqual(por_id["2"]["venta_confirmada_fecha"], DIA_2_STR)
        # El que sigue activo conserva la primera vista y suma el dia 2.
        self.assertEqual(por_id["1"]["primera_vista"], DIA_1_STR)
        self.assertEqual(por_id["1"]["ultima_vista"], DIA_2_STR)
        self.assertEqual(por_id["1"]["dias_visto"], 2)

    def test_fallo_deja_corrida_en_fallo_y_sin_latest(self):
        """4. Un fallo a mitad deja estado fallo y no publica latest.json."""
        api = main._APIFalsa(main._catalogo_ejemplo(),
                             main._ventas_ejemplo())
        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        d1f.fallar_en = "reporte_diario"

        with self.assertRaises(main.ErrorCorrida) as contexto:
            _correr(DIA_2, api, r2f, d1f)

        self.assertIn("fallo simulado", str(contexto.exception))
        self.assertEqual(r2f.publicados["health.json"]["estado"], "fallo")
        self.assertNotIn("latest.json", r2f.publicados)
        self.assertNotIn("history.json", r2f.publicados)
        self.assertTrue(d1f.tablas["corridas"])
        self.assertEqual(d1f.tablas["corridas"][-1]["estado"], "fallo")
        self.assertEqual(d1f.tablas["reporte_diario"], [])


class TestCambiosDePrecio(unittest.TestCase):
    """La idempotencia de los cambios de precio entre dos dias."""

    def _dos_dias(self, precio_1, precio_2):
        """Dia 1 con un precio y dia 2 con otro; el dia 2 se corre dos veces."""
        def un_vehiculo(precio):
            return [main._vehiculo_ejemplo(
                1, "toyota-corolla-2024-caracas", "Toyota", "Corolla",
                precio,
            )]

        r2f = main._R2Falsa()
        d1f = main._D1Falsa()
        _correr(DIA_1, main._APIFalsa(un_vehiculo(precio_1), []), r2f, d1f)
        primera = _correr(
            DIA_2, main._APIFalsa(un_vehiculo(precio_2), []), r2f, d1f
        )
        antes = main._instantanea(d1f)
        segunda = _correr(
            DIA_2, main._APIFalsa(un_vehiculo(precio_2), []), r2f, d1f
        )
        despues = main._instantanea(d1f)
        return primera, segunda, antes, despues, d1f

    def test_subida_de_precio_es_idempotente(self):
        """Una subida se detecta igual en la primera y en la segunda corrida."""
        primera, segunda, antes, despues, _d1f = self._dos_dias(10000, 12000)
        esperado = {"total": 1, "bajadas": 0, "subidas": 1}
        self.assertEqual(primera.latest["cambios_precio"], esperado)
        self.assertEqual(segunda.latest["cambios_precio"], esperado)
        self.assertEqual(antes, despues)

    def test_bajada_de_precio_es_idempotente(self):
        """Una bajada se detecta igual en la primera y en la segunda corrida."""
        primera, segunda, antes, despues, _d1f = self._dos_dias(12000, 10000)
        esperado = {"total": 1, "bajadas": 1, "subidas": 0}
        self.assertEqual(primera.latest["cambios_precio"], esperado)
        self.assertEqual(segunda.latest["cambios_precio"], esperado)
        self.assertEqual(antes, despues)

    def test_sin_cambio_de_precio_es_idempotente(self):
        """Sin cambio de precio no hay eventos en ninguna de las dos corridas."""
        primera, segunda, antes, despues, _d1f = self._dos_dias(10000, 10000)
        esperado = {"total": 0, "bajadas": 0, "subidas": 0}
        self.assertEqual(primera.latest["cambios_precio"], esperado)
        self.assertEqual(segunda.latest["cambios_precio"], esperado)
        self.assertEqual(antes, despues)

    def test_base_json_y_reporte_coinciden(self):
        """latest.json, reporte_diario y cambios_precio dicen lo mismo."""
        primera, segunda, _antes, _despues, d1f = self._dos_dias(10000, 12000)
        for resultado in (primera, segunda):
            bloque = resultado.latest["cambios_precio"]
            filas_tabla = [
                fila for fila in d1f.tablas["cambios_precio"]
                if fila["fecha"] == DIA_2_STR
            ]
            filas_dia = [
                fila for fila in d1f.tablas["reporte_diario"]
                if fila["fecha_reporte"] == DIA_2_STR
            ]
            self.assertEqual(bloque["total"], len(filas_tabla))
            self.assertEqual(len(filas_dia), 1)
            self.assertEqual(filas_dia[0]["cambios_bajadas"],
                             bloque["bajadas"])
            self.assertEqual(filas_dia[0]["cambios_subidas"],
                             bloque["subidas"])
            self.assertEqual(filas_tabla[0]["precio_anterior"], 10000.0)
            self.assertEqual(filas_tabla[0]["precio_nuevo"], 12000.0)


class TestBorradoReal(unittest.TestCase):
    """El borrado por fecha con el ClienteD1 de verdad (sin red)."""

    def _cliente(self, llamadas):
        from src.almacenamiento import d1 as d1_mod
        from src.almacenamiento.r2 import RespuestaR2

        def transporte(metodo, url, cabeceras, cuerpo):
            llamadas.append((metodo, url, cuerpo))
            return RespuestaR2(200, {}, b'{"success": true, "result": []}')

        return d1_mod.ClienteD1(
            "token-de-prueba", "cuenta", "base",
            endpoint="https://d1.ejemplo",
            transportador=transporte,
            dormir=lambda segundos: None,
        )

    def test_borrado_del_orquestador_no_falla(self):
        """Las dos llamadas del orquestador no piden columnas inexistentes."""
        llamadas = []
        cliente = self._cliente(llamadas)
        cliente.borrar_por_fecha(
            DIA_2_STR,
            ("reporte_diario", "metricas_modelo", "reglas_diarias"),
            "fecha_reporte",
        )
        cliente.borrar_por_fecha(
            DIA_2_STR, ("cambios_precio",), "fecha"
        )
        self.assertEqual(len(llamadas), 2)
        cuerpo = json.loads(llamadas[1][2])
        self.assertIn("fecha = ?", cuerpo["batch"][0]["sql"])

    def test_columna_equivocada_falla(self):
        """Borrar cambios_precio con fecha_reporte es un ValueError (R2)."""
        cliente = self._cliente([])
        with self.assertRaises(ValueError):
            cliente.borrar_por_fecha(
                DIA_2_STR, ("cambios_precio",), "fecha_reporte"
            )

    def test_d1_falso_valida_las_columnas(self):
        """El D1 falso revienta con la columna equivocada, como el real."""
        d1f = main._D1Falsa()
        with self.assertRaises(ValueError):
            d1f.borrar_por_fecha(
                DIA_2_STR, ("cambios_precio",), "fecha_reporte"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
