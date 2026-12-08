# -*- coding: utf-8 -*-
"""Reglas de calidad R01-R14 (catalogo `rules_v2`) - CARRO_DATA_VE.

Especificacion: docs/REGLAS-CALIDAD.md (aprobada y congelada).
Umbrales y constantes: src/config.py. Utilidades: src/utilidades.py.

CONTRATO con calidad/evaluador.py (pieza 6)
-------------------------------------------
Reglas por vehiculo (12): firma de funcion pura

    REGLA = (vehiculo_normalizado, config) -> ReglaResultado

    ReglaResultado (NamedTuple):
        codigo:   str          # "R03"
        nivel:    str          # "error" | "advertencia"
        activada: bool
        detalle:  str | None   # razon concreta, para depurar

Reglas de LOTE (R02 y R12): NO son por vehiculo. El propio doc lo dice
para R02 ("se evalua despues de la extraccion, como verificacion de
integridad del lote") y R12 necesita comparar vehiculos entre si. Su firma:

    REGLA_LOTE = (lote, config) -> dict[str, ReglaResultado]

La clave del diccionario es el `id` (como texto) de cada vehiculo del lote;
solo entran los vehiculos afectados. Un vehiculo sin entrada en ese mapa no
activo la regla de lote. Asi el evaluador (pieza 6) puede mapear por vehiculo
igual que con las reglas individuales.

REGISTRY
--------
Tupla ordenada de 14 entradas (codigo, nivel, funcion), en orden R01..R14.
El nivel vive en la entrada del REGISTRY: es la fuente autoritativa. Cada
funcion devuelve ademas su nivel en ReglaResultado.nivel, y la
autoverificacion comprueba que coinciden (no puede haber divergencia
silenciosa entre registro y funcion). La version sale de
config.VERSION_REGLAS ("rules_v2") y se graba en cada reporte.

Todas las funciones son PURAS: sin red, sin disco, sin reloj propio. Los
umbrales (anio, precio, pais, tipos) se leen de `config`, nunca literales.
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

if __package__ in (None, ""):  # ejecucion directa: python src/calidad/reglas.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src import config
from src import utilidades as ut

NIVEL_ERROR: str = "error"
NIVEL_ADVERTENCIA: str = "advertencia"


class ReglaResultado(NamedTuple):
    """Resultado de evaluar una regla contra un vehiculo (o contra un lote)."""

    codigo: str
    nivel: str
    activada: bool
    detalle: Optional[str] = None  # siempre str (o None); R02/R12 devuelven un
    # dict de ReglaResultado y cada uno lleva su detalle como str


def _campo(vehiculo: Dict[str, Any], nombre: str) -> Any:
    """Lee un campo tolerando que falte la clave."""
    return vehiculo.get(nombre) if isinstance(vehiculo, dict) else None


def _texto(valor: Any) -> str:
    """Texto recortado para comparaciones de presencia (R01/R05/R07)."""
    return "" if valor is None else str(valor).strip()


# ---------------------------------------------------------------------------
# Reglas por vehiculo (12)
# ---------------------------------------------------------------------------

def r01_identidad_ausente(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R01 ERROR - id, slug o url vacios, nulos o solo espacios."""
    faltan = [c for c in ("id", "slug", "url") if not _texto(_campo(vehiculo, c))]
    activada = bool(faltan)
    detalle = "identidad ausente: " + ", ".join(faltan) if activada else None
    return ReglaResultado("R01", NIVEL_ERROR, activada, detalle)


def r03_anio_imposible(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R03 ERROR - year no numerico, o fuera de [ANIO_MIN .. anio_max()].

    Techo dinamico: ano actual + ANIO_MAX_OFFSET (+1, D-028). Con la fecha de
    hoy, 2029 es ERROR igual que 1415 y 2506. 1930 esta DENTRO del rango.

    El techo sale de `cfg.anio_max()`. Con D-032, el `cfg` que recibe el
    pipeline lleva la FECHA DEL SNAPSHOT, no la de ejecucion: por eso esta
    regla no cambia, solo de donde sale el numero.
    """
    bruto = _campo(vehiculo, "year")
    anio = ut.a_entero(bruto)
    if anio is None:
        return ReglaResultado("R03", NIVEL_ERROR, True,
                              f"anio no numerico: {bruto!r}")
    if anio < cfg.ANIO_MIN or anio > cfg.anio_max():
        return ReglaResultado("R03", NIVEL_ERROR, True,
                              f"anio {anio} fuera de [{cfg.ANIO_MIN}..{cfg.anio_max()}]")
    return ReglaResultado("R03", NIVEL_ERROR, False, None)


def r04_precio_ausente_o_invalido(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R04 ERROR - price nulo, vacio, no numerico o <= 0 (el 0 es ERROR)."""
    bruto = _campo(vehiculo, "price")
    numero = ut.a_numero(bruto)
    if numero is None:
        return ReglaResultado("R04", NIVEL_ERROR, True,
                              f"precio ausente o no numerico: {bruto!r}")
    if numero <= 0:
        return ReglaResultado("R04", NIVEL_ERROR, True,
                              f"precio no positivo: {numero:g}")
    return ReglaResultado("R04", NIVEL_ERROR, False, None)


def r05_marca_o_modelo_ausente(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R05 ERROR - brand o model vacios, nulos o solo espacios."""
    faltan = [c for c in ("brand", "model") if not _texto(_campo(vehiculo, c))]
    activada = bool(faltan)
    detalle = "marca/modelo ausente: " + ", ".join(faltan) if activada else None
    return ReglaResultado("R05", NIVEL_ERROR, activada, detalle)


def r06_ciudad_ausente(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R06 ERROR - ambos campos de ciudad ausentes.

    Basta con que UNO de city_name / city_id venga informado. Trampa medida:
    la API devuelve el string "None" (truthy); es_valor_ausente lo reconoce.
    """
    nombre_ausente = ut.es_valor_ausente(_campo(vehiculo, "city_name"))
    id_ausente = ut.es_valor_ausente(_campo(vehiculo, "city_id"))
    activada = nombre_ausente and id_ausente
    detalle = "ciudad ausente (city_name y city_id)" if activada else None
    return ReglaResultado("R06", NIVEL_ERROR, activada, detalle)


def r07_imagen_mal_formada(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R07 ERROR - image vacia o sin forma de URL sobre el texto recortado.

    Exige prefijo "http://" o "https://" (minusculas o mayusculas). No
    descarga la imagen (D-016): solo verifica la forma.
    """
    imagen = _texto(_campo(vehiculo, "image"))
    if not imagen:
        return ReglaResultado("R07", NIVEL_ERROR, True, "imagen ausente")
    if not imagen.lower().startswith(("http://", "https://")):
        return ReglaResultado("R07", NIVEL_ERROR, True,
                              f"imagen sin URL valida: {imagen[:60]!r}")
    return ReglaResultado("R07", NIVEL_ERROR, False, None)


def r08_version_ausente(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R08 ADVERTENCIA - version vacia, nula o marcador de posicion.

    El string "-" cuenta como version AUSENTE (advertencia), no como sucia.
    """
    bruto = _campo(vehiculo, "version")
    if ut.es_valor_ausente(bruto):
        return ReglaResultado("R08", NIVEL_ADVERTENCIA, True,
                              f"version ausente: {bruto!r}")
    return ReglaResultado("R08", NIVEL_ADVERTENCIA, False, None)


PATRON_VERSION_ANIO_SUCIO: re.Pattern = re.compile(r"\d{4}[^A-Za-z0-9]")
"""P2 de R09: ano de 4 digitos seguido de caracteres no alfanumericos.

Se evalua sobre el texto limpio SIN ESPACIOS (normalizar_texto quita tildes
y colapsa espacios; aqui se eliminan todos). Ejemplo real: "2025!"."""


def r09_version_sucia(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R09 ERROR - contenido corrupto en version (D-014). Dos patrones:

      P1: contiene "#"                          ej. "#toyotakavak #barquisimeto"
      P2: ano de 4 digitos + no alfanumerico    ej. "2025!"

    Evaluados sobre el texto limpio SIN ESPACIOS. Vacio es R08 (advertencia);
    basura es R09 (error).
    """
    bruto = _campo(vehiculo, "version")
    if ut.es_valor_ausente(bruto):
        return ReglaResultado("R09", NIVEL_ERROR, False, None)
    limpio = ut.normalizar_texto(bruto).replace(" ", "")
    if "#" in limpio:
        return ReglaResultado("R09", NIVEL_ERROR, True,
                              f"P1 hashtag en version: {str(bruto)[:60]!r}")
    if PATRON_VERSION_ANIO_SUCIO.search(limpio):
        return ReglaResultado("R09", NIVEL_ERROR, True,
                              f"P2 ano sucio en version: {str(bruto)[:60]!r}")
    return ReglaResultado("R09", NIVEL_ERROR, False, None)


def r10_precio_atipico(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R10 ADVERTENCIA - price fuera de [PRECIO_MIN .. PRECIO_MAX] (D-015).

    Si el precio no es numerico no se activa aqui: eso lo resuelve R04.
    Efecto secundario: los marcados por R10 quedan fuera de la mediana (D-017).
    """
    numero = ut.a_numero(_campo(vehiculo, "price"))
    if numero is None:
        return ReglaResultado("R10", NIVEL_ADVERTENCIA, False, None)
    if numero < cfg.PRECIO_MIN or numero > cfg.PRECIO_MAX:
        return ReglaResultado("R10", NIVEL_ADVERTENCIA, True,
                              f"precio {numero:g} fuera de "
                              f"[{cfg.PRECIO_MIN}..{cfg.PRECIO_MAX}]")
    return ReglaResultado("R10", NIVEL_ADVERTENCIA, False, None)


def r11_anio_slug_no_coincide(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R11 ADVERTENCIA - el ano del slug difiere del campo year.

    Si el slug no trae un ano reconocible, la regla NO se activa. Para las
    metricas manda el campo year; el slug solo vale para la identidad.
    """
    anio_slug = ut.anio_de_slug(_campo(vehiculo, "slug"))
    if anio_slug is None:
        return ReglaResultado("R11", NIVEL_ADVERTENCIA, False, None)
    anio_campo = ut.a_entero(_campo(vehiculo, "year"))
    if anio_campo is not None and anio_slug == anio_campo:
        return ReglaResultado("R11", NIVEL_ADVERTENCIA, False, None)
    return ReglaResultado("R11", NIVEL_ADVERTENCIA, True,
                          f"slug dice {anio_slug}, campo year dice {anio_campo}")


def r13_tipo_desconocido(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R13 ADVERTENCIA - vehicle_type fuera de MODOS_VEHICULO.

    MODOS_VEHICULO ya esta normalizado en MAYUSCULAS; la comparacion es
    normalizar_texto(vehicle_type) in MODOS_VEHICULO. Si el tipo esta ausente
    tampoco esta en el conjunto: se activa igual (previene categorias nuevas).
    """
    bruto = _campo(vehiculo, "vehicle_type")
    tipo = ut.normalizar_texto(bruto)
    if tipo in cfg.MODOS_VEHICULO:
        return ReglaResultado("R13", NIVEL_ADVERTENCIA, False, None)
    return ReglaResultado("R13", NIVEL_ADVERTENCIA, True,
                          f"tipo desconocido: {bruto!r}")


def r14_pais_distinto(vehiculo: Dict[str, Any], cfg: Any = config) -> ReglaResultado:
    """R14 ADVERTENCIA - country_id distinto de COUNTRY_ID_VENEZUELA.

    Conversion tolerante con a_entero(); null o texto no numerico tambien se
    activan (medido: 8 vehiculos con country_id = null el 30-nov-2026).
    """
    bruto = _campo(vehiculo, "country_id")
    pais = ut.a_entero(bruto)
    if pais == cfg.COUNTRY_ID_VENEZUELA:
        return ReglaResultado("R14", NIVEL_ADVERTENCIA, False, None)
    return ReglaResultado("R14", NIVEL_ADVERTENCIA, True,
                          f"pais {bruto!r} != Venezuela ({cfg.COUNTRY_ID_VENEZUELA})")


# ---------------------------------------------------------------------------
# Reglas de LOTE (R02, R12): firma (lote, config) -> dict[id, ReglaResultado]
# ---------------------------------------------------------------------------

def r02_identidad_duplicada(lote: List[Dict[str, Any]], cfg: Any = config) -> Dict[str, ReglaResultado]:
    """R02 ERROR - dos o mas registros del mismo dia comparten id o slug.

    Regla de LOTE. Marca a TODOS los miembros del grupo duplicado (ambos
    records del mismo id cuentan). En el reporte cada id se cuenta una sola
    vez (regla fundamental del catalogo). Devuelve dict keyed por str(id).
    """
    conteo_id: Dict[str, int] = defaultdict(int)
    conteo_slug: Dict[str, int] = defaultdict(int)
    for v in lote:
        vid = _texto(_campo(v, "id"))
        vslug = _texto(_campo(v, "slug")).lower()
        if vid:
            conteo_id[vid] += 1
        if vslug:
            conteo_slug[vslug] += 1
    resultados: Dict[str, ReglaResultado] = {}
    for v in lote:
        vid = _texto(_campo(v, "id"))
        vslug = _texto(_campo(v, "slug")).lower()
        motivos: List[str] = []
        if vid and conteo_id.get(vid, 0) > 1:
            motivos.append(f"id duplicado x{conteo_id[vid]}")
        if vslug and conteo_slug.get(vslug, 0) > 1:
            motivos.append(f"slug duplicado x{conteo_slug[vslug]}")
        if motivos and vid:
            resultados[vid] = ReglaResultado("R02", NIVEL_ERROR, True,
                                             "; ".join(motivos))
    return resultados


def _clave_gemelo(vehiculo: Dict[str, Any]) -> Tuple[Any, ...]:
    """Llave de R12: (brand, model, city) normalizados; year y price NUMEROS.

    year y price como numero, no como texto: si no, 56000 y "56000" serian
    grupos distintos. Igualdad normalizada, nunca subcadena (D-027).
    """
    return (
        ut.normalizar_texto(_campo(vehiculo, "brand")),
        ut.normalizar_texto(_campo(vehiculo, "model")),
        ut.a_entero(_campo(vehiculo, "year")),
        ut.a_numero(_campo(vehiculo, "price")),
        ut.normalizar_texto(_campo(vehiculo, "city_name")),
    )


def r12_gemelos(lote: List[Dict[str, Any]], cfg: Any = config) -> Dict[str, ReglaResultado]:
    """R12 ADVERTENCIA - vehiculos DISTINTOS (id diferente) con la misma clave.

    Regla de LOTE. Agrupa por _clave_gemelo y marca a cada miembro de los
    grupos que tienen DOS O MAS IDS DISTINTOS. Un grupo con el mismo id
    repetido no es un gemelo: es un duplicado de identidad, y de eso se
    ocupa R02 (P-006, D-033). Los gemelos cuentan en total_vehiculos y en
    sin_errores: son advertencias, no errores. Devuelve dict keyed por
    str(id).
    """
    grupos: Dict[Tuple[Any, ...], List[str]] = defaultdict(list)
    for v in lote:
        vid = _texto(_campo(v, "id"))
        if vid:
            grupos[_clave_gemelo(v)].append(vid)
    resultados: Dict[str, ReglaResultado] = {}
    for clave, ids in grupos.items():
        distintos = sorted(set(ids))
        if len(distintos) < 2:
            # El mismo id repetido NO es un gemelo: es un duplicado de
            # identidad, que es cosa de R02 (P-006, D-033).
            continue
        marca, modelo, anio, precio, ciudad = clave
        precio_txt = "?" if precio is None else f"{precio:g}"
        anio_txt = "?" if anio is None else str(anio)
        detalle = (f"gemelos x{len(distintos)}: {marca} {modelo} {anio_txt} "
                   f"${precio_txt} {ciudad} (ids {', '.join(distintos)})")
        for vid in distintos:
            resultados[vid] = ReglaResultado("R12", NIVEL_ADVERTENCIA, True,
                                             detalle)
    return resultados


# ---------------------------------------------------------------------------
# REGISTRY: orden R01..R14, nivel autoritativo en la entrada
# ---------------------------------------------------------------------------

EntradaRegistro = Tuple[str, str, Any]

REGISTRY: Tuple[EntradaRegistro, ...] = (
    ("R01", NIVEL_ERROR, r01_identidad_ausente),
    ("R02", NIVEL_ERROR, r02_identidad_duplicada),
    ("R03", NIVEL_ERROR, r03_anio_imposible),
    ("R04", NIVEL_ERROR, r04_precio_ausente_o_invalido),
    ("R05", NIVEL_ERROR, r05_marca_o_modelo_ausente),
    ("R06", NIVEL_ERROR, r06_ciudad_ausente),
    ("R07", NIVEL_ERROR, r07_imagen_mal_formada),
    ("R08", NIVEL_ADVERTENCIA, r08_version_ausente),
    ("R09", NIVEL_ERROR, r09_version_sucia),
    ("R10", NIVEL_ADVERTENCIA, r10_precio_atipico),
    ("R11", NIVEL_ADVERTENCIA, r11_anio_slug_no_coincide),
    ("R12", NIVEL_ADVERTENCIA, r12_gemelos),
    ("R13", NIVEL_ADVERTENCIA, r13_tipo_desconocido),
    ("R14", NIVEL_ADVERTENCIA, r14_pais_distinto),
)

CODIGOS_LOTE: Tuple[str, ...] = ("R02", "R12")

VERSION: str = config.VERSION_REGLAS  # "rules_v2"; no se escribe a mano


# ---------------------------------------------------------------------------
# Vehiculos de prueba (ejemplos reales del feed, ver docs/REGLAS-CALIDAD.md)
# ---------------------------------------------------------------------------

def _vehiculo(**campos: Any) -> Dict[str, Any]:
    base: Dict[str, Any] = {
        "id": "9000", "slug": "toyota-corolla-le-2024-caracas",
        "url": "https://conduceapp.com/vehiculo/toyota-corolla-le-2024-caracas",
        "brand": "Toyota", "model": "Corolla LE", "year": "2024",
        "price": "18500", "city_name": "Caracas", "city_id": "1",
        "image": "https://cdn.conduceapp.com/fotos/9000.jpg",
        "version": "LE", "vehicle_type": "car", "country_id": "5",
    }
    base.update(campos)
    return base


VEHICULO_OK = _vehiculo()

# R03: Silverado real id 10775 con year "1415".
SILVERADO_1415 = _vehiculo(id="10775", brand="Chevrolet", model="Silverado",
                           year="1415", slug="chevrolet-silverado-1415")
COROLLA_2029 = _vehiculo(id="10884", model="Corolla GLX", year="2029",
                         slug="toyota-corolla-glx-2029")
# R09: Hilux real id 11550 y Baleno real id 10738.
HILUX_HASHTAG = _vehiculo(id="11550", brand="Toyota", model="Hilux",
                          version="#toyotakavak #barquisimeto")
BALENO_2025_EXCLAMACION = _vehiculo(id="10738", brand="Suzuki", model="Baleno",
                                    version="2025!")
# R11: caso real id 10840 (slug dice 2019, campo year dice 2017).
MAZDA_SLUG_2019 = _vehiculo(id="10840", brand="Mazda", model="3 Sport",
                            year="2017", slug="mazda-3-sport-2019-macaracuena")
# R12: gemelos reales, RAV4 Luxury 2026 Caracas $56.000 (ids 11619 y 11620).
RAV4_A = _vehiculo(id="11619", brand="Toyota", model="RAV4", year="2026",
                   price="56000", city_name="Caracas", version="Luxury",
                   slug="toyota-rav4-luxury-2026-caracas")
RAV4_B = _vehiculo(id="11620", brand="Toyota", model="RAV4", year="2026",
                   price="56000", city_name="Caracas", version="Luxury",
                   slug="toyota-rav4-luxury-2026-caracas-2")
# R02: duplicado de identidad (mismo id y slug dos veces). Ejemplo preventivo:
# se usan ids propios 10775 repetidos; NO se repiten los 11619/11620 de los
# gemelos de R12 para no confundir ambos casos.
LOTE_CON_DUPLICADO = [_vehiculo(id="10775", slug="chevrolet-silverado-1415"),
                      _vehiculo(id="10775", slug="chevrolet-silverado-1415")]
LOTE_SIN_DUPLICADO = [RAV4_A, RAV4_B]  # gemelos, pero ids y slugs distintos
LOTE_GEMELOS = [RAV4_A, RAV4_B]
# R12 con precio no numerico: la clave queda con price=None y ambos caen en el
# mismo grupo; reproduce el crash historico (TypeError en f"{precio:g}").
LOTE_GEMELOS_PRECIO_ND = [_vehiculo(id="12001", price="N/D"),
                          _vehiculo(id="12002", price="N/D")]


def casos_prueba() -> List[Tuple[str, str, bool, ReglaResultado]]:
    """Un caso por regla (14) con su ejemplo real. Devuelve (descripcion,
    codigo, activada_esperada, resultado)."""
    return [
        ("R01 preventiva: ficha completa -> OK", "R01", False,
         r01_identidad_ausente(VEHICULO_OK, config)),
        ("R02 lote con id 10775 repetido -> ERROR", "R02", True,
         r02_identidad_duplicada(LOTE_CON_DUPLICADO, config)["10775"]),
        ("R03 Silverado id 10775 year '1415' -> ERROR", "R03", True,
         r03_anio_imposible(SILVERADO_1415, config)),
        ("R04 precio 0 (35 casos reales) -> ERROR", "R04", True,
         r04_precio_ausente_o_invalido(_vehiculo(price="0"), config)),
        ("R05 preventiva: model vacio -> ERROR", "R05", True,
         r05_marca_o_modelo_ausente(_vehiculo(model="  "), config)),
        ("R06 city_name 'None' + city_id null -> ERROR", "R06", True,
         r06_ciudad_ausente(_vehiculo(city_name="None", city_id=None), config)),
        ("R07 preventiva: image 'foto.jpg' -> ERROR", "R07", True,
         r07_imagen_mal_formada(_vehiculo(image="foto.jpg"), config)),
        ("R08 version '-' cuenta como ausente -> ADVERTENCIA", "R08", True,
         r08_version_ausente(_vehiculo(version="-"), config)),
        ("R09 Hilux id 11550 '#toyotakavak #barquisimeto' -> ERROR", "R09", True,
         r09_version_sucia(HILUX_HASHTAG, config)),
        ("R10 alquiler real $100 -> ADVERTENCIA", "R10", True,
         r10_precio_atipico(_vehiculo(price="100"), config)),
        ("R11 id 10840 slug 2019 vs year 2017 -> ADVERTENCIA", "R11", True,
         r11_anio_slug_no_coincide(MAZDA_SLUG_2019, config)),
        ("R12 RAV4 Luxury 2026 Caracas $56.000 ids 11619/11620 -> ADVERTENCIA",
         "R12", True, r12_gemelos(LOTE_GEMELOS, config)["11619"]),
        ("R13 preventiva: vehicle_type 'truck' -> ADVERTENCIA", "R13", True,
         r13_tipo_desconocido(_vehiculo(vehicle_type="truck"), config)),
        ("R14 medido: country_id null -> ADVERTENCIA", "R14", True,
         r14_pais_distinto(_vehiculo(country_id=None), config)),
    ]


def casos_extra() -> List[Tuple[str, bool]]:
    """Casos adicionales del catalogo y regresiones. (descripcion, cumple).

    Incluye la regresion R12 con precio no numerico ("N/D"): dos vehiculos con
    la misma clave y price 'N/D' deben activar R12 sin lanzar excepcion.
    """
    # Regresion R12: precio no numerico ("N/D") no debe lanzar excepcion
    try:
        mapa_nd = r12_gemelos(LOTE_GEMELOS_PRECIO_ND, config)
        r12_nd_ok = (set(mapa_nd.keys()) == {"12001", "12002"}
                     and all(res.activada for res in mapa_nd.values()))
    except Exception as exc:  # noqa: BLE001 - el check debe detectar el crash
        print(f" ! R12 con price 'N/D' lanzo {type(exc).__name__}: {exc}")
        r12_nd_ok = False
    return [
        ("R03 2029 es ERROR (D-028)",
         r03_anio_imposible(COROLLA_2029, config).activada is True),
        ("R03 2506 es ERROR",
         r03_anio_imposible(_vehiculo(year="2506"), config).activada is True),
        ("R03 2024 OK",
         r03_anio_imposible(_vehiculo(year="2024"), config).activada is False),
        ("R03 1930 dentro del rango -> OK",
         r03_anio_imposible(_vehiculo(year="1930"), config).activada is False),
        ("R03 ano no numerico -> ERROR",
         r03_anio_imposible(_vehiculo(year="sin dato"), config).activada is True),
        ("R04 -100 es ERROR",
         r04_precio_ausente_o_invalido(_vehiculo(price="-100"), config).activada is True),
        ("R04 'None' es ERROR",
         r04_precio_ausente_o_invalido(_vehiculo(price="None"), config).activada is True),
        ("R06 solo city_name='None' pero city_id presente -> OK",
         r06_ciudad_ausente(_vehiculo(city_name="None", city_id="1"), config).activada is False),
        ("R07 image '' -> ERROR",
         r07_imagen_mal_formada(_vehiculo(image=""), config).activada is True),
        ("R07 https -> OK",
         r07_imagen_mal_formada(_vehiculo(image="https://x.co/a.jpg"), config).activada is False),
        ("R08 version 'LE' -> OK",
         r08_version_ausente(_vehiculo(version="LE"), config).activada is False),
        ("R09 Baleno id 10738 '2025!' -> ERROR (P2)",
         r09_version_sucia(BALENO_2025_EXCLAMACION, config).activada is True),
        ("R09 version '2.0 2011' legitima -> OK",
         r09_version_sucia(_vehiculo(version="2.0 2011"), config).activada is False),
        ("R10 precio 18500 -> OK",
         r10_precio_atipico(VEHICULO_OK, config).activada is False),
        ("R10 precio 600000 -> ADVERTENCIA",
         r10_precio_atipico(_vehiculo(price="600000"), config).activada is True),
        ("R11 slug sin ano -> no se activa",
         r11_anio_slug_no_coincide(_vehiculo(slug="toyota-corolla-le"), config).activada is False),
        ("R12 lote sin gemelos -> mapa vacio",
         r12_gemelos([VEHICULO_OK], config) == {}),
        ("R12 gemelos con price 'N/D' -> sin excepcion, ambos marcados",
         r12_nd_ok),
        ("R02 lote sin duplicados -> mapa vacio",
         r02_identidad_duplicada(LOTE_SIN_DUPLICADO, config) == {}),
        ("R13 'CAR' mayusculas -> OK",
         r13_tipo_desconocido(_vehiculo(vehicle_type="CAR"), config).activada is False),
        ("R14 country_id 5 -> OK",
         r14_pais_distinto(_vehiculo(country_id="5"), config).activada is False),
    ]


# ---------------------------------------------------------------------------
# Autoverificacion: python src\\calidad\\reglas.py
# ---------------------------------------------------------------------------

def _autoverificar() -> List[str]:
    """Comprueba registro, coherencia de niveles y los 14 casos. Vacio = OK."""
    problemas: List[str] = []

    # 1. REGISTRY: 14 entradas, codigos R01..R14 en orden
    codigos = [c for c, _, _ in REGISTRY]
    esperados = [f"R{n:02d}" for n in range(1, 15)]
    if codigos != esperados:
        problemas.append(f"REGISTRY desordenado o incompleto: {codigos}")
    if len(REGISTRY) != 14:
        problemas.append(f"REGISTRY tiene {len(REGISTRY)} entradas, se esperan 14")

    # 2. 8 ERROR y 6 ADVERTENCIA
    n_error = sum(1 for _, nivel, _ in REGISTRY if nivel == NIVEL_ERROR)
    n_aviso = sum(1 for _, nivel, _ in REGISTRY if nivel == NIVEL_ADVERTENCIA)
    if (n_error, n_aviso) != (8, 6):
        problemas.append(f"niveles en REGISTRY: {n_error} error / {n_aviso} "
                         f"advertencia (se esperan 8 / 6)")

    # 3. Version desde config
    if VERSION != config.VERSION_REGLAS:
        problemas.append(f"VERSION {VERSION!r} != config.VERSION_REGLAS "
                         f"{config.VERSION_REGLAS!r}")

    # 4. Coherencia funcion <-> registro: codigo y nivel coinciden, y toda
    #    regla devuelve ReglaResultado con los cuatro campos del contrato.
    #    IMPORTANTE: para R02 y R12 se usan lotes que SI las activan
    #    (LOTE_CON_DUPLICADO activa R02; LOTE_GEMELOS activa R12), asi la
    #    muestra es un resultado REAL y no sintetico: si la funcion devolviera
    #    un nivel equivocado, este check lo detecta.
    ok = _vehiculo()
    lote_nivel = [ok, ok, RAV4_A, RAV4_B]  # id repetido -> R02; gemelos -> R12
    for codigo, nivel, func in REGISTRY:
        if codigo in CODIGOS_LOTE:
            mapa = func(lote_nivel, config)
            if not isinstance(mapa, dict):
                problemas.append(f"{codigo}: regla de lote no devuelve dict")
                continue
            muestras = [res for res in mapa.values() if res.activada]
            if not muestras:
                problemas.append(f"{codigo}: el lote de coherencia no activa "
                                 f"la regla; el check de nivel seria sintetico")
                continue
        else:
            muestras = [func(ok, config)]
        for muestra in muestras:
            if not isinstance(muestra, ReglaResultado):
                problemas.append(f"{codigo}: no devuelve ReglaResultado")
                continue
            if muestra.codigo != codigo:
                problemas.append(f"{codigo}: la funcion reporta {muestra.codigo!r}")
            if muestra.nivel != nivel:
                problemas.append(f"{codigo}: nivel funcion {muestra.nivel!r} != "
                                 f"registro {nivel!r}")
            if muestra.detalle is not None and not isinstance(muestra.detalle, str):
                problemas.append(f"{codigo}: detalle fuera de contrato "
                                 f"(str | None): {type(muestra.detalle).__name__}")

    # 5. Los 14 casos de prueba (uno por regla, con su ejemplo real)
    for descripcion, codigo, esperada, resultado in casos_prueba():
        if resultado.codigo != codigo:
            problemas.append(f"caso {codigo}: resultado reporta {resultado.codigo}")
        if resultado.activada != esperada:
            problemas.append(f"caso {codigo}: activada={resultado.activada} "
                             f"(esperada {esperada}) - {descripcion}")

    # 6. Casos negativos adicionales exigidos por el catalogo (en casos_extra,
    #    compartidos con tests/test_reglas.py; incluye la regresion R12 con
    #    price "N/D" que antes lanzaba TypeError)
    for descripcion, cumple in casos_extra():
        if not cumple:
            problemas.append(f"extra fallido: {descripcion}")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    n_reglas = len(REGISTRY)
    n_error = sum(1 for _, nivel, _ in REGISTRY if nivel == NIVEL_ERROR)
    n_aviso = n_reglas - n_error
    n_casos = len(casos_prueba())
    if problemas:
        print(f"FALLOS en {n_reglas} reglas / {n_casos} casos basicos: "
              f"{len(problemas)}")
        for p in problemas:
            print(f"  - {p}")
        return 1
    print(f"REGLAS OK: {n_reglas} reglas ({n_error} ERROR, {n_aviso} "
          f"ADVERTENCIA) | {n_casos} casos basicos + {len(casos_extra())} extras | "
          f"version {VERSION}")
    return 0


if __name__ == "__main__":
    sys.exit(_imprimir())
