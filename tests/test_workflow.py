# -*- coding: utf-8 -*-
"""Tests del workflow de GitHub Actions (pieza 15) - CARRO_DATA_VE.

Sin red, sin credenciales y sin PyYAML: se comprueba el texto del workflow.
Cada test declara en su docstring QUE CASO CUBRE. Corre desde la raiz:

    python -m unittest discover -s tests -v
"""

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
RUTA = RAIZ / ".github" / "workflows" / "reporte-diario.yml"
CRON_ESPERADO = "30 6 * * *"


def _texto():
    return RUTA.read_text(encoding="utf-8")


def _crones(texto):
    return [
        cron.strip()
        for cron in re.findall(r"cron:\s*[\"']?([^\"'\n]+)[\"']?", texto)
    ]


class TestWorkflow(unittest.TestCase):
    """El workflow dispara el pipeline de verdad, a la hora correcta."""

    def test_1_fichero_existe_y_no_esta_vacio(self):
        """1. El fichero existe, no esta vacio y termina en salto de linea."""
        self.assertTrue(RUTA.is_file(), "falta " + str(RUTA))
        texto = _texto()
        self.assertTrue(texto.strip(), "el workflow esta vacio")
        self.assertTrue(texto.endswith("\n"),
                        "el workflow no termina en salto de linea")

    def test_2_nombre_del_workflow(self):
        """2. El nombre del workflow es 'reporte-diario'."""
        self.assertRegex(
            _texto(),
            r"(?m)^\s*name:\s*[\"']?reporte-diario[\"']?\s*$",
            "el nombre del workflow no es 'reporte-diario'",
        )

    def test_3_cron_correcto_y_sin_hora_2(self):
        """3. El cron es '30 6 * * *' y no hay ninguno con la hora 2."""
        crones = _crones(_texto())
        self.assertIn(CRON_ESPERADO, crones,
                      "falta el cron '" + CRON_ESPERADO + "'")
        for cron in crones:
            partes = cron.split()
            self.assertFalse(
                len(partes) >= 2 and partes[1] == "2",
                "hay un cron con la hora 2: " + cron,
            )

    def test_4_workflow_dispatch_y_solo_dos_disparadores(self):
        """4. Hay workflow_dispatch y no hay push ni pull_request."""
        texto = _texto()
        self.assertRegex(texto, r"(?m)^\s*workflow_dispatch\s*:",
                         "falta workflow_dispatch")
        self.assertNotRegex(
            texto, r"(?m)^\s{0,4}(push|pull_request)\s*:",
            "el workflow no debe dispararse con push ni pull_request",
        )

    def test_5_corre_el_pipeline_de_verdad(self):
        """5. Corre 'python -m src.main', no la autoverificacion."""
        texto = _texto()
        self.assertIn("python -m src.main", texto,
                      "el paso no corre 'python -m src.main'")
        self.assertNotIn("python src/main.py", texto,
                         "el workflow corre la autoverificacion")
        self.assertNotIn("python src\\main.py", texto,
                         "el workflow corre la autoverificacion")
        self.assertRegex(
            texto, r"(?m)^\s*working-directory:\s*\.\s*$",
            "el paso no se ejecuta desde la raiz del repositorio",
        )

    def test_6_las_5_credenciales_salen_de_secrets(self):
        """6. Las 5 credenciales vienen de secrets con los nombres exactos."""
        texto = _texto()
        for nombre in config.VARIABLES_ENTORNO:
            esperado = re.escape("${{ secrets." + nombre + " }}")
            self.assertRegex(
                texto,
                r"(?m)^\s*" + re.escape(nombre) + r"\s*:\s*"
                + esperado + r"\s*$",
                "falta " + nombre + " desde secrets",
            )

    def test_7_sin_continue_on_error_ni_or_true(self):
        """7. No hay continue-on-error ni '|| true'."""
        texto = _texto()
        self.assertNotRegex(texto, r"(?im)continue-on-error\s*:\s*true",
                            "el pipeline no puede llevar continue-on-error")
        self.assertNotRegex(texto, r"\|\|\s*true",
                            "el pipeline no puede llevar '|| true'")

    def test_8_sin_pip_install_ni_requirements(self):
        """8. No hay pip install ni requirements.txt."""
        texto = _texto()
        self.assertNotRegex(texto, r"(?i)pip\s+install",
                            "el workflow no debe instalar dependencias")
        self.assertNotIn("requirements.txt", texto,
                         "el workflow no debe usar requirements.txt")

    def test_9_sin_credenciales_en_claro(self):
        """9. No hay ninguna credencial escrita en claro."""
        texto = _texto()
        for nombre in config.VARIABLES_ENTORNO:
            valores = re.findall(
                r"(?m)^\s*" + re.escape(nombre) + r"\s*:\s*(.*)$", texto
            )
            for valor in valores:
                self.assertEqual(
                    valor.strip(), "${{ secrets." + nombre + " }}",
                    "credencial en claro: " + nombre,
                )
        self.assertNotRegex(texto, r"AKIA[0-9A-Z]{16}",
                            "hay una credencial AKIA en claro")

    def test_10_timeout_permissions_y_concurrency(self):
        """10. timeout 15, permissions contents: read y cancel false."""
        texto = _texto()
        self.assertRegex(texto, r"(?m)^\s*timeout-minutes:\s*15\s*$",
                         "falta timeout-minutes: 15")
        self.assertRegex(texto, r"(?m)^\s*permissions\s*:\s*$",
                         "falta el bloque permissions")
        self.assertRegex(texto, r"(?m)^\s*contents\s*:\s*read\s*$",
                         "permissions no declara contents: read")
        self.assertRegex(texto, r"(?m)^\s*concurrency\s*:\s*$",
                         "falta el bloque concurrency")
        self.assertRegex(
            texto, r"(?m)^\s*cancel-in-progress\s*:\s*false\s*$",
            "concurrency no declara cancel-in-progress: false",
        )

    def test_11_job_y_acciones(self):
        """11. El job corre en ubuntu-latest con checkout y setup-python."""
        texto = _texto()
        self.assertRegex(texto, r"(?m)^\s*runs-on:\s*ubuntu-latest\s*$",
                         "el job no corre en ubuntu-latest")
        self.assertIn("actions/checkout@v4", texto,
                      "falta actions/checkout@v4")
        self.assertIn("actions/setup-python@v5", texto,
                      "falta actions/setup-python@v5")
        self.assertRegex(
            texto, r"(?m)^\s*python-version:\s*[\"']?3\.12[\"']?\s*$",
            "setup-python no usa la version 3.12",
        )


class TestValidador(unittest.TestCase):
    """El validador lee el YAML como arbol y rechaza los fallos de estructura."""

    def _validador(self):
        """Carga scripts/verificar_workflow.py como modulo (scripts no es paquete)."""
        import importlib.util
        ruta = RAIZ / "scripts" / "verificar_workflow.py"
        spec = importlib.util.spec_from_file_location("verificar_workflow", ruta)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo

    def test_12_el_validador_acepta_el_workflow_real(self):
        """12. El workflow real no da ningun problema al validador."""
        validador = self._validador()
        problemas = validador.comprobar(_texto())
        self.assertEqual(problemas, [],
                         "el validador ve: " + "; ".join(problemas))

    def test_13_una_indentacion_rota_se_detecta(self):
        """13. Una indentacion rota se detecta aqui, no en GitHub."""
        validador = self._validador()
        roto = _texto().replace(
            "      - name: Instalar Python 3.12",
            "       - name: Instalar Python 3.12",
        )
        self.assertNotEqual(roto, _texto(), "el texto de ejemplo no cambio")
        problemas = validador.comprobar(roto)
        self.assertTrue(problemas,
                        "una indentacion rota deberia dar problemas")

    def test_14_una_clave_repetida_se_detecta(self):
        """14. Una clave repetida se detecta en el validador."""
        validador = self._validador()
        roto = _texto().replace(
            "permissions:" + chr(10) + "  contents: read",
            "permissions:" + chr(10) + "  contents: read" + chr(10) + "  contents: write",
        )
        self.assertNotEqual(roto, _texto(), "el texto de ejemplo no cambio")
        problemas = validador.comprobar(roto)
        self.assertTrue(problemas,
                        "una clave repetida deberia dar problemas")

    def test_15_sin_working_directory_se_detecta(self):
        """15. El validador comprueba que el paso corre desde la raiz."""
        validador = self._validador()
        roto = _texto().replace("        working-directory: ." + chr(10), "")
        self.assertNotEqual(roto, _texto(), "el texto de ejemplo no cambio")
        problemas = validador.comprobar(roto)
        self.assertTrue(problemas,
                        "sin working-directory deberia dar problemas")
        self.assertTrue(
            any("raiz" in problema for problema in problemas),
            "el problema deberia hablar de la raiz del repo",
        )

class TestAscii(unittest.TestCase):
    """Los ficheros de la pieza son ASCII puro (D-042)."""

    def test_workflow_sin_tildes(self):
        self.assertFalse(any(byte > 127 for byte in RUTA.read_bytes()))

    def test_validador_sin_tildes(self):
        ruta = RAIZ / "scripts" / "verificar_workflow.py"
        self.assertFalse(any(byte > 127 for byte in ruta.read_bytes()))

    def test_test_sin_tildes(self):
        ruta = Path(__file__).resolve()
        self.assertFalse(any(byte > 127 for byte in ruta.read_bytes()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
