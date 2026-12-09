#!/usr/bin/env python3
"""
verificar_todo.py -- CARRO_DATA_VE

Un solo comando para comprobar el proyecto entero.

Corre, en este orden:

    1. src/config.py                    la configuracion es coherente consigo misma
    2. src/entorno.py                   el cargador del .env local funciona sin tocar el entorno
    3. src/utilidades.py                las funciones puras se comportan
    4. src/extracto/cliente_api.py      el cliente HTTP funciona sin red
    5. src/extracto/fuentes.py          las fuentes devuelven la respuesta verbatim
    6. src/calidad/reglas.py            las 14 reglas de calidad se comportan
    7. src/calidad/evaluador.py         el veredicto por vehiculo es correcto
    8. src/metricas/diarias.py          las metricas diarias se calculan sin red
    9. src/metricas/presencia.py        la presencia se calcula sin red
   10. tests/                           la suite de pruebas pasa entera
   11. scripts/verificar_coherencia.py  los documentos y el codigo coinciden

Ninguno necesita red ni credenciales. El codigo de salida es 0 si todo esta
bien y 1 si algun chequeo falla. Si algo falla, se imprime la salida completa
de ese chequeo; si todo pasa, solo el resumen.

Este script NO sustituye a los modulos: es un corredor. Cada modulo sigue
pudiendo validarse por separado, porque cada pieza del pipeline tiene que
poder probarse sola (docs/PENDIENTE.md).

Uso (desde la raiz del proyecto):
    python scripts\\verificar_todo.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Final

ROOT = Path(__file__).resolve().parent.parent

CHEQUEOS: Final[tuple[tuple[str, str, str, tuple[str, ...]], ...]] = (
    ("config", "src/config.py",
     "la configuracion es coherente consigo misma", ()),
    ("entorno", "src/entorno.py",
     "el cargador del .env local funciona sin tocar el entorno", ()),
    ("utilidades", "src/utilidades.py",
     "las funciones puras se comportan", ()),
    ("cliente_api", "src/extracto/cliente_api.py",
     "el cliente HTTP funciona sin red", ()),
    ("fuentes", "src/extracto/fuentes.py",
     "las fuentes devuelven la respuesta verbatim", ()),
    ("reglas", "src/calidad/reglas.py",
     "las 14 reglas de calidad se comportan", ()),
    ("evaluador", "src/calidad/evaluador.py",
     "el veredicto por vehiculo es correcto", ()),
    ("metricas", "src/metricas/diarias.py",
     "las metricas diarias se calculan sin red", ()),
    ("presencia", "src/metricas/presencia.py",
     "la presencia se calcula sin red", ()),
    ("tests", "tests",
     "la suite de pruebas pasa entera",
     ("-m", "unittest", "discover", "-s", "tests")),
    ("coherencia", "scripts/verificar_coherencia.py",
     "los documentos y el codigo coinciden", ()),
)
"""Los chequeos, en orden.

Cada uno es (nombre, ruta, descripcion, argumentos). Con argumentos vacios la
ruta es un script que se ejecuta con el interprete del runner; con argumentos,
es un comando de modulo (la suite de pruebas)."""

MARCAS: Final[tuple[str, ...]] = ("RESULTADO:", "OK --", "INVALID", "FALLO")
"""Subcadenas que identifican la linea de veredicto de un chequeo."""


def ejecutar(ruta: str, argumentos: tuple[str, ...] = ()) -> tuple[int, str]:
    """Corre un chequeo. Devuelve (codigo de salida, salida completa).

    Un chequeo puede ser un script (una ruta a un fichero) o un comando de
    modulo (la suite de pruebas: `python -m unittest discover -s tests`).
    """
    destino = ROOT / ruta
    interprete = sys.executable or "python"
    if argumentos:
        if not destino.exists():
            return 1, f"no existe: {ruta}"
        comando = [interprete, *argumentos]
    else:
        if not destino.is_file():
            return 1, f"el archivo no existe: {ruta}"
        comando = [interprete, str(destino)]
    try:
        proceso = subprocess.run(
            comando,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as error:
        return 1, f"no se pudo ejecutar {ruta}: {error}"
    salida = (proceso.stdout or "") + (proceso.stderr or "")
    return proceso.returncode, salida


def veredicto(salida: str) -> str:
    """La linea que resume el chequeo: la ultima con una marca conocida."""
    lineas = salida.splitlines()
    for linea in reversed(lineas):
        if any(marca in linea for marca in MARCAS):
            return linea.strip()
    for linea in reversed(lineas):
        if linea.strip():
            return linea.strip()
    return "(sin salida)"


def main() -> int:
    print("=" * 78)
    print(" VERIFICACION COMPLETA -- CARRO_DATA_VE")
    print("=" * 78)
    print()

    resultados: list[tuple[str, str, int, str]] = []
    for nombre, ruta, descripcion, argumentos in CHEQUEOS:
        codigo, salida = ejecutar(ruta, argumentos)
        resultados.append((nombre, descripcion, codigo, salida))
        if codigo == 0:
            print(f" [ OK ] {nombre:<12} {veredicto(salida)}")
        else:
            print(f"[FALLO] {nombre:<12} {descripcion} (codigo {codigo})")

    fallos = [r for r in resultados if r[2] != 0]

    if fallos:
        print()
        print("--- salida de los chequeos que fallaron ---")
        for nombre, _descripcion, _codigo, salida in fallos:
            print()
            print(f"### {nombre}")
            print(salida.rstrip())

    print()
    print("=" * 78)
    print(f" RESUMEN: {len(resultados)} chequeos | "
          f"{len(resultados) - len(fallos)} correctos | {len(fallos)} fallos")
    if fallos:
        print(" ALGO FALLO: no se hace commit hasta resolverlo.")
    else:
        print(" Todo en orden. Se puede hacer commit.")
    print("=" * 78)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
