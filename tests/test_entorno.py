# -*- coding: utf-8 -*-
"""
Tests del cargador de .env - CARRO_DATA_VE.

Cubren el parser propio, el respeto por el entorno real y la ausencia de
archivo. Todos son locales: no tocan el .env del dueno ni el entorno real
de la maquina (el entorno se restaura al terminar cada test).

Corre desde la raiz del proyecto:

    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import entorno  # noqa: E402

CLAVE = "CARRO_TEST_ENTORNO"
"""Variable de prueba: no existe en el pipeline real, asi que no colide."""


class TestParser(unittest.TestCase):
    """El parser propio lee el formato habitual de un archivo .env."""

    def test_lineas_simples(self):
        """CLAVE=valor y nada mas."""
        self.assertEqual(entorno.parsear_env("A=1\nB=2\n"),
                         {"A": "1", "B": "2"})

    def test_ignora_comentarios_y_lineas_vacias(self):
        """Las lineas con # y las vacias no aportan variables."""
        self.assertEqual(entorno.parsear_env("# una nota\n\n   \nA=1\n"),
                         {"A": "1"})

    def test_quita_comillas_dobles(self):
        """Un valor entre comillas dobles pierde las comillas."""
        self.assertEqual(entorno.parsear_env('A="con espacio"\n'),
                         {"A": "con espacio"})

    def test_quita_comillas_simples(self):
        """Un valor entre comillas simples pierde las comillas."""
        self.assertEqual(entorno.parsear_env("A='otro valor'\n"),
                         {"A": "otro valor"})

    def test_acepta_prefijo_export(self):
        """El prefijo export no impide leer la variable."""
        self.assertEqual(entorno.parsear_env("export A=1\n"), {"A": "1"})

    def test_quita_comentario_de_cola(self):
        """El comentario final de un valor sin comillas se descarta."""
        self.assertEqual(entorno.parsear_env("A=1 # nota\n"), {"A": "1"})

    def test_no_toca_un_hash_dentro_del_valor(self):
        """Un # pegado al valor no es un comentario: se conserva."""
        self.assertEqual(entorno.parsear_env("A=a#b\n"), {"A": "a#b"})

    def test_aguanta_crlf(self):
        """Un archivo guardado en Windows (CRLF) se lee igual."""
        self.assertEqual(entorno.parsear_env("A=1\r\nB=2\r\n"),
                         {"A": "1", "B": "2"})

    def test_quita_bom(self):
        """El BOM de un archivo guardado con BOM no rompe la primera clave."""
        self.assertEqual(entorno.parsear_env("\ufeffA=1\n"), {"A": "1"})

    def test_omite_linea_sin_igual(self):
        """Una linea sin igual no es una variable: se ignora."""
        self.assertEqual(entorno.parsear_env("A=1\nsin_igual\n"),
                         {"A": "1"})

    def test_valor_vacio(self):
        """Una variable sin valor es una variable vacia, no un error."""
        self.assertEqual(entorno.parsear_env("A=\n"), {"A": ""})

    def test_espacios_alrededor_del_igual(self):
        """Los espacios alrededor del igual se ignoran."""
        self.assertEqual(entorno.parsear_env("A = 1 \n"), {"A": "1"})


class TestCarga(unittest.TestCase):
    """La carga pone las variables en el entorno sin pisar lo que hay."""

    def _archivo(self, carpeta: str, texto: str) -> Path:
        ruta = Path(carpeta) / ".env"
        ruta.write_text(texto, encoding="utf-8")
        return ruta

    def test_carga_el_archivo(self):
        """Lo que hay en el archivo pasa a os.environ."""
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = self._archivo(carpeta, CLAVE + "=del_archivo\n")
            with mock.patch.dict(os.environ, {}):
                os.environ.pop(CLAVE, None)
                resultado = entorno.cargar_env(archivo, usar_dotenv=False)
                self.assertTrue(resultado.existe)
                self.assertEqual(os.environ.get(CLAVE), "del_archivo")
                self.assertIn(CLAVE, resultado.cargadas)

    def test_no_pisa_el_entorno_real(self):
        """El entorno real manda: una variable ya presente no se toca."""
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = self._archivo(carpeta, CLAVE + "=del_archivo\n")
            with mock.patch.dict(os.environ, {CLAVE: "del_entorno"}):
                resultado = entorno.cargar_env(archivo, usar_dotenv=False)
                self.assertEqual(os.environ.get(CLAVE), "del_entorno")
                self.assertIn(CLAVE, resultado.respetadas)
                self.assertNotIn(CLAVE, resultado.cargadas)

    def test_sobreescribir_sii(self):
        """Con sobreescribir=True el archivo si pisa el entorno."""
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = self._archivo(carpeta, CLAVE + "=del_archivo\n")
            with mock.patch.dict(os.environ, {CLAVE: "del_entorno"}):
                entorno.cargar_env(archivo, sobreescribir=True,
                                   usar_dotenv=False)
                self.assertEqual(os.environ.get(CLAVE), "del_archivo")

    def test_archivo_inexistente_no_falla(self):
        """Sin archivo no hay error: se usan las variables del entorno."""
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "no_existe.env"
            resultado = entorno.cargar_env(ruta, usar_dotenv=False)
            self.assertFalse(resultado.existe)
            self.assertEqual(resultado.cargadas, ())

    def test_reporta_lineas_omitidas(self):
        """Las lineas que no se pudo leer se reportan, no se callan."""
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = self._archivo(carpeta, "A=1\nsin_igual\n")
            with mock.patch.dict(os.environ, {}):
                resultado = entorno.cargar_env(archivo, usar_dotenv=False)
                self.assertEqual(len(resultado.omitidas), 1)

    def test_backend_propio_explicito(self):
        """Con usar_dotenv=False se usa el parser propio."""
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = self._archivo(carpeta, "A=1\n")
            with mock.patch.dict(os.environ, {}):
                resultado = entorno.cargar_env(archivo, usar_dotenv=False)
                self.assertEqual(resultado.backend, entorno.BACKEND_PROPIO)

    @unittest.skipUnless(entorno.dotenv_disponible(),
                         "python-dotenv no esta instalado")
    def test_backend_dotenv_si_esta_instalado(self):
        """Con python-dotenv instalado, ese es el backend que se usa."""
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = self._archivo(carpeta, "A=1\n")
            with mock.patch.dict(os.environ, {}):
                os.environ.pop("A", None)
                resultado = entorno.cargar_env(archivo, usar_dotenv=True)
                self.assertEqual(resultado.backend, entorno.BACKEND_DOTENV)
                self.assertEqual(os.environ.get("A"), "1")


class TestRuta(unittest.TestCase):
    """La ruta del .env local."""

    def test_ruta_por_defecto_es_la_raiz_del_repo(self):
        """Sin CARRO_ENV_FILE, el .env se busca en la raiz del repositorio."""
        with mock.patch.dict(os.environ, {}):
            os.environ.pop(entorno.VARIABLE_RUTA, None)
            ruta = entorno.ruta_env_por_defecto()
        self.assertEqual(ruta.name, entorno.NOMBRE_ARCHIVO)
        self.assertEqual(ruta.parent, entorno.RAIZ)

    def test_variable_de_entorno_personaliza_la_ruta(self):
        """CARRO_ENV_FILE apunta a otro archivo."""
        with mock.patch.dict(os.environ, {entorno.VARIABLE_RUTA: "otro.env"}):
            ruta = entorno.ruta_env_por_defecto()
        self.assertEqual(ruta.name, "otro.env")


class TestIntegracion(unittest.TestCase):
    """El cargador engancha con config.py."""

    def test_config_carga_el_entorno_al_importarse(self):
        """config.py carga el .env al importarse y deja el estado a la vista."""
        from src import config
        self.assertTrue(hasattr(config, "CARGA_ENTORNO"))
        self.assertEqual(config.CARGA_ENTORNO.existe,
                         config.CARGA_ENTORNO.ruta.is_file())

    def test_origen_de_una_variable(self):
        """El resultado dice de donde salio cada variable."""
        from src import entorno as mod
        resultado = mod.ResultadoCarga(
            Path(".env"), True, mod.BACKEND_PROPIO,
            cargadas=("A",), respetadas=("B",))
        self.assertEqual(resultado.origen_de("A"), mod.ORIGEN_ARCHIVO)
        self.assertEqual(resultado.origen_de("B"), mod.ORIGEN_ENTORNO)
        self.assertEqual(resultado.origen_de("C"), "")
