# -*- coding: utf-8 -*-
"""Tests de la configuracion - CARRO_DATA_VE.

Cubren la rama que decide si la cache de extraccion esta activa. Es la que
garantiza que en GitHub Actions no se archive un dato viejo (D-026), y nunca
se habia ejercitado: hasta ahora ningun test tocaba esta funcion.

Corre desde la raiz del proyecto:
    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402


def _entorno(**variables):
    """Entorno limpio (sin las variables que mandan aqui) mas las indicadas."""
    limpio = {
        clave: valor
        for clave, valor in os.environ.items()
        if clave not in ("GITHUB_ACTIONS", "CACHE_HABILITADA")
    }
    limpio.update(variables)
    return mock.patch.dict(os.environ, limpio, clear=True)


class TestCacheHabilitada(unittest.TestCase):
    """La cache de extraccion: activa en local, apagada en CI (D-026)."""

    def test_en_local_la_cache_esta_activa(self):
        """Sin CI y sin forzar: la cache se usa (desarrollo local)."""
        with _entorno():
            self.assertTrue(config.cache_habilitada())

    def test_en_github_actions_la_cache_se_apaga(self):
        """Con GITHUB_ACTIONS=true la cache se desactiva (D-026)."""
        with _entorno(GITHUB_ACTIONS="true"):
            self.assertFalse(config.cache_habilitada())

    def test_github_actions_no_distingue_mayusculas(self):
        """La deteccion no depende de como se escriba la variable."""
        with _entorno(GITHUB_ACTIONS="TRUE"):
            self.assertFalse(config.cache_habilitada())

    def test_forzar_uno_gana_en_ci(self):
        """CACHE_HABILITADA=1 enciende la cache aunque el runner sea CI."""
        with _entorno(GITHUB_ACTIONS="true", CACHE_HABILITADA="1"):
            self.assertTrue(config.cache_habilitada())

    def test_forzar_cero_apaga_en_local(self):
        """CACHE_HABILITADA=0 apaga la cache aunque se este en local."""
        with _entorno(CACHE_HABILITADA="0"):
            self.assertFalse(config.cache_habilitada())

    def test_valores_aceptados_del_forzado(self):
        """1/true/yes/si encienden; 0/false/no apagan."""
        for valor in ("1", "true", "TRUE", "yes", "si"):
            with _entorno(CACHE_HABILITADA=valor):
                self.assertTrue(config.cache_habilitada(), valor)
        for valor in ("0", "false", "no"):
            with _entorno(CACHE_HABILITADA=valor):
                self.assertFalse(config.cache_habilitada(), valor)


class TestDeteccionDeCi(unittest.TestCase):
    """La deteccion del entorno de GitHub Actions."""

    def test_detecta_github_actions(self):
        """GITHUB_ACTIONS=true se reconoce como CI."""
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
            self.assertTrue(config.en_github_actions())

    def test_no_detecta_ci_fuera_de_ci(self):
        """Sin la variable no se esta en CI."""
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(config.en_github_actions())


class TestConsistenciaDeConfig(unittest.TestCase):
    """La configuracion sigue siendo coherente consigo misma."""

    def test_el_techo_de_anos_usa_la_fecha_fijada(self):
        """D-032: el techo sale de la fecha del snapshot, no de la de hoy."""
        from datetime import date
        self.assertEqual(
            config.config_con_fecha(date(2026, 6, 15)).anio_max(),
            2026 + config.ANIO_MAX_OFFSET,
        )

    def test_los_modos_de_vehiculo_estan_normalizados(self):
        """MODOS_VEHICULO en mayusculas: si no, R13 dispararia siempre."""
        for valor in config.MODOS_VEHICULO:
            self.assertEqual(valor, valor.upper(), valor)


if __name__ == "__main__":
    unittest.main(verbosity=2)
