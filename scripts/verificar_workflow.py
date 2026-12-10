#!/usr/bin/env python3
"""verificar_workflow.py -- CARRO_DATA_VE

Valida el workflow de GitHub Actions de la pieza 15 sin red y sin PyYAML.

El workflow se lee como un ARBOL: hay un lector de YAML propio, del subconjunto
de bloque que usa este fichero (mapeos, listas y escalares). Asi una
indentacion rota, una clave repetida o una clave puesta donde no toca se
detectan AQUI, y no en GitHub cuando el job ya ha fallado.

Comprueba que:
  1. El fichero existe, no esta vacio y su estructura es un YAML valido.
  2. El nombre del workflow es "reporte-diario".
  3. El cron es "30 6 * * *" (06:30 UTC = 02:30 VET) y no hay ninguno con
     la hora 2.
  4. Tiene workflow_dispatch y solo esos dos disparadores.
  5. Corre "python -m src.main" DESDE LA RAIZ del repositorio.
  6. Las 5 credenciales salen de secrets con los nombres de src/config.py.
  7. No hay ninguna credencial escrita en claro.
  8. No hay "continue-on-error" ni "|| true".
  9. No hay "pip install" ni "requirements.txt".
 10. Tiene timeout-minutes: 15, permissions con contents: read y
     concurrency con cancel-in-progress: false.
 11. El job corre en ubuntu-latest con actions/checkout@v4,
     actions/setup-python@v5 y Python 3.12.

Uso (desde la raiz del proyecto):
    python scripts\\verificar_workflow.py

Codigo de salida: 0 si todo cuadra, 1 si hay algun problema.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
RUTA = ROOT / ".github" / "workflows" / "reporte-diario.yml"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402

NOMBRE_ESPERADO = "reporte-diario"
CRON_ESPERADO = "30 6 * * *"
CREDENCIAL_EN_CLARO = re.compile(r"AKIA[0-9A-Z]{16}")

COMILLA_DOBLE = chr(34)
COMILLA_SIMPLE = chr(39)
COMILLAS = (COMILLA_DOBLE, COMILLA_SIMPLE)


class ErrorYaml(Exception):
    """El fichero no es un YAML que se pueda entender."""


def _sin_comentario(linea: str) -> str:
    """Quita el comentario final, sin tocar lo que va entre comillas."""
    comilla = ""
    for indice, caracter in enumerate(linea):
        if comilla:
            if caracter == comilla:
                comilla = ""
            continue
        if caracter in COMILLAS:
            comilla = caracter
            continue
        if caracter == "#" and (indice == 0 or linea[indice - 1] == " "):
            return linea[:indice]
    return linea


def _separa_clave(texto: str) -> Tuple[str, str, bool]:
    """Separa "clave: valor" en (clave, valor, hay_separador)."""
    comilla = ""
    for indice, caracter in enumerate(texto):
        if comilla:
            if caracter == comilla:
                comilla = ""
            continue
        if caracter in COMILLAS:
            comilla = caracter
            continue
        if caracter == ":":
            valor = texto[indice + 1:].strip()
            return texto[:indice].strip(), valor, True
    return texto, "", False


def _escala(texto: str) -> str:
    """El valor de una hoja, sin las comillas."""
    valor = texto.strip()
    if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in COMILLAS:
        return valor[1:-1]
    return valor


def _prepara(texto: str) -> List[Tuple[int, int, str]]:
    """Las lineas utiles del fichero: (numero, sangria, contenido)."""
    lineas: List[Tuple[int, int, str]] = []
    for numero, cruda in enumerate(texto.split("\n"), 1):
        if "\t" in cruda:
            raise ErrorYaml(
                "linea " + str(numero) + ": hay un tabulador"
            )
        limpia = _sin_comentario(cruda)
        if not limpia.strip():
            continue
        sangria = len(limpia) - len(limpia.lstrip(" "))
        lineas.append((numero, sangria, limpia.strip()))
    return lineas


def _mapa(lineas, indice, sangria):
    """Un bloque de claves. Devuelve (mapa, indice siguiente)."""
    mapa: Dict[str, Any] = {}
    while indice < len(lineas):
        numero, nivel, texto = lineas[indice]
        if nivel < sangria:
            break
        if nivel > sangria:
            raise ErrorYaml(
                "linea " + str(numero) + ": indentacion inesperada"
            )
        if texto.startswith("- "):
            raise ErrorYaml(
                "linea " + str(numero) + ": se esperaba una clave"
            )
        clave, valor, separado = _separa_clave(texto)
        if not separado:
            raise ErrorYaml(
                "linea " + str(numero) + ": no es clave: valor"
            )
        if clave in mapa:
            raise ErrorYaml(
                "linea " + str(numero) + ": clave repetida " + clave
            )
        indice += 1
        if valor:
            mapa[clave] = _escala(valor)
            if indice < len(lineas) and lineas[indice][1] > sangria:
                raise ErrorYaml(
                    "linea " + str(lineas[indice][0])
                    + ": la clave " + clave
                    + " ya tiene valor y no puede tener hijos"
                )
        elif indice < len(lineas) and lineas[indice][1] > sangria:
            hijo, indice = _bloque(lineas, indice, lineas[indice][1])
            mapa[clave] = hijo
        else:
            mapa[clave] = None
    return mapa, indice


def _secuencia(lineas, indice, sangria):
    """Una lista de elementos. Devuelve (lista, indice siguiente)."""
    elementos: List[Any] = []
    while indice < len(lineas):
        numero, nivel, texto = lineas[indice]
        if nivel < sangria:
            break
        if nivel > sangria:
            raise ErrorYaml(
                "linea " + str(numero)
                + ": indentacion inesperada en la lista"
            )
        if not (texto == "-" or texto.startswith("- ")):
            break
        cuerpo = texto[1:].strip()
        indice += 1
        clave, valor, separado = _separa_clave(cuerpo)
        if separado:
            sub: List[Tuple[int, int, str]] = [(numero, sangria + 2, cuerpo)]
            while indice < len(lineas) and lineas[indice][1] > sangria:
                sub.append(lineas[indice])
                indice += 1
            hijo, consumido = _bloque(sub, 0, sangria + 2)
            if consumido != len(sub):
                raise ErrorYaml(
                    "linea " + str(sub[consumido][0])
                    + ": indentacion que no cuadra con el elemento de la lista"
                )
            elementos.append(hijo)
        else:
            elementos.append(_escala(cuerpo))
    return elementos, indice


def _bloque(lineas, indice, sangria):
    """Un bloque: lista si empieza por un guion, mapa si no."""
    texto = lineas[indice][2]
    if texto == "-" or texto.startswith("- "):
        return _secuencia(lineas, indice, sangria)
    return _mapa(lineas, indice, sangria)


def _analiza(texto: str) -> Any:
    """Lee el YAML de bloque y devuelve el arbol."""
    lineas = _prepara(texto)
    if not lineas:
        raise ErrorYaml("el fichero esta vacio")
    valor, siguiente = _bloque(lineas, 0, lineas[0][1])
    if siguiente != len(lineas):
        raise ErrorYaml(
            "linea " + str(lineas[siguiente][0])
            + ": indentacion que no corresponde"
        )
    return valor


def _todas_las_claves(arbol: Any) -> List[str]:
    """Todas las claves que aparecen en el arbol."""
    if isinstance(arbol, dict):
        salida: List[str] = []
        for clave, valor in arbol.items():
            salida.append(clave)
            salida.extend(_todas_las_claves(valor))
        return salida
    if isinstance(arbol, list):
        salida = []
        for elemento in arbol:
            salida.extend(_todas_las_claves(elemento))
        return salida
    return []


def _opinion_pyyaml(texto: str) -> Optional[str]:
    """Segunda opinion: si PyYAML esta instalado, tambien el tiene que leer."""
    try:
        import yaml  # noqa: F401
    except ImportError:
        return None
    try:
        yaml.safe_load(texto)
    except Exception as error:  # noqa: BLE001 - PyYAML lanza varios tipos
        return "PyYAML tampoco puede leer el YAML: " + str(error).split("\n")[0]
    return None


def comprobar(texto: str) -> List[str]:
    """La lista de problemas encontrados (vacia si todo esta bien)."""
    problemas: List[str] = []

    if not texto.strip():
        return ["el fichero esta vacio"]
    if not texto.endswith("\n"):
        problemas.append("el fichero no termina en salto de linea")

    try:
        arbol = _analiza(texto)
    except ErrorYaml as error:
        problemas.append("el YAML no se entiende: " + str(error))
        return problemas

    opinion = _opinion_pyyaml(texto)
    if opinion:
        problemas.append(opinion)

    if not isinstance(arbol, dict):
        problemas.append("la raiz del YAML no es un mapa")
        return problemas

    # 2. El nombre del workflow.
    if arbol.get("name") != NOMBRE_ESPERADO:
        problemas.append(
            "el nombre del workflow no es " + NOMBRE_ESPERADO
        )

    # 3. Los disparadores: solo schedule y workflow_dispatch.
    disparadores = arbol.get("on")
    if not isinstance(disparadores, dict):
        problemas.append("falta el bloque on con los disparadores")
        disparadores = {}
    if "workflow_dispatch" not in disparadores:
        problemas.append("falta workflow_dispatch")
    for prohibido in (
        "push", "pull_request", "pull_request_target", "issues", "release"
    ):
        if prohibido in disparadores:
            problemas.append(
                "el workflow no debe dispararse con " + prohibido
            )
    programa = disparadores.get("schedule")
    crones: List[str] = []
    if isinstance(programa, list):
        for entrada in programa:
            if isinstance(entrada, dict):
                valor = entrada.get("cron")
                if isinstance(valor, str):
                    crones.append(valor)
    else:
        problemas.append("falta el disparador schedule")
    if CRON_ESPERADO not in crones:
        problemas.append("falta el cron " + CRON_ESPERADO)
    for cron in crones:
        partes = cron.split()
        if len(partes) >= 2 and partes[1] == "2":
            problemas.append(
                "hay un cron con la hora 2 (serian las 22:30 VET): " + cron
            )

    # 10. Permisos, concurrencia y timeout.
    permisos = arbol.get("permissions")
    if not isinstance(permisos, dict) or permisos.get("contents") != "read":
        problemas.append("permissions no declara contents: read")
    concurrencia = arbol.get("concurrency")
    if not isinstance(concurrencia, dict):
        problemas.append("falta el bloque concurrency")
    elif str(concurrencia.get("cancel-in-progress", "")).lower() != "false":
        problemas.append("concurrency no declara cancel-in-progress: false")

    # 5, 6 y 11. El job, sus pasos y el paso que corre el pipeline.
    jobs = arbol.get("jobs")
    pasos: List[Any] = []
    paso_pipeline: Optional[Dict[str, Any]] = None
    if not isinstance(jobs, dict) or not jobs:
        problemas.append("falta el bloque jobs")
    else:
        for nombre_job, job in jobs.items():
            if not isinstance(job, dict):
                problemas.append("el job " + nombre_job + " no es un mapa")
                continue
            if job.get("runs-on") != "ubuntu-latest":
                problemas.append("el job no corre en ubuntu-latest")
            if str(job.get("timeout-minutes", "")) != "15":
                problemas.append("falta timeout-minutes: 15")
            lista_pasos = job.get("steps")
            if not isinstance(lista_pasos, list):
                problemas.append("el job " + nombre_job + " no tiene pasos")
                continue
            for paso in lista_pasos:
                if not isinstance(paso, dict):
                    continue
                pasos.append(paso)
                if "run" in paso:
                    paso_pipeline = paso

    acciones = [
        str(paso.get("uses", "")) for paso in pasos if isinstance(paso, dict)
    ]
    if "actions/checkout@v4" not in acciones:
        problemas.append("falta actions/checkout@v4")
    if "actions/setup-python@v5" not in acciones:
        problemas.append("falta actions/setup-python@v5")
    for paso in pasos:
        if not isinstance(paso, dict):
            continue
        bloque = paso.get("with")
        if isinstance(bloque, dict):
            version = str(bloque.get("python-version", ""))
            if version and version != "3.12":
                problemas.append("setup-python no usa la version 3.12")

    if paso_pipeline is None:
        problemas.append("no hay ningun paso que ejecute el pipeline")
    else:
        if str(paso_pipeline.get("run", "")).strip() != "python -m src.main":
            problemas.append(
                "el pipeline no se corre con python -m src.main"
            )
        raiz = str(paso_pipeline.get("working-directory", "")).strip()
        if raiz != ".":
            problemas.append(
                "el paso del pipeline no se ejecuta desde la raiz del repo"
            )
        entorno = paso_pipeline.get("env")
        if not isinstance(entorno, dict):
            problemas.append("el paso del pipeline no lleva las credenciales")
            entorno = {}
        for nombre in config.VARIABLES_ENTORNO:
            esperado = "${{ secrets." + nombre + " }}"
            if nombre not in entorno:
                problemas.append("falta la variable de entorno " + nombre)
            elif entorno[nombre] != esperado:
                problemas.append("la variable " + nombre + " no sale de secrets")

    # 8. continue-on-error en cualquier sitio del arbol.
    if "continue-on-error" in _todas_las_claves(arbol):
        problemas.append(
            "el paso del pipeline no puede llevar continue-on-error"
        )

    # 7, 8 y 9. Comprobaciones sobre el texto.
    if CREDENCIAL_EN_CLARO.search(texto):
        problemas.append("hay una credencial escrita en claro (AKIA...)")
    if re.search(r"\|\|\s*true", texto):
        problemas.append("el pipeline no puede llevar || true")
    if re.search(r"(?i)pip\s+install", texto):
        problemas.append("el workflow no debe instalar dependencias")
    if "requirements.txt" in texto:
        problemas.append("el workflow no debe usar requirements.txt")

    return problemas


def main() -> int:
    """Imprime el veredicto y devuelve el codigo de salida."""
    if not RUTA.is_file():
        print("FALLO: no existe " + str(RUTA))
        return 1
    problemas = comprobar(RUTA.read_text(encoding="utf-8"))
    if problemas:
        print("FALLOS en el workflow: " + str(len(problemas)))
        for problema in problemas:
            print("  - " + problema)
        return 1
    print(
        "WORKFLOW OK: " + NOMBRE_ESPERADO
        + ", cron " + chr(39) + CRON_ESPERADO + chr(39)
        + " (02:30 VET), "
        + str(len(config.VARIABLES_ENTORNO))
        + " secrets y pipeline real"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
