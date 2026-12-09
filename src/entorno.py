"""
entorno.py -- CARRO_DATA_VE

Carga del archivo .env local para que el pipeline se pueda correr en el PC
del dueno sin exportar variables a mano.

Reglas de este modulo:
- Nunca imprime un valor de secreto: solo nombres de variables.
- El entorno REAL manda sobre el archivo. Si una variable ya existe en
  os.environ, el archivo no la pisa. Asi, en GitHub Actions (donde los 5
  secrets llegan ya como variables de entorno) el archivo no puede cambiar
  nada, y en local un .env viejo no puede pisar lo que exporto la consola.
- Si no hay archivo .env, no pasa nada y no es un error: en CI no hay.
- Dos backends: python-dotenv si esta instalado; si no, un parser propio
  con la libreria estandar. Solo se diferencian en la sintaxis exotica
  (un valor de varias lineas entre comillas); para un .env de lineas
  "CLAVE=valor" los dos hacen lo mismo.

Se ejecuta solo (python src/entorno.py) para imprimir su estado y
autoverificarse.

Ref: docs/ARQUITECTURA.md seccion 9 (CONFIGURACION), decision D-034.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Optional, Tuple

__all__ = [
    "ResultadoCarga",
    "parsear_env",
    "cargar_env",
    "ruta_env_por_defecto",
    "dotenv_disponible",
]


# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
"""Raiz del repositorio: el padre del directorio que contiene este archivo."""

NOMBRE_ARCHIVO: Final[str] = ".env"
"""Nombre del archivo local de credenciales."""

VARIABLE_RUTA: Final[str] = "CARRO_ENV_FILE"
"""Variable de entorno que permite apuntar a otro archivo .env."""

ORIGEN_ENTORNO: Final[str] = "entorno"
ORIGEN_ARCHIVO: Final[str] = "archivo .env"

BACKEND_DOTENV: Final[str] = "python-dotenv"
BACKEND_PROPIO: Final[str] = "parser propio"

COMENTARIO: Final[str] = "#"
"""Marca de comentario en un archivo .env."""


# ---------------------------------------------------------------------------
# Resultado
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ResultadoCarga:
    """Que paso al cargar el .env. Solo nombres de variables, nunca valores."""

    ruta: Path
    existe: bool
    backend: str
    cargadas: Tuple[str, ...] = ()
    respetadas: Tuple[str, ...] = ()
    omitidas: Tuple[str, ...] = ()

    def origen_de(self, nombre: str) -> str:
        """De donde salio el valor de una variable: entorno o archivo .env.

        Devuelve una cadena vacia si la variable no venia de ninguno de los
        dos sitios (por ejemplo, si la exporto la consola antes de arrancar).
        """
        if nombre in self.cargadas:
            return ORIGEN_ARCHIVO
        if nombre in self.respetadas:
            return ORIGEN_ENTORNO
        return ""


# ---------------------------------------------------------------------------
# Parser propio
# ---------------------------------------------------------------------------

def _sin_comentario_final(valor: str) -> str:
    """Quita el comentario de cola de un valor sin comillas.

    "1 # nota" se queda en "1". Solo se corta cuando el # va precedido de
    espacio: un valor con un # legitimo (una clave con numero de telefono,
    por ejemplo) no se toca.
    """
    for marca in (" #", "\t#"):
        pos = valor.find(marca)
        if pos >= 0:
            return valor[:pos].rstrip()
    return valor


def _parsear_lineas(texto: str) -> Tuple[dict, Tuple[str, ...]]:
    """Parser propio del formato .env.

    Devuelve (variables, lineas_omitidas). Acepta "CLAVE=valor",
    "CLAVE=\"valor\"", "CLAVE='valor'", el prefijo "export ", comentarios
    con #, lineas vacias, BOM y finales de linea CRLF. Una linea sin "=" se
    omite y se reporta. Un valor entre comillas se toma tal cual, sin
    procesar escapes: es lo que hace python-dotenv con las comillas
    simples, y aqui no hace falta mas.
    """
    variables: dict = {}
    omitidas: list = []
    limpio = texto.lstrip("\ufeff")
    for numero, linea in enumerate(limpio.splitlines(), 1):
        actual = linea.strip()
        if not actual or actual.startswith(COMENTARIO):
            continue
        if actual.lower().startswith("export "):
            actual = actual[len("export "):].strip()
        if "=" not in actual:
            omitidas.append(f"linea {numero}")
            continue
        clave, _, valor = actual.partition("=")
        clave = clave.strip()
        if not clave:
            omitidas.append(f"linea {numero}")
            continue
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in ("'", '"'):
            valor = valor[1:-1]
        else:
            valor = _sin_comentario_final(valor)
        variables[clave] = valor
    return variables, tuple(omitidas)


def parsear_env(texto: str) -> dict:
    """Convierte el texto de un .env en un diccionario. Funcion pura.

    No toca os.environ ni el disco: solo transforma texto.
    """
    variables, _ = _parsear_lineas(texto)
    return variables


# ---------------------------------------------------------------------------
# Backends
# ---------------------------------------------------------------------------

def dotenv_disponible() -> bool:
    """True si el paquete python-dotenv se puede importar."""
    try:
        import dotenv  # noqa: F401
    except Exception:
        return False
    return True


def _leer_con_dotenv(ruta: Path) -> dict:
    """Lee el archivo con python-dotenv, sin tocar el entorno.

    dotenv_values() devuelve los valores sin exportarlos, asi que el
    control de "no pisar lo que ya existe" sigue siendo nuestro.
    """
    try:
        from dotenv import dotenv_values
    except ImportError as error:
        raise ImportError(
            "python-dotenv no esta instalado: pip install python-dotenv"
        ) from error
    valores = dotenv_values(ruta)
    return {clave: ("" if valor is None else str(valor))
            for clave, valor in valores.items()}


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------

def ruta_env_por_defecto() -> Path:
    """Ruta del .env local: la raiz del repositorio.

    Se puede cambiar con la variable de entorno CARRO_ENV_FILE, que es lo
    que usa el banco de pruebas para apuntar a un archivo temporal.
    """
    personalizada = os.environ.get(VARIABLE_RUTA, "").strip()
    if personalizada:
        return Path(personalizada).expanduser()
    return RAIZ / NOMBRE_ARCHIVO


def cargar_env(ruta: Optional[Path] = None, *,
               sobreescribir: bool = False,
               usar_dotenv: Optional[bool] = None) -> ResultadoCarga:
    """Carga el archivo .env en os.environ.

    - No pisa variables que ya existen, salvo que sobreescribir=True.
    - Si el archivo no existe, devuelve un resultado con existe=False y no
      lanza ninguna excepcion: en GitHub Actions no hay archivo.
    - usar_dotenv: None = automatico (python-dotenv si esta instalado),
      True = obliga a python-dotenv, False = obliga el parser propio.
    """
    destino = ruta_env_por_defecto() if ruta is None else Path(ruta)
    if usar_dotenv is None:
        backend = BACKEND_DOTENV if dotenv_disponible() else BACKEND_PROPIO
    elif usar_dotenv:
        backend = BACKEND_DOTENV
    else:
        backend = BACKEND_PROPIO

    if not destino.is_file():
        return ResultadoCarga(destino, False, backend)

    omitidas: Tuple[str, ...] = ()
    if backend == BACKEND_DOTENV:
        variables = _leer_con_dotenv(destino)
    else:
        texto = destino.read_text(encoding="utf-8", errors="replace")
        variables, omitidas = _parsear_lineas(texto)

    cargadas: list = []
    respetadas: list = []
    for clave, valor in variables.items():
        if clave in os.environ and not sobreescribir:
            respetadas.append(clave)
            continue
        os.environ[clave] = valor
        cargadas.append(clave)

    return ResultadoCarga(destino, True, backend,
                           tuple(cargadas), tuple(respetadas), omitidas)


# ---------------------------------------------------------------------------
# Auto-verificacion: python src\entorno.py
# ---------------------------------------------------------------------------

def _autoverificar() -> list:
    """Comprueba el parser y el cargador sin dejar nada en el entorno.

    Devuelve la lista de problemas encontrados (vacia si todo esta bien).
    """
    problemas: list = []

    if parsear_env("A=1\nB=2\n") != {"A": "1", "B": "2"}:
        problemas.append("el parser no lee lineas simples")

    if parsear_env("# comentario\n\nA=1\n") != {"A": "1"}:
        problemas.append("el parser no ignora comentarios ni lineas vacias")

    if parsear_env('A="con espacio"\n') != {"A": "con espacio"}:
        problemas.append("el parser no quita las comillas dobles")

    if parsear_env("A='otro valor'\n") != {"A": "otro valor"}:
        problemas.append("el parser no quita las comillas simples")

    if parsear_env("export A=1\n") != {"A": "1"}:
        problemas.append("el parser no acepta el prefijo export")

    if parsear_env("A=1 # nota\n") != {"A": "1"}:
        problemas.append("el parser no quita el comentario de cola")

    if parsear_env("A=1\r\nB=2\r\n") != {"A": "1", "B": "2"}:
        problemas.append("el parser no aguanta finales CRLF")

    if parsear_env("\ufeffA=1\n") != {"A": "1"}:
        problemas.append("el parser no quita el BOM")

    if parsear_env("A=1\nsin_igual\n") != {"A": "1"}:
        problemas.append("el parser no ignora las lineas sin igual")

    if parsear_env("A=\n") != {"A": ""}:
        problemas.append("el parser no acepta un valor vacio")

    # Carga sobre un archivo temporal, con el entorno real intacto.
    import tempfile

    CLAVES_DE_PRUEBA = ("CARRO_TEST_ENTORNO",)

    guardado = {clave: os.environ.get(clave) for clave in CLAVES_DE_PRUEBA}
    try:
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / ".env"
            archivo.write_text("CARRO_TEST_ENTORNO=del_archivo\n", encoding="utf-8")
            os.environ.pop("CARRO_TEST_ENTORNO", None)
            resultado = cargar_env(archivo, usar_dotenv=False)
            if os.environ.get("CARRO_TEST_ENTORNO") != "del_archivo":
                problemas.append("la carga no pone la variable en el entorno")
            if "CARRO_TEST_ENTORNO" not in resultado.cargadas:
                problemas.append("la carga no reporta la variable como cargada")

            # El entorno real manda: no se pisa lo que ya estaba.
            os.environ["CARRO_TEST_ENTORNO"] = "del_entorno"
            segunda = cargar_env(archivo, usar_dotenv=False)
            if os.environ.get("CARRO_TEST_ENTORNO") != "del_entorno":
                problemas.append("la carga pisa una variable que ya existia")
            if "CARRO_TEST_ENTORNO" not in segunda.respetadas:
                problemas.append("la carga no reporta la variable como respetada")

        # Un archivo que no existe no es un error.
        ausente = cargar_env(Path(carpeta) / "no_existe.env", usar_dotenv=False)
        if ausente.existe:
            problemas.append("la carga dice que existe un archivo inexistente")
    finally:
        for clave, valor in guardado.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor

    return problemas


def _imprimir() -> int:
    """Muestra el estado de la carga local y devuelve el codigo de salida."""
    print("=" * 66)
    print(" CARRO_DATA_VE -- carga del entorno local (.env)")
    print("=" * 66)

    resultado = cargar_env()

    print("\n")
    print("-- Archivo --")
    print(f"   {'Ruta':<28} {resultado.ruta}")
    print(f"   {'Existe':<28} {'si' if resultado.existe else 'no'}")
    print(f"   {'Backend':<28} {resultado.backend}")
    print(f"   {'Variables leidas':<28} "
          f"{len(resultado.cargadas) + len(resultado.respetadas)}")
    print(f"   {'Puestas en el entorno':<28} {len(resultado.cargadas)}")
    print(f"   {'Respetadas (ya estaban)':<28} {len(resultado.respetadas)}")
    if resultado.omitidas:
        print(f"   {'Lineas omitidas':<28} {', '.join(resultado.omitidas[:6])}")
    if resultado.cargadas:
        print(f"   {'Traidas del archivo':<28} {', '.join(resultado.cargadas)}")
    if resultado.respetadas:
        print(f"   {'Ya estaban en el entorno':<28} {', '.join(resultado.respetadas)}")

    if not resultado.existe:
        print("\n")
        print("   Sin archivo .env: se usan las variables del entorno.")
        print("   En GitHub Actions los 5 secrets llegan asi. Es lo normal.")

    problemas = _autoverificar()

    print("\n")
    print("=" * 66)
    if problemas:
        print(f" ENTORNO INVALIDO -- {len(problemas)} problema(s):")
        for problema in problemas:
            print(f"   - {problema}")
        print("=" * 66)
        return 1
    print(" ENTORNO OK -- el parser y el cargador se comportan")
    print("=" * 66)
    return 0


if __name__ == "__main__":
    raise SystemExit(_imprimir())
