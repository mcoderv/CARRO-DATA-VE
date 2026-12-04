# -*- coding: utf-8 -*-
"""Evaluador de calidad: veredicto por vehiculo - CARRO_DATA_VE.

Pieza 6 de la Fase 2. Aplica el registro de reglas (src/calidad/reglas.py) a un vehiculo
y lo clasifica como ok, advertencia o error.

CONTRATO con calidad/reglas.py
------------------------------
  reglas por vehiculo (12):  (vehiculo, config) -> ReglaResultado
  reglas de LOTE (R02, R12): (lote, config) -> dict[id, ReglaResultado]

QUE HACE ESTE MODULO
--------------------
  1. Normaliza el vehiculo: recorta espacios en los textos y convierte a numero los
     campos numericos (year, price).
  2. Aplica las 12 reglas por vehiculo y las 2 de lote.
  3. Devuelve UN veredicto por vehiculo.

QUE NO HACE, Y POR QUE
----------------------
  - No cuenta ni agrega. El conteo binario (total, sin_errores, con_errores,
    con_advertencias) es de metricas/diarias.py. El agregado de hasta 3 slugs de
    ejemplo por regla y dia tambien es de la capa de metricas: aqui cada veredicto
    lleva solo su propio slug.
  - No escribe en disco ni en la red, y no tiene reloj propio. Es puro.
  - No sabe nada de D1, de R2 ni del esquema de la web.

CRITERIO DE ACEPTACION DE LA PIEZA
----------------------------------
  "Un vehiculo con 3 errores cuenta una vez; el veredicto es ok / advertencia / error".
  Aqui significa que un vehiculo que activa tres reglas de nivel ERROR produce UN
  solo veredicto (con los tres codigos), no tres veredictos.

PRECEDENCIA
------------
  Si se activa alguna regla de nivel ERROR, el veredicto es "error". Si solo se
  activan reglas de nivel ADVERTENCIA, es "advertencia". Si no se activa ninguna, es
  "ok".
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Tuple

if __package__ in (None, ""):  # ejecucion directa: python src/calidad/evaluador.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src import config
from src import utilidades as ut
from src.calidad import reglas as R

VEREDICTO_OK: str = "ok"
VEREDICTO_ADVERTENCIA: str = "advertencia"
VEREDICTO_ERROR: str = "error"

# Campos que la normalizacion convierte a numero. Los demas campos de texto
# solo se recortan: convertirlos a mayusculas romperia R07 (prefijo http) y
# R09 (busca el caracter #).
CAMPOS_NUMERICOS: Tuple[str, ...] = ("year", "price")


class Veredicto(NamedTuple):
    """Veredicto de calidad de UN vehiculo.

    codigos: codigos de las reglas activadas, en el orden del REGISTRY.
    detalles: codigo -> razon concreta del hallazgo (siempre texto).
    """

    id_vehiculo: str
    slug: str
    veredicto: str
    codigos: Tuple[str, ...]
    detalles: Dict[str, str]


def _texto(valor: Any) -> str:
    """Texto recortado; cadena vacia si no hay dato."""
    return "" if valor is None else str(valor).strip()


def normalizar_vehiculo(vehiculo: Dict[str, Any]) -> Dict[str, Any]:
    """Devuelve una COPIA normalizada del vehiculo.

    Recorta los espacios de los textos y convierte a numero year y price cuando
    el valor es convertible. Si no es convertible, el valor se deja como estaba:
    que R03 y R04 lo marquen es cosa de las reglas, no de la normalizacion.

    No modifica el vehiculo recibido.
    """
    if not isinstance(vehiculo, dict):
        return {}
    normalizado: Dict[str, Any] = {}
    for clave, valor in vehiculo.items():
        normalizado[clave] = valor.strip() if isinstance(valor, str) else valor
    for campo in CAMPOS_NUMERICOS:
        if campo not in normalizado:
            continue
        valor = normalizado[campo]
        if valor is None or isinstance(valor, bool):
            continue
        convertido = (ut.a_entero(valor) if campo == "year"
                      else ut.a_numero(valor))
        if convertido is not None:
            normalizado[campo] = convertido
    return normalizado


def _clave_vehiculo(vehiculo: Dict[str, Any], indice: int) -> str:
    """Clave estable de un vehiculo dentro del lote.

    Es el id (como texto) cuando existe, y un indice con prefijo cuando no:
    un vehiculo sin id ya lo marca R01 como ERROR, pero el evaluador todavia
    tiene que devolverle un veredicto.
    """
    identificador = _texto(vehiculo.get("id"))
    return identificador if identificador else f"#{indice}"


def _orden_del_registro(codigo: str) -> int:
    """Posicion de un codigo en el REGISTRY, para ordenar la lista de codigos."""
    for posicion, (registrado, _, _) in enumerate(R.REGISTRY):
        if registrado == codigo:
            return posicion
    return len(R.REGISTRY)


def _clasificar(niveles: Dict[str, str]) -> str:
    """Veredicto a partir de los codigos activados y su nivel."""
    if any(nivel == R.NIVEL_ERROR for nivel in niveles.values()):
        return VEREDICTO_ERROR
    if niveles:
        return VEREDICTO_ADVERTENCIA
    return VEREDICTO_OK


def _reglas_por_vehiculo(normalizado: Dict[str, Any], cfg: Any
                         ) -> Tuple[Dict[str, str], Dict[str, str], List[str]]:
    """Aplica las 12 reglas por vehiculo.

    Devuelve (niveles, detalles, codigos): el nivel de cada codigo activado,
    la razon concreta de cada uno y los codigos en el orden del REGISTRY.
    """
    niveles: Dict[str, str] = {}
    detalles: Dict[str, str] = {}
    codigos: List[str] = []
    for codigo, nivel, funcion in R.REGISTRY:
        if codigo in R.CODIGOS_LOTE:
            continue
        resultado = funcion(normalizado, cfg)
        if not resultado.activada:
            continue
        niveles[codigo] = nivel
        detalles[codigo] = str(resultado.detalle)
        codigos.append(codigo)
    return niveles, detalles, codigos


def evaluar_vehiculo(vehiculo: Dict[str, Any], cfg: Any = config) -> Veredicto:
    """Aplica las 12 reglas por vehiculo y devuelve su veredicto.

    NO aplica R02 ni R12, que son reglas de LOTE: para el veredicto de los
    vehiculos de un dia usa evaluar_lote().
    """
    normalizado = normalizar_vehiculo(vehiculo)
    niveles, detalles, codigos = _reglas_por_vehiculo(normalizado, cfg)
    return Veredicto(
        id_vehiculo=_clave_vehiculo(normalizado, 0),
        slug=_texto(normalizado.get("slug")),
        veredicto=_clasificar(niveles),
        codigos=tuple(codigos),
        detalles=detalles,
    )


def evaluar_lote(lote: List[Dict[str, Any]], cfg: Any = config) -> Dict[str, Veredicto]:
    """Evalua un lote de vehiculos y devuelve UN veredicto por vehiculo.

    Aplica las 12 reglas por vehiculo y las 2 de lote (R02 duplicados, R12
    gemelos). La clave del mapa es el id del vehiculo; un vehiculo sin id usa
    su indice.

    Los duplicados de R02 comparten id: comparten tambien clave, asi que el
    mapa tiene una sola entrada para ellos. Es lo que pide el catalogo: un id
    duplicado se cuenta una vez.
    """
    normalizados = [normalizar_vehiculo(v) for v in lote]

    # Hallazgos de las reglas de LOTE, indexados por id de vehiculo.
    hallazgos: Dict[str, List[Tuple[str, str, str]]] = {}
    for codigo, nivel, funcion in R.REGISTRY:
        if codigo not in R.CODIGOS_LOTE:
            continue
        mapa = funcion(normalizados, cfg)
        for identificador, resultado in mapa.items():
            if resultado.activada:
                hallazgos.setdefault(identificador, []).append(
                    (codigo, nivel, str(resultado.detalle)))

    veredictos: Dict[str, Veredicto] = {}
    for indice, vehiculo in enumerate(normalizados):
        clave = _clave_vehiculo(vehiculo, indice)
        niveles, detalles, codigos = _reglas_por_vehiculo(vehiculo, cfg)
        for codigo, nivel, detalle in hallazgos.get(clave, []):
            if codigo not in niveles:
                niveles[codigo] = nivel
                codigos.append(codigo)
            detalles[codigo] = detalle
        veredictos[clave] = Veredicto(
            id_vehiculo=clave,
            slug=_texto(vehiculo.get("slug")),
            veredicto=_clasificar(niveles),
            codigos=tuple(sorted(codigos, key=_orden_del_registro)),
            detalles=detalles,
        )
    return veredictos


# ---------------------------------------------------------------------------
# Autoverificacion: python src\calidad\evaluador.py
# ---------------------------------------------------------------------------

def _autoverificar() -> List[str]:
    """Comprueba los casos del criterio de aceptacion. Vacio = OK."""
    problemas: List[str] = []

    # Vehiculo completo -> ok.
    if evaluar_vehiculo(dict(R.VEHICULO_OK), config).veredicto != VEREDICTO_OK:
        problemas.append("un vehiculo completo deberia dar veredicto ok")

    # Version ausente -> advertencia (R08).
    veredicto = evaluar_vehiculo(dict(R.VEHICULO_OK, version="-"), config)
    if veredicto.veredicto != VEREDICTO_ADVERTENCIA:
        problemas.append("version ausente deberia dar veredicto advertencia")
    if "R08" not in veredicto.codigos:
        problemas.append("version ausente deberia activar R08")

    # Marca ausente -> error (R05).
    veredicto = evaluar_vehiculo(dict(R.VEHICULO_OK, model=""), config)
    if veredicto.veredicto != VEREDICTO_ERROR:
        problemas.append("modelo ausente deberia dar veredicto error")
    if "R05" not in veredicto.codigos:
        problemas.append("modelo ausente deberia activar R05")

    # CRITERIO DE ACEPTACION: tres reglas de ERROR activadas producen UN
    # veredicto con los tres codigos, no tres veredictos.
    tres_errores = dict(R.VEHICULO_OK, slug="", model="", image="foto.jpg")
    veredicto = evaluar_vehiculo(tres_errores, config)
    if veredicto.veredicto != VEREDICTO_ERROR:
        problemas.append("tres errores deberian dar veredicto error")
    if len(veredicto.codigos) != 3:
        problemas.append(f"tres errores deberian dar 3 codigos, hay "
                          f"{len(veredicto.codigos)}")
    for codigo in ("R01", "R05", "R07"):
        if codigo not in veredicto.codigos:
            problemas.append(f"falta el codigo {codigo} en el caso de 3 errores")

    # Precedencia: un error prevalece sobre una advertencia.
    mixto = dict(R.VEHICULO_OK, model="", version="-")
    if evaluar_vehiculo(mixto, config).veredicto != VEREDICTO_ERROR:
        problemas.append("un error deberia prevalecer sobre una advertencia")

    # Lote con duplicado (R02): un id, una entrada, error.
    veredictos = evaluar_lote([dict(R.VEHICULO_OK), dict(R.VEHICULO_OK)], config)
    if len(veredictos) != 1:
        problemas.append(f"un duplicado deberia dar 1 entrada, hay {len(veredictos)}")
    for veredicto in veredictos.values():
        if veredicto.veredicto != VEREDICTO_ERROR or "R02" not in veredicto.codigos:
            problemas.append("el duplicado deberia dar error con R02")

    # Lote con gemelos (R12): dos ids, advertencia.
    veredictos = evaluar_lote([dict(R.RAV4_A), dict(R.RAV4_B)], config)
    if len(veredictos) != 2:
        problemas.append(f"dos gemelos deberian dar 2 entradas, hay {len(veredictos)}")
    for veredicto in veredictos.values():
        if veredicto.veredicto != VEREDICTO_ADVERTENCIA or "R12" not in veredicto.codigos:
            problemas.append("los gemelos deberian dar advertencia con R12")

    # La normalizacion no modifica el vehiculo original.
    original = dict(R.VEHICULO_OK, price=" 18500 ")
    copia = dict(original)
    normalizar_vehiculo(original)
    if original != copia:
        problemas.append("normalizar_vehiculo modifico el vehiculo original")

    # Los detalles son siempre texto.
    lote = [dict(R.VEHICULO_OK, model=""), dict(R.RAV4_A)]
    for veredicto in evaluar_lote(lote, config).values():
        for codigo, detalle in veredicto.detalles.items():
            if not isinstance(detalle, str):
                problemas.append(f"el detalle de {codigo} no es texto")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    if problemas:
        print(f"FALLOS en el evaluador: {len(problemas)}")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    print("EVALUADOR OK: veredicto ok / advertencia / error | 3 errores "
          "cuentan una vez | R02 y R12 aplicadas por lote")
    return 0


if __name__ == "__main__":
    sys.exit(_imprimir())
