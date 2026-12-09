# -*- coding: utf-8 -*-
"""Tests de las reglas R01-R14 (rules_v2) - CARRO_DATA_VE.

Una prueba por regla con su ejemplo real del feed (docs/REGLAS-CALIDAD.md).
Cada test declara en su docstring QUE CASO CUBRE. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402
from src.calidad import reglas as r  # noqa: E402


class TestRegistry(unittest.TestCase):
    """Coherencia del registro: orden, niveles y version."""

    def test_registry_orden_y_tamano(self):
        """REGISTRY: 14 entradas en orden R01..R14."""
        self.assertEqual([c for c, _, _ in r.REGISTRY],
                         [f"R{n:02d}" for n in range(1, 15)])

    def test_registry_niveles(self):
        """REGISTRY: 8 ERROR y 6 ADVERTENCIA."""
        niveles = [n for _, n, _ in r.REGISTRY]
        self.assertEqual(niveles.count(r.NIVEL_ERROR), 8)
        self.assertEqual(niveles.count(r.NIVEL_ADVERTENCIA), 6)

    def test_version_desde_config(self):
        """VERSION sale de config.VERSION_REGLAS, no escrita a mano."""
        self.assertEqual(r.VERSION, config.VERSION_REGLAS)
        self.assertEqual(r.VERSION, "rules_v2")

    def test_funcion_coincide_con_registro(self):
        """Cada funcion devuelve codigo y nivel iguales a su entrada del REGISTRY.

        Para R02 y R12 se usa un lote que SI las activa (id repetido y gemelos),
        asi el nivel comprobado es el de un resultado real, no sintetico.
        """
        ok = r.VEHICULO_OK
        lote_nivel = [ok, ok, r.RAV4_A, r.RAV4_B]
        for codigo, nivel, func in r.REGISTRY:
            if codigo in r.CODIGOS_LOTE:
                mapa = func(lote_nivel, config)
                muestras = [res for res in mapa.values() if res.activada]
                self.assertTrue(muestras,
                                f"{codigo}: el lote debe activar la regla "
                                f"para comprobar el nivel")
            else:
                muestras = [func(ok, config)]
            for muestra in muestras:
                self.assertEqual(muestra.codigo, codigo)
                self.assertEqual(muestra.nivel, nivel)


class TestReglasPorVehiculo(unittest.TestCase):
    """Las 12 reglas con firma (vehiculo, config) -> ReglaResultado."""

    def test_r01_identidad_ausente(self):
        """R01: preventiva. Ficha completa OK; sin slug -> ERROR."""
        self.assertFalse(r.r01_identidad_ausente(r.VEHICULO_OK, config).activada)
        resultado = r.r01_identidad_ausente(
            {"id": "1", "slug": "", "url": "https://x.co/1"}, config)
        self.assertTrue(resultado.activada)
        self.assertEqual(resultado.nivel, "error")

    def test_r03_silverado_1415(self):
        """R03: ejemplo real Silverado id 10775 year '1415' -> ERROR."""
        resultado = r.r03_anio_imposible(r.SILVERADO_1415, config)
        self.assertTrue(resultado.activada)
        self.assertEqual(resultado.nivel, "error")

    def test_r03_umbral_dinamico(self):
        """R03 (D-028): 2029 y 2506 son ERROR; 2024 y 1930 OK; no numerico ERROR."""
        techo = config.anio_max()  # hoy: 2026 + 1 = 2027
        self.assertEqual(techo, 2027)
        self.assertTrue(r.r03_anio_imposible(r.COROLLA_2029, config).activada)
        self.assertTrue(r.r03_anio_imposible(
            r._vehiculo(year="2506"), config).activada)
        self.assertFalse(r.r03_anio_imposible(
            r._vehiculo(year="2024"), config).activada)
        self.assertFalse(r.r03_anio_imposible(
            r._vehiculo(year="1930"), config).activada)  # dentro del rango
        self.assertTrue(r.r03_anio_imposible(
            r._vehiculo(year="sin dato"), config).activada)  # a_entero -> None

    def test_r04_precio_cero_y_negativo(self):
        """R04: price 0 (35 casos reales), -100 y 'None' -> ERROR; 18500 OK."""
        self.assertTrue(r.r04_precio_ausente_o_invalido(
            r._vehiculo(price="0"), config).activada)
        self.assertTrue(r.r04_precio_ausente_o_invalido(
            r._vehiculo(price="-100"), config).activada)
        self.assertTrue(r.r04_precio_ausente_o_invalido(
            r._vehiculo(price="None"), config).activada)
        self.assertFalse(r.r04_precio_ausente_o_invalido(r.VEHICULO_OK, config).activada)

    def test_r05_marca_o_modelo_ausente(self):
        """R05: preventiva. model en espacios -> ERROR; ficha completa OK."""
        self.assertTrue(r.r05_marca_o_modelo_ausente(
            r._vehiculo(model="   "), config).activada)
        self.assertFalse(r.r05_marca_o_modelo_ausente(r.VEHICULO_OK, config).activada)

    def test_r06_ciudad_string_none(self):
        """R06: trampa medida 'None' truthy. Ambos ausentes -> ERROR; city_id salvo -> OK."""
        self.assertTrue(r.r06_ciudad_ausente(
            r._vehiculo(city_name="None", city_id=None), config).activada)
        self.assertFalse(r.r06_ciudad_ausente(
            r._vehiculo(city_name="None", city_id="1"), config).activada)

    def test_r07_imagen_sin_url(self):
        """R07: 'foto.jpg' y '' -> ERROR; https -> OK (prefijo completo)."""
        self.assertTrue(r.r07_imagen_mal_formada(
            r._vehiculo(image="foto.jpg"), config).activada)
        self.assertTrue(r.r07_imagen_mal_formada(
            r._vehiculo(image=""), config).activada)
        self.assertFalse(r.r07_imagen_mal_formada(
            r._vehiculo(image="https://cdn.conduceapp.com/a.jpg"), config).activada)

    def test_r08_version_guion_es_ausente(self):
        """R08: '-' cuenta como AUSENTE (advertencia), no como sucia."""
        resultado = r.r08_version_ausente(r._vehiculo(version="-"), config)
        self.assertTrue(resultado.activada)
        self.assertEqual(resultado.nivel, "advertencia")
        self.assertFalse(r.r08_version_ausente(
            r._vehiculo(version="LE"), config).activada)

    def test_r09_hilux_hashtag(self):
        """R09 P1: ejemplo real Hilux id 11550 '#toyotakavak #barquisimeto' -> ERROR."""
        resultado = r.r09_version_sucia(r.HILUX_HASHTAG, config)
        self.assertTrue(resultado.activada)
        self.assertEqual(resultado.nivel, "error")

    def test_r09_baleno_2025_exclamacion(self):
        """R09 P2: ejemplo real Baleno id 10738 '2025!' -> ERROR; '2.0 2011' legitima OK."""
        self.assertTrue(r.r09_version_sucia(
            r.BALENO_2025_EXCLAMACION, config).activada)
        self.assertFalse(r.r09_version_sucia(
            r._vehiculo(version="2.0 2011"), config).activada)

    def test_r10_alquiler_100_dolares(self):
        """R10 (D-015): alquiler real $100 -> ADVERTENCIA; 18500 OK; 600000 ADVERTENCIA."""
        resultado = r.r10_precio_atipico(r._vehiculo(price="100"), config)
        self.assertTrue(resultado.activada)
        self.assertEqual(resultado.nivel, "advertencia")
        self.assertFalse(r.r10_precio_atipico(r.VEHICULO_OK, config).activada)
        self.assertTrue(r.r10_precio_atipico(
            r._vehiculo(price="600000"), config).activada)

    def test_r11_slug_vs_year(self):
        """R11: caso real id 10840 (slug 2019, year 2017) -> ADVERTENCIA; slug sin ano no se activa."""
        resultado = r.r11_anio_slug_no_coincide(r.MAZDA_SLUG_2019, config)
        self.assertTrue(resultado.activada)
        self.assertEqual(resultado.nivel, "advertencia")
        self.assertFalse(r.r11_anio_slug_no_coincide(
            r._vehiculo(slug="toyota-corolla-le"), config).activada)

    def test_r13_tipo_desconocido(self):
        """R13: 'truck' -> ADVERTENCIA; 'car' y 'CAR' OK (MODOS_VEHICULO en mayusculas)."""
        self.assertTrue(r.r13_tipo_desconocido(
            r._vehiculo(vehicle_type="truck"), config).activada)
        self.assertFalse(r.r13_tipo_desconocido(r.VEHICULO_OK, config).activada)
        self.assertFalse(r.r13_tipo_desconocido(
            r._vehiculo(vehicle_type="CAR"), config).activada)

    def test_r14_pais(self):
        """R14: country_id null (medido, 8 casos) -> ADVERTENCIA; 5 OK; 7 -> ADVERTENCIA."""
        self.assertTrue(r.r14_pais_distinto(
            r._vehiculo(country_id=None), config).activada)
        self.assertFalse(r.r14_pais_distinto(
            r._vehiculo(country_id="5"), config).activada)
        self.assertTrue(r.r14_pais_distinto(
            r._vehiculo(country_id="7"), config).activada)


class TestReglasDeLote(unittest.TestCase):
    """R02 y R12: firma (lote, config) -> dict[str(id), ReglaResultado]."""

    def test_r02_duplicado(self):
        """R02: lote con id 10775 repetido -> ambos miembros marcados ERROR."""
        mapa = r.r02_identidad_duplicada(r.LOTE_CON_DUPLICADO, config)
        self.assertIn("10775", mapa)
        self.assertTrue(mapa["10775"].activada)
        self.assertEqual(mapa["10775"].nivel, "error")

    def test_r02_slug_duplicado_con_ids_distintos(self):
        """R02: el mismo slug con dos ids distintos TAMBIEN es duplicado.

        Sin este caso, la misma ficha republicada con otro id no se marcaria
        y el vehiculo se contaria dos veces en total_vehiculos, rompiendo la
        invariante del contrato frente a lo que ve el usuario en el portal.
        """
        a = r._vehiculo(id="1", slug="toyota-corolla-le-2024-caracas")
        b = r._vehiculo(id="2", slug="toyota-corolla-le-2024-caracas")
        mapa = r.r02_identidad_duplicada([a, b], config)
        self.assertEqual(set(mapa.keys()), {"1", "2"})
        for vid in ("1", "2"):
            self.assertTrue(mapa[vid].activada)
            self.assertEqual(mapa[vid].nivel, "error")
            self.assertIn("slug duplicado", mapa[vid].detalle)

    def test_r02_sin_duplicados(self):
        """R02: gemelos RAV4 (ids y slugs distintos) -> NO son duplicados."""
        self.assertEqual(r.r02_identidad_duplicada(r.LOTE_SIN_DUPLICADO, config), {})

    def test_r12_gemelos_rav4(self):
        """R12: ejemplo real RAV4 Luxury 2026 Caracas $56.000, ids 11619 y 11620."""
        mapa = r.r12_gemelos(r.LOTE_GEMELOS, config)
        self.assertEqual(set(mapa.keys()), {"11619", "11620"})
        self.assertTrue(mapa["11619"].activada)
        self.assertEqual(mapa["11619"].nivel, "advertencia")

    def test_r12_llave_numerica(self):
        """R12: year/price como numero en la llave: 56000 y '56000' caen en el MISMO grupo."""
        a = r._vehiculo(id="1", brand="Toyota", model="RAV4", year="2026",
                        price="56000", city_name="Caracas")
        b = r._vehiculo(id="2", brand="toyota ", model="rav4", year=2026,
                        price="$56.000", city_name="caracas")
        mapa = r.r12_gemelos([a, b], config)
        self.assertEqual(set(mapa.keys()), {"1", "2"})

    def test_r12_sin_gemelos(self):
        """R12: lote de uno -> mapa vacio."""
        self.assertEqual(r.r12_gemelos([r.VEHICULO_OK], config), {})

    def test_r12_precio_no_numerico_sin_excepcion(self):
        """R12 regresion: dos vehiculos con la misma clave y price 'N/D'
        (a_numero -> None) activan R12 sin lanzar TypeError; ambos ids en el mapa."""
        mapa = r.r12_gemelos(r.LOTE_GEMELOS_PRECIO_ND, config)
        self.assertEqual(set(mapa.keys()), {"12001", "12002"})
        for vid in ("12001", "12002"):
            self.assertTrue(mapa[vid].activada)
            self.assertEqual(mapa[vid].nivel, "advertencia")
            self.assertIsInstance(mapa[vid].detalle, str)
            self.assertIn("gemelos x2", mapa[vid].detalle)


class TestContratoReglaResultado(unittest.TestCase):
    """El contrato dice detalle: str | None, siempre (tambien en R02/R12)."""

    def test_detalle_es_str_o_none(self):
        """Detalle str en lotes activados y str|None en reglas por vehiculo."""
        for mapa in (r.r02_identidad_duplicada(r.LOTE_CON_DUPLICADO, config),
                     r.r12_gemelos(r.LOTE_GEMELOS, config)):
            self.assertTrue(mapa, "el lote de prueba debe activar la regla")
            for res in mapa.values():
                self.assertIsInstance(res.detalle, str)
        res_ok = r.r03_anio_imposible(r.VEHICULO_OK, config)
        self.assertIsNone(res_ok.detalle)
        res_err = r.r03_anio_imposible(r.SILVERADO_1415, config)
        self.assertIsInstance(res_err.detalle, str)


if __name__ == "__main__":
    unittest.main(verbosity=2)
