# -*- coding: utf-8 -*-
"""Tests de los cambios de precio (pieza 9) - CARRO_DATA_VE.

Cada test declara en su docstring QUE CASO CUBRE. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.calidad import evaluador as ev  # noqa: E402
from src.metricas import cambios_precio as cp  # noqa: E402

FECHA = date(2026, 12, 8)


def _vehiculo(**campos):
    """Vehiculo de prueba con precio propio, para no disparar R12."""
    base = {
        "id": "1",
        "slug": "test-1",
        "url": "https://conduceapp.com/vehiculo/test-1",
        "brand": "Toyota",
        "model": "Corolla",
        "year": "2024",
        "price": "18500",
        "city_name": "Caracas",
        "city_id": "1",
        "image": "https://cdn.conduceapp.com/fotos/1.jpg",
        "version": "LE",
        "vehicle_type": "car",
        "country_id": "5",
    }
    base.update(campos)
    return base


class TestCalcular(unittest.TestCase):
    """La funcion calcular() y la clase CambiosPrecio."""

    def _veredicto_ok(self, veh):
        return ev.evaluar_vehiculo(veh, config)

    def test_precio_baja_evento_con_delta_negativo(self):
        """1. El precio baja -> evento con delta negativo, bajadas = 1, total = 1."""
        v = _vehiculo(id="1", slug="v-1", price="18000")
        res = cp.calcular([v], {"1": self._veredicto_ok(v)}, {"1": 20000.0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 1)
        e = res.eventos[0]
        self.assertEqual(e.id_vehiculo, "1")
        self.assertEqual(e.precio_anterior, 20000.0)
        self.assertEqual(e.precio_nuevo, 18000.0)
        self.assertLess(e.delta_pct, 0)
        self.assertAlmostEqual(e.delta_pct, -10.0, places=2)
        bloque = res.bloque_cambios_precio()
        self.assertEqual(bloque["total"], 1)
        self.assertEqual(bloque["bajadas"], 1)
        self.assertEqual(bloque["subidas"], 0)

    def test_precio_sube_evento_con_delta_positivo(self):
        """2. El precio sube -> subidas = 1."""
        v = _vehiculo(id="2", slug="v-2", price="22000")
        res = cp.calcular([v], {"2": self._veredicto_ok(v)}, {"2": 20000.0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 1)
        e = res.eventos[0]
        self.assertGreater(e.delta_pct, 0)
        self.assertAlmostEqual(e.delta_pct, 10.0, places=2)
        bloque = res.bloque_cambios_precio()
        self.assertEqual(bloque["subidas"], 1)
        self.assertEqual(bloque["bajadas"], 0)

    def test_precio_igual_sin_evento(self):
        """3. El precio es igual -> no hay evento, total = 0."""
        v = _vehiculo(id="3", slug="v-3", price="20000")
        res = cp.calcular([v], {"3": self._veredicto_ok(v)}, {"3": 20000.0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 0)
        bloque = res.bloque_cambios_precio()
        self.assertEqual(bloque["total"], 0)
        self.assertEqual(bloque["bajadas"], 0)
        self.assertEqual(bloque["subidas"], 0)

    def test_sin_id_sin_evento(self):
        """4. Vehiculo sin id -> no hay evento."""
        v = _vehiculo(id="", slug="v-4", price="18000")
        # clave sera "#0" por el fallback del evaluador
        res = cp.calcular([v], {"#0": self._veredicto_ok(v)}, {"1": 20000.0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 0)

    def test_sin_precio_anterior_sin_evento(self):
        """5. Sin precio anterior -> no hay evento (vehiculo nuevo)."""
        v = _vehiculo(id="5", slug="v-5", price="18000")
        res = cp.calcular([v], {"5": self._veredicto_ok(v)}, {}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 0)

    def test_precio_fuera_de_rango_r10_sin_evento(self):
        """6a. Precio actual fuera de rango (R10) -> no hay evento."""
        v = _vehiculo(id="6a", slug="v-6a", price="100")  # alquiler -> R10
        res = cp.calcular([v], {"6a": self._veredicto_ok(v)}, {"6a": 20000.0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 0)

    def test_precio_fuera_rango_max_sin_evento(self):
        """6b. Precio fuera de rango superior -> no hay evento."""
        v = _vehiculo(id="6b", slug="v-6b", price="600000")
        res = cp.calcular([v], {"6b": self._veredicto_ok(v)}, {"6b": 20000.0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 0)

    def test_precio_anterior_cero_sin_evento(self):
        """7a. Precio anterior 0 -> no hay evento."""
        v = _vehiculo(id="7a", slug="v-7a", price="18000")
        res = cp.calcular([v], {"7a": self._veredicto_ok(v)}, {"7a": 0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 0)

    def test_precio_anterior_none_sin_evento(self):
        """7b. Precio anterior None -> no hay evento."""
        v = _vehiculo(id="7b", slug="v-7b", price="18000")
        res = cp.calcular([v], {"7b": self._veredicto_ok(v)}, {"7b": None}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 0)

    def test_total_igual_bajadas_mas_subidas(self):
        """8. total = bajadas + subidas y total = numero de eventos."""
        v_a = _vehiculo(id="8a", slug="v-8a", price="18000")
        v_b = _vehiculo(id="8b", slug="v-8b", price="22000")
        verd = {k: self._veredicto_ok(v) for k, v in {"8a": v_a, "8b": v_b}.items()}
        res = cp.calcular([v_a, v_b], verd, {"8a": 20000.0, "8b": 20000.0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 2)
        bloque = res.bloque_cambios_precio()
        self.assertEqual(bloque["total"], bloque["bajadas"] + bloque["subidas"])
        self.assertEqual(bloque["total"], len(res.eventos))

    def test_eventos_ordenados_por_id(self):
        """9. Los eventos salen ordenados por id_vehiculo."""
        v_b = _vehiculo(id="B", slug="v-B", price="18000")
        v_a = _vehiculo(id="A", slug="v-A", price="22000")
        verd = {k: self._veredicto_ok(v) for k, v in {"B": v_b, "A": v_a}.items()}
        res = cp.calcular([v_b, v_a], verd, {"A": 20000.0, "B": 20000.0}, fecha=FECHA)
        ids = [e.id_vehiculo for e in res.eventos]
        self.assertEqual(ids, ["A", "B"])


class TestEventoCambio(unittest.TestCase):
    """La clase EventoCambio y sus metodos."""

    def _veredicto_ok(self, veh):
        return ev.evaluar_vehiculo(veh, config)

    def test_a_dict_devuelve_5_claves_en_orden(self):
        """10. eventos_para_d1() devuelve las 5 claves de la tabla, con fecha YYYY-MM-DD."""
        v = _vehiculo(id="10", slug="v-10", price="18000")
        res = cp.calcular([v], {"10": self._veredicto_ok(v)}, {"10": 20000.0}, fecha=FECHA)
        d1_rows = res.eventos_para_d1()
        self.assertEqual(len(d1_rows), 1)
        row = d1_rows[0]
        expected_keys = {"id_vehiculo", "fecha", "precio_anterior", "precio_nuevo", "delta_pct"}
        self.assertEqual(set(row.keys()), expected_keys)
        self.assertEqual(row["fecha"], "2026-12-08")
        self.assertEqual(row["id_vehiculo"], "10")
        self.assertEqual(row["precio_anterior"], 20000.0)
        self.assertEqual(row["precio_nuevo"], 18000.0)
        self.assertAlmostEqual(row["delta_pct"], -10.0, places=2)

    def test_evento_a_dict_orden_claves(self):
        """El orden de las claves en a_dict es el especificado."""
        v = _vehiculo(id="1", slug="v-1", price="18000")
        res = cp.calcular([v], {"1": self._veredicto_ok(v)}, {"1": 20000.0}, fecha=FECHA)
        d = res.eventos[0].a_dict()
        # En Python 3.7+ los dicts mantienen orden de insercion
        self.assertEqual(list(d.keys()), ["id_vehiculo", "fecha", "precio_anterior", "precio_nuevo", "delta_pct"])


class TestCambiosPrecio(unittest.TestCase):
    """La clase CambiosPrecio y sus metodos publicos."""

    def _veredicto_ok(self, veh):
        return ev.evaluar_vehiculo(veh, config)

    def test_a_dict_devuelve_exactamente_3_claves(self):
        """11. a_dict() devuelve exactamente {"total", "bajadas", "subidas"}."""
        v = _vehiculo(id="11", slug="v-11", price="18000")
        res = cp.calcular([v], {"11": self._veredicto_ok(v)}, {"11": 20000.0}, fecha=FECHA)
        d = res.a_dict()
        self.assertEqual(set(d.keys()), {"total", "bajadas", "subidas"})

    def test_bloque_cambios_precio_mismas_claves(self):
        """bloque_cambios_precio() tiene las mismas 3 claves que a_dict()."""
        v = _vehiculo(id="1", slug="v-1", price="18000")
        res = cp.calcular([v], {"1": self._veredicto_ok(v)}, {"1": 20000.0}, fecha=FECHA)
        self.assertEqual(set(res.bloque_cambios_precio().keys()), {"total", "bajadas", "subidas"})

    def test_precios_previos_vacio_bloque_ceros(self):
        """12. Con precios_previos vacio el bloque sale a ceros (no null)."""
        v = _vehiculo(id="12", slug="v-12", price="18000")
        res = cp.calcular([v], {"12": self._veredicto_ok(v)}, None, fecha=FECHA)
        bloque = res.bloque_cambios_precio()
        self.assertEqual(bloque, {"total": 0, "bajadas": 0, "subidas": 0})
        # No es null, son enteros
        self.assertIsInstance(bloque["total"], int)
        self.assertIsInstance(bloque["bajadas"], int)
        self.assertIsInstance(bloque["subidas"], int)


class TestScriptEjecucion(unittest.TestCase):
    """El script del modulo se puede ejecutar y devuelve codigo 0."""

    def test_modulo_se_ejecuta_sin_errores(self):
        """13. python src\\metricas\\cambios_precio.py devuelve codigo 0."""
        result = subprocess.run(
            [sys.executable, "src/metricas/cambios_precio.py"],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).resolve().parents[1]),
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        self.assertIn("CAMBIOS PRECIO OK", result.stdout)


class TestSinCaracteresNoASCII(unittest.TestCase):
    """Verifica que los ficheros .py no tengan caracteres fuera de ASCII."""

    def test_cambios_precio_sin_tildes(self):
        """src/metricas/cambios_precio.py es ASCII puro."""
        path = Path(__file__).resolve().parents[1] / "src" / "metricas" / "cambios_precio.py"
        contenido = path.read_bytes()
        self.assertFalse(any(b > 127 for b in contenido))

    def test_test_cambios_precio_sin_tildes(self):
        """tests/test_cambios_precio.py es ASCII puro."""
        path = Path(__file__).resolve()
        contenido = path.read_bytes()
        self.assertFalse(any(b > 127 for b in contenido))


class TestCasosLimite(unittest.TestCase):
    """Dos casos que un revisor debe vigilar."""

    def _veredicto_ok(self, veh):
        return ev.evaluar_vehiculo(veh, config)

    def test_cambio_minimo_cuenta_como_bajada(self):
        """Un cambio de un centimo cuenta, aunque el porcentaje redondee a 0.0.

        El porcentaje se redondea a 2 decimales para publicar, pero las
        cuentas salen de comparar los precios: si se contara por el delta
        redondeado, este vehiculo no entraria ni en bajadas ni en subidas y
        el bloque dejaria de cumplir total = bajadas + subidas.
        """
        v = _vehiculo(id="900", slug="v-900", price="100000")
        res = cp.calcular([v], {"900": self._veredicto_ok(v)},
                          {"900": 100000.01}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 1)
        self.assertEqual(res.eventos[0].delta_pct, 0.0)
        bloque = res.bloque_cambios_precio()
        self.assertEqual(bloque, {"total": 1, "bajadas": 1, "subidas": 0})

    def test_precios_previos_con_clave_numerica(self):
        """El mapa de precios previos puede venir con el id como numero.

        En el catalogo real el id es un numero, y en D1 se guarda como
        texto. Si el llamante entrega el mapa indexado por el id numerico,
        el modulo tambien lo tiene que encontrar: si no, devolveria cero
        eventos sin avisar.
        """
        v = _vehiculo(id=10775, slug="v-10775", price="11000")
        veredicto = self._veredicto_ok(v)
        res = cp.calcular([v], {"10775": veredicto}, {10775: 12000.0}, fecha=FECHA)
        self.assertEqual(len(res.eventos), 1)
        self.assertEqual(res.eventos[0].id_vehiculo, "10775")
        self.assertEqual(res.bloque_cambios_precio(),
                         {"total": 1, "bajadas": 1, "subidas": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
