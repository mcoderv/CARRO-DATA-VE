"""
utilidades.py -- CARRO_DATA_VE

Funciones puras compartidas por las capas de calidad y de metricas.

Aqui viven las operaciones que mas de un modulo necesita y que no
corresponden a ninguna de las dos capas en concreto: normalizar texto,
convertir a numero, calcular una mediana o decidir si un vehiculo pertenece
a un modelo vigilado.

Reglas de este modulo:
- Funciones PURAS: sin red, sin disco, sin reloj. Sin efectos secundarios.
- Sin dependencias externas: solo la libreria estandar.
- Sin logica de negocio: decide COMPARAR, no QUE SIGNIFICA. Que un modelo
  este vigilado es una decision de configuracion (ver src/config.py).

Ref: docs/ARQUITECTURA.md seccion 5 (MAPA DE MODULOS).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Final, Iterable, Mapping, Sequence

try:  # Ejecucion normal: python -m src.main
    from src import config
except ImportError:  # Ejecucion directa: python src\\utilidades.py
    import config  # type: ignore[no-redef]

__all__ = [
    "normalizar_texto",
    "es_valor_ausente",
    "a_numero",
    "a_entero",
    "mediana",
    "coincide_modelo",
    "anio_de_slug",
]


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------

def normalizar_texto(valor: Any) -> str:
    """Normaliza un texto para poder compararlo.

    Recorta los extremos, colapsa espacios internos, elimina tildes y pasa a
    mayusculas. Es la base de TODAS las comparaciones del pipeline.

    Es necesario porque la fuente no es uniforme: hay marcas en mayusculas
    (JAC, BMW, MG, KTM) y modelos con distinta capitalizacion ('frontier
    pro', '320i', 'FJ Cruiser').

    Ejemplos:
        >>> normalizar_texto("  Toyota ")
        'TOYOTA'
        >>> normalizar_texto("Corolla Cross")
        'COROLLA CROSS'
        >>> normalizar_texto("José")
        'JOSE'
    """
    if valor is None:
        return ""
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip().upper()


# Valores que la fuente usa para representar "no hay dato".
# Importante: la API devuelve el STRING "None" (no un null) cuando falta la
# ciudad. Un `if not valor` normal NO lo detecta, porque "None" es truthy.
VALORES_AUSENTES: Final[frozenset[str]] = frozenset({
    "", "-", "--", "N/A", "NA", "NONE", "NULL", "SIN DATO", "S/D", "ND",
})


def es_valor_ausente(valor: Any) -> bool:
    """True si el valor representa "no hay dato".

    Cubre los tres casos que aparecen en la fuente:
      - None de verdad (null del JSON)
      - cadena vacia o solo espacios
      - el STRING "None" (que es truthy, por eso `if not valor` no sirve)
      - el string "-" (marcador de posicion vacia)

    Medido sobre /landing/catalog el 30-nov-2026: 8 vehiculos traen
    city_name = "None" y country_id = null. Los dos casos son la misma fila.
    """
    if valor is None:
        return True
    if isinstance(valor, str):
        return normalizar_texto(valor) in VALORES_AUSENTES
    return False


# ---------------------------------------------------------------------------
# Numeros
# ---------------------------------------------------------------------------

def a_numero(valor: Any) -> float | None:
    """Convierte un valor a float de forma tolerante. Devuelve None si no es numero.

    Acepta enteros, floats y cadenas con formato monetario:
        "1500"      -> 1500.0
        "$1.500"    -> 1500.0     (punto como separador de miles)
        "1.500,50"  -> 1500.5     (formato europeo)
        "1,500.50"  -> 1500.5     (formato anglosajon)
        "1,50"      -> 1.5        (coma decimal)
        "N/D"       -> None
    """
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)

    texto = re.sub(r"[^\d,.\-]", "", str(valor)).strip()
    if not texto or texto in {"-", ".", ","}:
        return None

    tiene_coma = "," in texto
    tiene_punto = "." in texto

    if tiene_coma and tiene_punto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif tiene_coma:
        partes = texto.split(",")
        if len(partes) == 2 and len(partes[1]) == 3:
            texto = texto.replace(",", "")   # "1,500" -> miles
        else:
            texto = texto.replace(",", ".")   # "1,50" -> decimal
    elif tiene_punto:
        # "1.500" o "1.234.567": punto como separador de miles
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", texto):
            texto = texto.replace(".", "")

    try:
        return float(texto)
    except ValueError:
        return None


def a_entero(valor: Any) -> int | None:
    """Convierte a entero. Devuelve None si no es un entero valido."""
    numero = a_numero(valor)
    if numero is None:
        return None
    return int(numero)


# ---------------------------------------------------------------------------
# Estadistica
# ---------------------------------------------------------------------------

def mediana(valores: Iterable[float]) -> float | None:
    """Mediana de una coleccion de numeros. Devuelve None si esta vacia.

    Con numero par de elementos, promedia los dos centrales.
    """
    datos = sorted(float(v) for v in valores)
    n = len(datos)
    if n == 0:
        return None
    centro = n // 2
    if n % 2 == 1:
        return datos[centro]
    return (datos[centro - 1] + datos[centro]) / 2.0


# ---------------------------------------------------------------------------
# Modelos vigilados
# ---------------------------------------------------------------------------

def coincide_modelo(
    vehiculo: Mapping[str, Any],
    marca: str,
    modelo: str,
    alias: Sequence[str] = (),
) -> bool:
    """True si el vehiculo pertenece al modelo vigilado indicado.

    La coincidencia es por IGUALDAD sobre el texto normalizado, nunca por
    subcadena. Motivo (medido sobre el catalogo real, 3.963 vehiculos):

        "corolla" contenido en model  ->  403 vehiculos
        model == "Corolla"             ->  292 vehiculos

    La diferencia son 111 vehiculos "Corolla Cross", que es un crossover
    distinto del sedán. Con subcadena, el conteo de Corolla quedaria inflado
    un 38% y la métrica que mas importa para el usuario seria falsa.

    Los `alias` permiten admitir formas alternativas declaradas de forma
    explicita (por ejemplo "Corolla 1.8" si mañana la fuente lo introduce).
    Un alias NO habilita subcadenas: sigue siendo coincidencia exacta.
    """
    if normalizar_texto(vehiculo.get("brand")) != normalizar_texto(marca):
        return False
    modelo_vehiculo = normalizar_texto(vehiculo.get("model"))
    aceptados = {normalizar_texto(modelo)}
    aceptados.update(normalizar_texto(a) for a in alias)
    return modelo_vehiculo in aceptados


# ---------------------------------------------------------------------------
# Slug
# ---------------------------------------------------------------------------

def anio_de_slug(slug: Any) -> int | None:
    """Extrae el año de un slug. Devuelve None si el slug no trae un año.

    Se usa en la regla R11 (el año del slug no coincide con el campo `year`).
    """
    coincidencia = config.PATRON_ANIO_SLUG.search(str(slug or ""))
    if not coincidencia:
        return None
    return int(coincidencia.group(1))


# ---------------------------------------------------------------------------
# Autoverificacion: python src\\utilidades.py
# ---------------------------------------------------------------------------

def _autoverificar() -> list[str]:
    """Comprueba las funciones puras con casos conocidos. Vacio = todo bien."""
    problemas: list[str] = []

    casos_texto = [
        ("  Toyota ", "TOYOTA"),
        ("corolla cross", "COROLLA CROSS"),
        ("José", "JOSE"),
        (None, ""),
        ("", ""),
        ("4Runner", "4RUNNER"),
    ]
    for entrada, esperado in casos_texto:
        obtenido = normalizar_texto(entrada)
        if obtenido != esperado:
            problemas.append(f"normalizar_texto({entrada!r}) = {obtenido!r}, esperado {esperado!r}")

    casos_numero = [
        (1500, 1500.0), (1500.0, 1500.0), ("1500", 1500.0),
        ("$1.500", 1500.0), ("1.500,50", 1500.5), ("1,500.50", 1500.5),
        ("1,50", 1.5), ("0", 0.0), (None, None), ("N/D", None), ("", None),
        ("abc", None), (True, None),
    ]
    for entrada, esperado in casos_numero:
        obtenido = a_numero(entrada)
        if esperado is None:
            if obtenido is not None:
                problemas.append(f"a_numero({entrada!r}) = {obtenido!r}, esperado None")
        elif obtenido is None or abs(obtenido - esperado) > 1e-6:
            problemas.append(f"a_numero({entrada!r}) = {obtenido!r}, esperado {esperado!r}")

    if a_entero("2020") != 2020:
        problemas.append("a_entero('2020') no devolvio 2020")
    if a_entero("2020.7") != 2020:
        problemas.append("a_entero('2020.7') no devolvio 2020")

    # Las constantes de config que se comparan contra texto normalizado
    # deben estar YA normalizadas: si no, la comparacion nunca casa.
    for valor in config.MODOS_VEHICULO:
        if valor != normalizar_texto(valor):
            problemas.append(
                "config.MODOS_VEHICULO contiene '" + str(valor) + "' sin normalizar: "
                "debe ir en mayusculas para que la comparacion con normalizar_texto() funcione"
            )

    casos_ausente = [
        (None, True), ("", True), ("   ", True), ("-", True),
        ("None", True), ("none", True), ("null", True), ("N/A", True),
        ("Toyota", False), (0, False), (5, False), ("0", False),
    ]
    for entrada, esperado in casos_ausente:
        obtenido = es_valor_ausente(entrada)
        if obtenido != esperado:
            problemas.append(f"es_valor_ausente({entrada!r}) = {obtenido}, esperado {esperado}")

    casos_mediana = [
        ([], None),
        ([5], 5.0),
        ([3, 1, 2], 2.0),
        ([4, 1, 3, 2], 2.5),
        ([10, 10], 10.0),
    ]
    for entrada, esperado in casos_mediana:
        obtenido = mediana(entrada)
        if esperado is None:
            if obtenido is not None:
                problemas.append(f"mediana({entrada}) = {obtenido!r}, esperado None")
        elif obtenido is None or abs(obtenido - esperado) > 1e-9:
            problemas.append(f"mediana({entrada}) = {obtenido!r}, esperado {esperado!r}")

    # Coincidencia de modelo: el caso que motiva la regla
    corolla = {"brand": "Toyota", "model": "Corolla"}
    corolla_cross = {"brand": "Toyota", "model": "Corolla Cross"}
    runner = {"brand": "Toyota", "model": "4Runner"}
    corolla_18 = {"brand": "Toyota", "model": "Corolla 1.8"}
    if not coincide_modelo(corolla, "Toyota", "Corolla"):
        problemas.append("coincide_modelo fallo con Corolla exacto")
    if coincide_modelo(corolla_cross, "Toyota", "Corolla"):
        problemas.append("coincide_modelo NO debe igualar Corolla Cross con Corolla")
    if not coincide_modelo(runner, "Toyota", "4Runner"):
        problemas.append("coincide_modelo fallo con 4Runner")
    if coincide_modelo(corolla_18, "Toyota", "Corolla"):
        problemas.append("coincide_modelo NO debe igualar 'Corolla 1.8' sin alias")
    if not coincide_modelo(corolla_18, "Toyota", "Corolla", alias=("Corolla 1.8",)):
        problemas.append("coincide_modelo fallo con alias explicito")
    # Un alias es una equivalencia EXPLICITA, no una subcadena:
    #   - habilita exactamente esa forma
    #   - y NO habilita formas mas largas que la contiene
    if not coincide_modelo(corolla_cross, "Toyota", "Corolla", alias=("Corolla Cross",)):
        problemas.append("un alias explicito deberia habilitar esa forma exacta")
    if coincide_modelo({"brand": "Toyota", "model": "Corolla 1.8 X"},
                        "Toyota", "Corolla", alias=("Corolla 1.8",)):
        problemas.append("un alias NO debe habilitar formas mas largas (subcadena)")

    # Slug
    casos_slug = [
        ("2024-toyota-sequoia-trd-pro", 2024),
        ("toyota-corolla-2019-abc123", 2019),
        ("vehiculo-sin-anio", None),
        (None, None),
    ]
    for entrada, esperado in casos_slug:
        obtenido = anio_de_slug(entrada)
        if obtenido != esperado:
            problemas.append(f"anio_de_slug({entrada!r}) = {obtenido!r}, esperado {esperado!r}")

    return problemas


def _imprimir() -> int:
    print("=" * 66)
    print(" CARRO_DATA_VE -- funciones puras de utilidades")
    print("=" * 66)
    print("")
    print("-- normalizar_texto --")
    for v in ("  Toyota ", "corolla cross", "JAC", "José", None):
        print(f"   {v!r:<22} -> {normalizar_texto(v)!r}")
    print("")
    print("-- config.MODOS_VEHICULO --")
    print("   " + str(sorted(config.MODOS_VEHICULO)) + "  (normalizado: " +
          str(all(v == normalizar_texto(v) for v in config.MODOS_VEHICULO)) + ")")
    print("")
    print("-- es_valor_ausente --")
    for v in (None, "", "  ", "-", "None", "none", "N/A", "Toyota"):
        print(f"   {v!r:<22} -> {es_valor_ausente(v)}")
    print("")
    print("-- a_numero --")
    for v in (1500, "1500", "$1.500", "1.500,50", "1,500.50", "1,50", "N/D"):
        print(f"   {v!r:<22} -> {a_numero(v)!r}")
    print("")
    print("-- mediana --")
    for v in ([], [5], [3, 1, 2], [4, 1, 3, 2]):
        print(f"   {str(v):<22} -> {mediana(v)!r}")
    print("")
    print("-- coincide_modelo (marca='Toyota', modelo='Corolla') --")
    for v in ("Corolla", "Corolla Cross", "Corolla 1.8", "4Runner"):
        print(f"   {v:<22} -> {coincide_modelo({'brand': 'Toyota', 'model': v}, 'Toyota', 'Corolla')}")
    print("")
    print("-- anio_de_slug --")
    for v in ("2024-toyota-sequoia-trd-pro", "toyota-corolla-2019-abc123", "sin-anio"):
        print(f"   {v:<28} -> {anio_de_slug(v)!r}")

    problemas = _autoverificar()
    print("")
    print("=" * 66)
    if problemas:
        print(f" UTILIDADES INVALIDAS -- {len(problemas)} problema(s):")
        for p in problemas:
            print(f"   - {p}")
        print("=" * 66)
        return 1
    print(" UTILIDADES OK -- todas las funciones puras se comportan como se espera")
    print("=" * 66)
    return 0


if __name__ == "__main__":
    raise SystemExit(_imprimir())
