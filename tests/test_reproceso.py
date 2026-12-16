# -*- coding: utf-8 -*-
"""Tests de reproceso puntual D-055 - CARRO_DATA_VE.

Sin red, sin credenciales y sin ficheros: D1 y R2 se inyectan con los dobles
del proyecto. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import contextlib
import copy
import io
import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import main  # noqa: E402
from src import reproceso  # noqa: E402
from src.almacenamiento import d1  # noqa: E402
from src.publicacion import reporte  # noqa: E402

DIA_11 = date(2026, 12, 11)
DIA_12 = date(2026, 12, 12)
DIA_11_STR = "2026-12-11"
DIA_12_STR = "2026-12-12"


class _D1ConCorridas(main._D1Falsa):
    """D1 falso que tambien responde las claves de crudos de una corrida."""

    def leer(self, sql, params=()):
        consulta = " ".join(sql.split())
        if consulta == reproceso.SQL_CRUDOS_CORRIDA:
            filas = [
                {
                    "clave_r2_catalogo": fila.get("clave_r2_catalogo"),
                    "clave_r2_ventas": fila.get("clave_r2_ventas"),
                }
                for fila in self.tablas["corridas"]
                if fila.get("id_corrida") == str(params[0])
            ]
            return d1.RespuestaD1(
                status=200, exito=True, filas=tuple(filas),
                columnas=(), filas_listas=(), errores=(), meta={},
            )
        return super().leer(sql, params)


def _catalogo_11():
    return [
        main._vehiculo_ejemplo(
            1, "toyota-corolla-2024-caracas", "Toyota", "Corolla",
            10000, "2024",
        ),
        main._vehiculo_ejemplo(
            2, "toyota-4runner-2023-caracas", "Toyota", "4Runner",
            20000, "2023",
        ),
    ]


def _catalogo_12():
    return [
        main._vehiculo_ejemplo(
            1, "toyota-corolla-2024-caracas", "Toyota", "Corolla",
            12000, "2024",
        ),
        main._vehiculo_ejemplo(
            3, "chevrolet-silverado-2020-caracas", "Chevrolet",
            "Silverado", 30000, "2020",
        ),
    ]


def _correr(fecha, api, r2f, d1f):
    return main.correr(
        fecha=fecha,
        cliente_api=api,
        cliente_r2=r2f,
        cliente_d1=d1f,
        ahora=main._reloj_fijo(),
    )


def _sembrar():
    """Dos dias publicados con D-053 sobre el fixture local."""
    r2f = main._R2Falsa()
    d1f = _D1ConCorridas()
    _correr(DIA_11, main._APIFalsa(_catalogo_11(), []), r2f, d1f)
    _correr(
        DIA_12,
        main._APIFalsa(_catalogo_12(), main._ventas_ejemplo()),
        r2f,
        d1f,
    )
    return r2f, d1f


def _ensuciar_filas(d1f):
    """Pone cifras viejas/inventadas para comprobar que se recalcula todo."""
    for fila in d1f.tablas["reporte_diario"]:
        fila["total_vehiculos"] = 1
        fila["sin_errores"] = 1
        fila["con_errores"] = 0
        fila["con_advertencias"] = 0
        fila["nuevos"] = 999
        fila["desaparecidos"] = 999
        fila["desaparecidos_vendidos"] = 0
        fila["desaparecidos_retirados"] = 999
        fila["cambios_bajadas"] = 21
        fila["cambios_subidas"] = 3
        fila["fecha_comparacion"] = "2026-12-01"
        fila["id_corrida_base"] = "corrida-vieja"
    for fila in d1f.tablas["metricas_modelo"]:
        fila["activos"] = 999


def _snapshot_tabla(d1f, tabla):
    return json.loads(json.dumps(d1f.tablas[tabla], sort_keys=True))


def _publicados_con_centinelas(r2f):
    r2f.publicados.clear()
    r2f.publicados["latest.json"] = {
        "meta": {"fecha_reporte": "2026-12-16"},
        "centinela": "latest",
    }
    r2f.publicados["health.json"] = {
        "estado": "ok",
        "fecha_ultimo_reporte": "2026-12-16",
        "centinela": "health",
    }
    r2f.publicados["history.json"] = {"viejo": True}


class TestReprocesoD055(unittest.TestCase):
    """Reproceso report-to-report de 2026-12-11 y 2026-12-12."""

    def test_dia_11_dia_uno_y_dia_12_con_base_e_invariante(self):
        """1. El 11 es dia 1 y el 12 compara contra el 11 con invariante."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        ids = {
            fila["fecha_reporte"]: fila["id_corrida"]
            for fila in d1f.tablas["reporte_diario"]
        }
        resultado = reproceso.reprocesar(
            [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
        )

        self.assertEqual([d.fecha for d in resultado.dias],
                         [DIA_11_STR, DIA_12_STR])
        dia_11 = resultado.dias[0]
        self.assertIsNone(dia_11.movimiento)
        self.assertEqual(dia_11.cambios,
                         {"total": 0, "bajadas": 0, "subidas": 0})
        self.assertIsNone(dia_11.id_corrida_base)
        self.assertIsNone(dia_11.fecha_comparacion)

        dia_12 = resultado.dias[1]
        self.assertEqual(dia_12.id_corrida_base, ids[DIA_11_STR])
        self.assertEqual(dia_12.fecha_comparacion, DIA_11_STR)
        self.assertEqual(dia_12.movimiento["nuevos"], 1)
        self.assertEqual(dia_12.movimiento["desaparecidos"], 1)
        self.assertEqual(dia_12.movimiento["desaparecidos_vendidos"], 1)
        self.assertEqual(dia_12.movimiento["desaparecidos_retirados"], 0)
        self.assertEqual(dia_12.cambios,
                         {"total": 1, "bajadas": 0, "subidas": 1})
        self.assertEqual(
            2 + dia_12.movimiento["nuevos"]
            - dia_12.movimiento["desaparecidos"],
            dia_12.total_vehiculos,
        )

        por_fecha = {
            fila["fecha_reporte"]: fila
            for fila in d1f.tablas["reporte_diario"]
        }
        self.assertEqual(por_fecha[DIA_11_STR]["id_corrida"],
                         ids[DIA_11_STR])
        self.assertEqual(por_fecha[DIA_12_STR]["id_corrida"],
                         ids[DIA_12_STR])
        self.assertEqual(por_fecha[DIA_11_STR]["nuevos"], 0)
        self.assertEqual(por_fecha[DIA_11_STR]["cambios_bajadas"], 0)
        self.assertEqual(por_fecha[DIA_11_STR]["cambios_subidas"], 0)
        self.assertIsNone(por_fecha[DIA_11_STR]["id_corrida_base"])
        self.assertIsNone(por_fecha[DIA_11_STR]["fecha_comparacion"])
        self.assertEqual(por_fecha[DIA_12_STR]["nuevos"], 1)
        self.assertEqual(por_fecha[DIA_12_STR]["desaparecidos"], 1)
        self.assertEqual(por_fecha[DIA_12_STR]["cambios_subidas"], 1)
        self.assertEqual(por_fecha[DIA_12_STR]["cambios_bajadas"], 0)
        self.assertEqual(por_fecha[DIA_12_STR]["id_corrida_base"],
                         ids[DIA_11_STR])
        self.assertEqual(por_fecha[DIA_12_STR]["fecha_comparacion"],
                         DIA_11_STR)
        self.assertEqual(por_fecha[DIA_12_STR]["version_reglas"],
                         "rules_v2")

        for fila in d1f.tablas["metricas_modelo"]:
            self.assertNotEqual(fila["activos"], 999)

    def test_clave_plana_heredada(self):
        """2. Acepta la clave plana raw/<origen>/<fecha>.json."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        for corrida in d1f.tablas["corridas"]:
            fecha = corrida["fecha_reporte"]
            for campo, origen in (
                ("clave_r2_catalogo", "catalogo"),
                ("clave_r2_ventas", "ventas"),
            ):
                clave = corrida[campo]
                plana = "raw/" + origen + "/" + fecha + ".json"
                r2f.crudos[plana] = r2f.crudos.pop(clave)
                corrida[campo] = None
        resultado = reproceso.reprocesar(
            [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
        )
        self.assertEqual(resultado.dias[1].movimiento["nuevos"], 1)
        self.assertEqual(resultado.dias[1].cambios["subidas"], 1)

    def test_fallo_crudo_ausente_sin_escrituras_ni_publicacion(self):
        """3. Si falta un crudo: error claro, sin D1 ni R2 tocados."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        _publicados_con_centinelas(r2f)
        corrida_12 = [
            fila for fila in d1f.tablas["corridas"]
            if fila["fecha_reporte"] == DIA_12_STR
        ][0]
        r2f.crudos.pop(corrida_12["clave_r2_ventas"])

        antes_diario = _snapshot_tabla(d1f, "reporte_diario")
        antes_modelos = _snapshot_tabla(d1f, "metricas_modelo")
        antes_reglas = _snapshot_tabla(d1f, "reglas_diarias")
        antes_cambios = _snapshot_tabla(d1f, "cambios_precio")
        antes_publicados = copy.deepcopy(r2f.publicados)

        with self.assertRaises(reproceso.ErrorReproceso) as contexto:
            reproceso.reprocesar(
                [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
            )
        self.assertIn("crudo", str(contexto.exception))
        self.assertEqual(_snapshot_tabla(d1f, "reporte_diario"),
                         antes_diario)
        self.assertEqual(_snapshot_tabla(d1f, "metricas_modelo"),
                         antes_modelos)
        self.assertEqual(_snapshot_tabla(d1f, "reglas_diarias"),
                         antes_reglas)
        self.assertEqual(_snapshot_tabla(d1f, "cambios_precio"),
                         antes_cambios)
        self.assertEqual(r2f.publicados, antes_publicados)

    def test_json_invalido_falla_sin_escrituras(self):
        """4. Un crudo con JSON invalido aborta antes de escribir."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        _publicados_con_centinelas(r2f)
        corrida_11 = [
            fila for fila in d1f.tablas["corridas"]
            if fila["fecha_reporte"] == DIA_11_STR
        ][0]
        r2f.crudos[corrida_11["clave_r2_catalogo"]] = b"{no es json"
        antes = _snapshot_tabla(d1f, "reporte_diario")
        with self.assertRaises(reproceso.ErrorReproceso):
            reproceso.reprocesar(
                [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
            )
        self.assertEqual(_snapshot_tabla(d1f, "reporte_diario"), antes)
        self.assertEqual(r2f.publicados["latest.json"]["centinela"],
                         "latest")

    def test_corrida_inexistente_falla_sin_escribir(self):
        """5. Si falta la corrida de un dia, aborta sin escribir."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        _publicados_con_centinelas(r2f)
        d1f.tablas["corridas"] = [
            fila for fila in d1f.tablas["corridas"]
            if fila["fecha_reporte"] != DIA_12_STR
        ]
        antes = _snapshot_tabla(d1f, "reporte_diario")
        with self.assertRaises(reproceso.ErrorReproceso):
            reproceso.reprocesar(
                [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
            )
        self.assertEqual(_snapshot_tabla(d1f, "reporte_diario"), antes)
        self.assertEqual(r2f.publicados["latest.json"]["centinela"],
                         "latest")

    def test_invariante_roto_falla_sin_escrituras_ni_publicacion(self):
        """6. Si el invariante no cuadra, no se escribe ni se publica."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        _publicados_con_centinelas(r2f)
        original = main._verificar_invariante

        def roto(catalogo_base, mercado, movimiento):
            raise main.ErrorCorrida("invariante rota de prueba")

        main._verificar_invariante = roto
        try:
            antes = _snapshot_tabla(d1f, "reporte_diario")
            with self.assertRaises(reproceso.ErrorReproceso):
                reproceso.reprocesar(
                    [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
                )
            self.assertEqual(_snapshot_tabla(d1f, "reporte_diario"), antes)
            self.assertEqual(r2f.publicados["latest.json"]["centinela"],
                             "latest")
        finally:
            main._verificar_invariante = original

    def test_idempotencia_dos_pasadas(self):
        """7. Dos pasadas dejan las mismas 4 tablas y el mismo history."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        _publicados_con_centinelas(r2f)
        primera = reproceso.reprocesar(
            [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
        )
        estado_1 = {
            tabla: _snapshot_tabla(d1f, tabla)
            for tabla in (
                "reporte_diario", "metricas_modelo",
                "reglas_diarias", "cambios_precio",
            )
        }
        history_1 = copy.deepcopy(r2f.publicados["history.json"])
        segunda = reproceso.reprocesar(
            [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
        )
        estado_2 = {
            tabla: _snapshot_tabla(d1f, tabla)
            for tabla in estado_1
        }
        self.assertEqual(estado_1, estado_2)
        self.assertEqual(history_1, r2f.publicados["history.json"])
        self.assertEqual(primera.history, segunda.history)

    def test_no_toca_crudos_corridas_ni_vehiculos_vistos(self):
        """8. Crudos, corridas, vehiculos_vistos y ventas_reales intactos."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        _publicados_con_centinelas(r2f)
        antes = {
            "crudos": {k: bytes(v) for k, v in r2f.crudos.items()},
            "corridas": _snapshot_tabla(d1f, "corridas"),
            "vehiculos_vistos": _snapshot_tabla(d1f, "vehiculos_vistos"),
            "ventas_reales": _snapshot_tabla(d1f, "ventas_reales"),
        }
        reproceso.reprocesar(
            [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
        )
        self.assertEqual(
            {k: bytes(v) for k, v in r2f.crudos.items()},
            antes["crudos"],
        )
        self.assertEqual(_snapshot_tabla(d1f, "corridas"),
                         antes["corridas"])
        self.assertEqual(_snapshot_tabla(d1f, "vehiculos_vistos"),
                         antes["vehiculos_vistos"])
        self.assertEqual(_snapshot_tabla(d1f, "ventas_reales"),
                         antes["ventas_reales"])

    def test_history_actualizado_y_latest_health_intactos(self):
        """9. Solo cambia history.json; latest y health no se tocan."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        _publicados_con_centinelas(r2f)
        latest_antes = copy.deepcopy(r2f.publicados["latest.json"])
        health_antes = copy.deepcopy(r2f.publicados["health.json"])
        resultado = reproceso.reprocesar(
            [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
        )
        self.assertEqual(r2f.publicados["latest.json"], latest_antes)
        self.assertEqual(r2f.publicados["health.json"], health_antes)
        history = r2f.publicados["history.json"]
        self.assertEqual(history, resultado.history)
        self.assertEqual(
            [fila["fecha"] for fila in history["serie"]],
            [DIA_11_STR, DIA_12_STR],
        )
        dia_11 = history["serie"][0]
        self.assertEqual(dia_11["nuevos"], 0)
        self.assertEqual(dia_11["desaparecidos"], 0)
        self.assertEqual(dia_11["cambios_bajadas"], 0)
        self.assertEqual(dia_11["cambios_subidas"], 0)
        dia_12 = history["serie"][1]
        self.assertEqual(dia_12["nuevos"], 1)
        self.assertEqual(dia_12["desaparecidos"], 1)
        self.assertEqual(dia_12["cambios_bajadas"], 0)
        self.assertEqual(dia_12["cambios_subidas"], 1)

    def test_contrato_v1_intacto(self):
        """10. El history publicado valida contra el contrato v1 (57 campos)."""
        r2f, d1f = _sembrar()
        _ensuciar_filas(d1f)
        _publicados_con_centinelas(r2f)
        reproceso.reprocesar(
            [DIA_11, DIA_12], cliente_r2=r2f, cliente_d1=d1f
        )
        history = r2f.publicados["history.json"]
        reporte.validar_history(history)
        self.assertEqual(reporte.TOTAL_CAMPOS_CONTRATO, 57)
        self.assertEqual(history["meta"]["contrato_version"], 1)
        self.assertEqual(set(history["serie"][0]),
                         set(reporte.CAMPOS_SERIE))

    def test_cli_fecha_invalida_sale_con_error(self):
        """11. El comando rechaza una fecha invalida con codigo 1."""
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertNotEqual(reproceso._cli(["no-es-fecha"]), 0)
            self.assertNotEqual(reproceso._cli([]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
