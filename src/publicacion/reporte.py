# -*- coding: utf-8 -*-
"""Reporte publico del contrato v1 - CARRO_DATA_VE.

Pieza 12 de la Fase 2. Arma los tres JSON publicos del contrato v1 a partir
de los agregados ya calculados: latest.json, history.json y health.json.

QUE HACE ESTE MODULO
--------------------
  1. `armar_latest`: junta meta, mercado, movimiento, cambios_precio,
     modelos y calidad (los 6 bloques de latest.json).
  2. `armar_history`: convierte las filas de D1 en la serie historica
     (un dia por fila, orden ascendente, sin fechas repetidas).
  3. `armar_health`: arma el estado del pipeline para UptimeRobot.
  4. `validar_latest`, `validar_history` y `validar_health`: comprueban el
     contrato y sus invariantes, y fallan con un mensaje claro.

QUE NO HACE, Y POR QUE
----------------------
  - No sube nada a R2: eso es de la pieza 10 (publicar_lote) y lo llama el
    orquestador.
  - No lee ni escribe en D1: eso es de la pieza 11 y lo llama el
    orquestador.
  - No sabe de reglas de negocio: no sabe que es un vehiculo ni que es una
    bajada de precio. Recibe los agregados ya calculados.
  - No escribe ficheros en disco: devuelve dicts.
  - No tiene reloj: el instante `generado_utc` entra por argumento.

REGLAS DE NEGOCIO QUE APLICA (contrato v1, docs/CONTRATO-DATOS.md)
------------------------------------------------------------------
  - Los 6 bloques de latest.json y los 57 campos totales del contrato
    (seccion 6).
  - En el JSON el campo es `codigo`; en D1 la columna es `codigo_regla`.
    El mapeo lo resuelve este modulo (seccion 3.6).
  - `movimiento` es null SOLO si `fecha_comparacion` es null (primer dia).
    Ese dia, los cuatro campos de movimiento de cada fila de `modelos` van
    en 0 porque el contrato los exige enteros.
  - `history.json` se reescribe entero: solo dias exitosos, orden
    ascendente por fecha, sin fechas repetidas y con `meta.dias` igual al
    numero de filas de la serie.
  - `health.json`: `estado` es "ok" o "fallo"; `mensaje_error` es null si
    el estado es "ok".
  - Los numeros salen sin decimales innecesarios (24500, no 24500.00).
  - `version_reglas` y `version_pipeline` salen de config; el rango de la
    mediana sale de `metricas.rango_mediana`, no se recalcula.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:  # Ejecucion normal: python -m src.main
    from src import config
except ImportError:  # Ejecucion directa: python src\publicacion\reporte.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src import config


__all__ = [
    "CAMPOS_CALIDAD",
    "CAMPOS_CAMBIOS",
    "CAMPOS_HEALTH",
    "CAMPOS_MERCADO",
    "CAMPOS_META_HISTORY",
    "CAMPOS_META_LATEST",
    "CAMPOS_MODELO",
    "CAMPOS_MOVIMIENTO",
    "CAMPOS_SERIE",
    "ErrorContrato",
    "TOTAL_CAMPOS_CONTRATO",
    "armar_health",
    "armar_history",
    "armar_latest",
    "validar_health",
    "validar_history",
    "validar_latest",
]


# ---------------------------------------------------------------------------
# Contrato v1: bloques y campos (docs/CONTRATO-DATOS.md)
# ---------------------------------------------------------------------------

CAMPOS_META_LATEST: Tuple[str, ...] = (
    "contrato_version",
    "fecha_reporte",
    "generado_utc",
    "fecha_comparacion",
    "version_reglas",
    "version_pipeline",
    "rango_mediana",
)

CAMPOS_MERCADO: Tuple[str, ...] = (
    "total_vehiculos",
    "sin_errores",
    "con_errores",
    "con_advertencias",
    "mediana_pedido_usd",
    "mediana_cierre_usd",
    "ventas_reales_total",
    "base_mediana",
)

CAMPOS_MOVIMIENTO: Tuple[str, ...] = (
    "nuevos",
    "desaparecidos",
    "desaparecidos_vendidos",
    "desaparecidos_retirados",
)

CAMPOS_CAMBIOS: Tuple[str, ...] = ("total", "bajadas", "subidas")

CAMPOS_MODELO: Tuple[str, ...] = (
    "marca",
    "modelo",
    "activos",
    "nuevos",
    "desaparecidos",
    "desaparecidos_vendidos",
    "desaparecidos_retirados",
    "mediana_pedido_usd",
)

CAMPOS_CALIDAD: Tuple[str, ...] = (
    "codigo",
    "nivel",
    "vehiculos_afectados",
    "ejemplos",
)

CAMPOS_META_HISTORY: Tuple[str, ...] = (
    "contrato_version",
    "generado_utc",
    "dias",
)

CAMPOS_SERIE: Tuple[str, ...] = (
    "fecha",
    "total_vehiculos",
    "sin_errores",
    "con_errores",
    "con_advertencias",
    "mediana_pedido_usd",
    "mediana_cierre_usd",
    "nuevos",
    "desaparecidos",
    "desaparecidos_vendidos",
    "desaparecidos_retirados",
    "cambios_bajadas",
    "cambios_subidas",
    "modelos",
)

CAMPOS_HEALTH: Tuple[str, ...] = (
    "estado",
    "fecha_ultimo_reporte",
    "ultimo_exito_utc",
    "ultimo_intento_utc",
    "mensaje_error",
    "version_pipeline",
)

TOTAL_CAMPOS_CONTRATO: int = (
    len(CAMPOS_META_LATEST)
    + len(CAMPOS_MERCADO)
    + len(CAMPOS_MOVIMIENTO)
    + len(CAMPOS_CAMBIOS)
    + len(CAMPOS_MODELO)
    + len(CAMPOS_CALIDAD)
    + len(CAMPOS_META_HISTORY)
    + len(CAMPOS_SERIE)
    + len(CAMPOS_HEALTH)
)
"""Los 57 campos del contrato v1, contados a partir de las constantes."""

BLOQUES_LATEST: Tuple[str, ...] = (
    "meta",
    "mercado",
    "movimiento",
    "cambios_precio",
    "modelos",
    "calidad",
)


# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------

class ErrorContrato(Exception):
    """El JSON no cumple el contrato v1 o una de sus invariantes."""


# Formatos del contrato v1 (seccion 2.2): fecha AAAA-MM-DD, instante con Z.
PATRON_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PATRON_INSTANTE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$"
)
PATRON_CODIGO_REGLA = re.compile(r"^R\d{2}$")
PATRON_NUMERO_TEXTO = re.compile(r"^[+-]?\d+(\.\d+)?$")


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _numero_publicable(valor: Any) -> Any:
    """Numero sin decimales innecesarios (24500, no 24500.00).

    Deja pasar None (mediana sin datos). Un float entero pasa a int; un
    float con decimales reales se redondea a 2. Un texto numerico plano
    (solo digitos y punto decimal) se convierte; cualquier otra cosa se
    deja como esta para que la validacion la delate. No se quitan comas:
    "19.500,50" es formato es-VE y convertirlo a ciegas daria 19.5.
    """
    if valor is None or isinstance(valor, bool):
        return valor
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float):
        if valor.is_integer():
            return int(valor)
        return round(valor, 2)
    if isinstance(valor, str):
        texto = valor.strip()
        if PATRON_NUMERO_TEXTO.match(texto):
            return _numero_publicable(float(texto))
        return valor
    return valor


def _exigir_claves(
    objeto: Any,
    esperadas: Sequence[str],
    contexto: str,
) -> None:
    """Comprueba que un objeto tiene EXACTAMENTE las claves esperadas."""
    if not isinstance(objeto, Mapping):
        raise ErrorContrato(contexto + " no es un objeto")
    actuales = set(objeto.keys())
    esperadas_set = set(esperadas)
    faltan = sorted(esperadas_set - actuales)
    sobran = sorted(actuales - esperadas_set)
    if faltan or sobran:
        partes: List[str] = []
        if faltan:
            partes.append("faltan: " + ", ".join(faltan))
        if sobran:
            partes.append("sobran: " + ", ".join(sobran))
        raise ErrorContrato(
            contexto + " no cumple el contrato v1 (" + "; ".join(partes) + ")"
        )


def _exigir_entero(valor: Any, contexto: str) -> None:
    """Comprueba que un conteo es un entero >= 0 (nunca null)."""
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ErrorContrato(
            contexto + " tiene que ser un entero, no "
            + type(valor).__name__
        )
    if valor < 0:
        raise ErrorContrato(contexto + " no puede ser negativo")


def _exigir_mediana(valor: Any, contexto: str) -> None:
    """Comprueba que una mediana es un numero o null."""
    if valor is None:
        return
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ErrorContrato(
            contexto + " tiene que ser un numero o null, no "
            + type(valor).__name__
        )


def _exigir_fecha(valor: Any, contexto: str) -> None:
    """Comprueba el formato AAAA-MM-DD del contrato (seccion 2.2)."""
    if not isinstance(valor, str) or not PATRON_FECHA.match(valor):
        raise ErrorContrato(
            contexto + " tiene que ser una fecha AAAA-MM-DD, no "
            + repr(valor)
        )


def _exigir_fecha_o_nulo(valor: Any, contexto: str) -> None:
    """Fecha AAAA-MM-DD o null."""
    if valor is None:
        return
    _exigir_fecha(valor, contexto)


def _exigir_instante(valor: Any, contexto: str) -> None:
    """Comprueba el formato ISO-8601 con Z del contrato (seccion 2.2)."""
    if not isinstance(valor, str) or not PATRON_INSTANTE.match(valor):
        raise ErrorContrato(
            contexto + " tiene que ser un instante ISO-8601 con Z, no "
            + repr(valor)
        )


def _exigir_instante_o_nulo(valor: Any, contexto: str) -> None:
    """Instante ISO-8601 con Z o null."""
    if valor is None:
        return
    _exigir_instante(valor, contexto)


def _orden_modelo(fila: Mapping[str, Any]) -> int:
    """Posicion del modelo en config.MODELOS_VIGILADOS; desconocidos al final."""
    marca = fila.get("marca")
    modelo = fila.get("modelo")
    for indice, vigilado in enumerate(config.MODELOS_VIGILADOS):
        if (vigilado.marca, vigilado.modelo) == (marca, modelo):
            return indice
    return len(config.MODELOS_VIGILADOS)


def _ordenar_modelos(
    modelos: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Ordena por config.MODELOS_VIGILADOS; los desconocidos al final.

    `sorted` es estable: los modelos que no estan en config conservan entre
    si el orden en que llegaron.
    """
    return sorted(modelos, key=_orden_modelo)


def _normalizar_modelo(fila: Any) -> Dict[str, Any]:
    """Una fila de `modelos` con las 8 claves del contrato."""
    if not isinstance(fila, Mapping):
        raise ErrorContrato("una fila de modelos no es un objeto")
    return {
        "marca": fila.get("marca"),
        "modelo": fila.get("modelo"),
        "activos": _numero_publicable(fila.get("activos")),
        "nuevos": _numero_publicable(fila.get("nuevos")),
        "desaparecidos": _numero_publicable(fila.get("desaparecidos")),
        "desaparecidos_vendidos": _numero_publicable(
            fila.get("desaparecidos_vendidos")),
        "desaparecidos_retirados": _numero_publicable(
            fila.get("desaparecidos_retirados")),
        "mediana_pedido_usd": _numero_publicable(
            fila.get("mediana_pedido_usd")),
    }


def _normalizar_calidad(entrada: Any) -> Dict[str, Any]:
    """Una entrada de `calidad` con el mapeo codigo_regla -> codigo (3.6)."""
    if not isinstance(entrada, Mapping):
        raise ErrorContrato("una entrada de calidad no es un objeto")
    codigo = entrada.get("codigo")
    if codigo is None:
        codigo = entrada.get("codigo_regla")
    ejemplos = entrada.get("ejemplos") or []
    if isinstance(ejemplos, str):
        ejemplos = [ejemplos]
    return {
        "codigo": codigo,
        "nivel": entrada.get("nivel"),
        "vehiculos_afectados": _numero_publicable(
            entrada.get("vehiculos_afectados")),
        "ejemplos": list(ejemplos),
    }


def _bloque_cambios(cambios: Any) -> Dict[str, Any]:
    """El bloque de cambios de precio, venga como dict o como objeto."""
    if isinstance(cambios, Mapping):
        base = cambios
    elif hasattr(cambios, "bloque_cambios_precio"):
        base = cambios.bloque_cambios_precio()
    else:
        raise TypeError(
            "cambios tiene que ser un dict o tener bloque_cambios_precio()"
        )
    return {
        campo: _numero_publicable(base.get(campo)) for campo in CAMPOS_CAMBIOS
    }


# ---------------------------------------------------------------------------
# latest.json
# ---------------------------------------------------------------------------

def armar_latest(
    metricas: Any,
    presencia: Any,
    cambios: Any,
    fecha_comparacion: Optional[str],
    generado_utc: str,
) -> Dict[str, Any]:
    """Arma latest.json: los 6 bloques del contrato v1 (seccion 3).

    `metricas` trae `.mercado()`, `.calidad()`, `.fecha_reporte` y
    `.rango_mediana`. `presencia` trae `.bloque_movimiento()` y
    `.bloque_modelos()`. `cambios` es el bloque de 3 claves de la pieza 9.
    """
    mercado = {
        campo: _numero_publicable(metricas.mercado().get(campo))
        for campo in CAMPOS_MERCADO
    }

    calidad = sorted(
        (_normalizar_calidad(entrada) for entrada in metricas.calidad()),
        key=lambda entrada: str(entrada["codigo"]),
    )

    modelos = _ordenar_modelos([
        _normalizar_modelo(fila) for fila in presencia.bloque_modelos()
    ])

    movimiento = presencia.bloque_movimiento()
    if fecha_comparacion is None:
        movimiento = None
        for fila in modelos:
            for campo in CAMPOS_MOVIMIENTO:
                fila[campo] = 0

    meta = {
        "contrato_version": config.CONTRATO_VERSION,
        "fecha_reporte": metricas.fecha_reporte,
        "generado_utc": generado_utc,
        "fecha_comparacion": fecha_comparacion,
        "version_reglas": config.VERSION_REGLAS,
        "version_pipeline": config.VERSION_PIPELINE,
        "rango_mediana": dict(metricas.rango_mediana),
    }

    latest = {
        "meta": meta,
        "mercado": mercado,
        "movimiento": None if movimiento is None else dict(movimiento),
        "cambios_precio": _bloque_cambios(cambios),
        "modelos": modelos,
        "calidad": calidad,
    }
    validar_latest(latest)
    return latest


# ---------------------------------------------------------------------------
# history.json
# ---------------------------------------------------------------------------

def _modelo_desde_fila(fila: Any) -> Dict[str, Any]:
    """Una fila de `metricas_modelo` (D1) como fila de `modelos` del JSON."""
    if not isinstance(fila, Mapping):
        raise ErrorContrato("una fila de metricas_modelo no es un objeto")
    return {
        "marca": fila.get("marca"),
        "modelo": fila.get("modelo"),
        "activos": _numero_publicable(fila.get("activos")),
        "nuevos": _numero_publicable(fila.get("nuevos")),
        "desaparecidos": _numero_publicable(fila.get("desaparecidos")),
        "desaparecidos_vendidos": _numero_publicable(
            fila.get("desaparecidos_vendidos")),
        "desaparecidos_retirados": _numero_publicable(
            fila.get("desaparecidos_retirados")),
        "mediana_pedido_usd": _numero_publicable(
            fila.get("mediana_pedido_usd")),
    }


def _fila_serie(
    fila: Mapping[str, Any],
    modelos: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Una fila de la serie: los 14 campos de la seccion 4.2."""
    return {
        "fecha": fila.get("fecha_reporte"),
        "total_vehiculos": _numero_publicable(fila.get("total_vehiculos")),
        "sin_errores": _numero_publicable(fila.get("sin_errores")),
        "con_errores": _numero_publicable(fila.get("con_errores")),
        "con_advertencias": _numero_publicable(fila.get("con_advertencias")),
        "mediana_pedido_usd": _numero_publicable(
            fila.get("mediana_pedido_usd")),
        "mediana_cierre_usd": _numero_publicable(
            fila.get("mediana_cierre_usd")),
        "nuevos": _numero_publicable(fila.get("nuevos")),
        "desaparecidos": _numero_publicable(fila.get("desaparecidos")),
        "desaparecidos_vendidos": _numero_publicable(
            fila.get("desaparecidos_vendidos")),
        "desaparecidos_retirados": _numero_publicable(
            fila.get("desaparecidos_retirados")),
        "cambios_bajadas": _numero_publicable(fila.get("cambios_bajadas")),
        "cambios_subidas": _numero_publicable(fila.get("cambios_subidas")),
        "modelos": _ordenar_modelos(list(modelos)),
    }


def _generado_de(filas_diario: Sequence[Any]) -> str:
    """El generado_utc mas reciente de las filas, o cadena vacia."""
    valores = [
        fila.get("generado_utc")
        for fila in filas_diario
        if isinstance(fila, Mapping) and fila.get("generado_utc")
    ]
    if not valores:
        return ""
    return str(max(valores))


def armar_history(
    filas_diario: Sequence[Mapping[str, Any]],
    filas_modelo: Sequence[Mapping[str, Any]],
    generado_utc: Optional[str] = None,
) -> Dict[str, Any]:
    """Arma history.json: la serie historica del contrato v1 (seccion 4).

    `filas_diario` son las filas de D1 `reporte_diario` (una por dia
    exitoso) y `filas_modelo` las de `metricas_modelo`. Si `generado_utc`
    no se pasa, se usa el mas reciente de las filas.
    """
    modelos_por_fecha: Dict[str, List[Dict[str, Any]]] = {}
    for fila in filas_modelo:
        if not isinstance(fila, Mapping):
            continue
        fecha = fila.get("fecha_reporte")
        modelos_por_fecha.setdefault(fecha, []).append(
            _modelo_desde_fila(fila)
        )

    por_fecha: Dict[str, Mapping[str, Any]] = {}
    for fila in filas_diario:
        if not isinstance(fila, Mapping):
            continue
        fecha = fila.get("fecha_reporte")
        if fecha is None:
            continue
        por_fecha[fecha] = fila  # si se repite, gana la ultima

    serie = [
        _fila_serie(por_fecha[fecha], modelos_por_fecha.get(fecha, []))
        for fecha in sorted(por_fecha)
    ]

    instante = (
        generado_utc
        if generado_utc is not None
        else _generado_de(filas_diario)
    )
    if not instante:
        raise ErrorContrato(
            "history.meta.generado_utc no se puede resolver: pasa "
            "generado_utc o incluye generado_utc en las filas de "
            "reporte_diario"
        )

    history = {
        "meta": {
            "contrato_version": config.CONTRATO_VERSION,
            "generado_utc": instante,
            "dias": len(serie),
        },
        "serie": serie,
    }
    validar_history(history)
    return history


# ---------------------------------------------------------------------------
# health.json
# ---------------------------------------------------------------------------

def armar_health(
    estado: str,
    fecha_ultimo_reporte: Optional[str],
    ultimo_exito_utc: Optional[str],
    ultimo_intento_utc: str,
    mensaje_error: Optional[str],
) -> Dict[str, Any]:
    """Arma health.json: el estado del pipeline (seccion 5).

    `estado` es "ok" o "fallo". Con "ok" el mensaje_error se fuerza a null;
    con "fallo" el mensaje es obligatorio.
    """
    if estado not in ("ok", "fallo"):
        raise ErrorContrato(
            "estado tiene que ser 'ok' o 'fallo', no " + repr(estado)
        )
    if estado == "ok":
        mensaje = None
    else:
        if not mensaje_error:
            raise ErrorContrato(
                "estado 'fallo' exige un mensaje_error con el texto del fallo"
            )
        mensaje = str(mensaje_error)

    health = {
        "estado": estado,
        "fecha_ultimo_reporte": fecha_ultimo_reporte,
        "ultimo_exito_utc": ultimo_exito_utc,
        "ultimo_intento_utc": ultimo_intento_utc,
        "mensaje_error": mensaje,
        "version_pipeline": config.VERSION_PIPELINE,
    }
    validar_health(health)
    return health


# ---------------------------------------------------------------------------
# Validacion del contrato y de las invariantes
# ---------------------------------------------------------------------------

def validar_latest(d: Any) -> None:
    """Valida latest.json contra la seccion 3 y sus invariantes (3.8)."""
    _exigir_claves(d, BLOQUES_LATEST, "latest")

    meta = d["meta"]
    _exigir_claves(meta, CAMPOS_META_LATEST, "latest.meta")
    if meta.get("contrato_version") != config.CONTRATO_VERSION:
        raise ErrorContrato(
            "latest.meta.contrato_version no es "
            + str(config.CONTRATO_VERSION)
        )
    _exigir_fecha(meta.get("fecha_reporte"), "latest.meta.fecha_reporte")
    _exigir_instante(meta.get("generado_utc"), "latest.meta.generado_utc")
    _exigir_fecha_o_nulo(meta.get("fecha_comparacion"),
                         "latest.meta.fecha_comparacion")
    rango = meta.get("rango_mediana")
    _exigir_claves(rango, ("min_usd", "max_usd"), "latest.meta.rango_mediana")

    mercado = d["mercado"]
    _exigir_claves(mercado, CAMPOS_MERCADO, "latest.mercado")
    for campo in ("total_vehiculos", "sin_errores", "con_errores",
                  "con_advertencias", "ventas_reales_total", "base_mediana"):
        _exigir_entero(mercado[campo], "latest.mercado." + campo)
    _exigir_mediana(mercado["mediana_pedido_usd"],
                    "latest.mercado.mediana_pedido_usd")
    _exigir_mediana(mercado["mediana_cierre_usd"],
                    "latest.mercado.mediana_cierre_usd")

    cambios = d["cambios_precio"]
    _exigir_claves(cambios, CAMPOS_CAMBIOS, "latest.cambios_precio")
    for campo in CAMPOS_CAMBIOS:
        _exigir_entero(cambios[campo], "latest.cambios_precio." + campo)

    modelos = d["modelos"]
    if not isinstance(modelos, list):
        raise ErrorContrato("latest.modelos tiene que ser un array")
    for indice, fila in enumerate(modelos):
        contexto = "latest.modelos[" + str(indice) + "]"
        _exigir_claves(fila, CAMPOS_MODELO, contexto)
        for campo in ("activos", "nuevos", "desaparecidos",
                      "desaparecidos_vendidos", "desaparecidos_retirados"):
            _exigir_entero(fila[campo], contexto + "." + campo)
        _exigir_mediana(fila["mediana_pedido_usd"],
                        contexto + ".mediana_pedido_usd")

    calidad = d["calidad"]
    if not isinstance(calidad, list):
        raise ErrorContrato("latest.calidad tiene que ser un array")
    for indice, entrada in enumerate(calidad):
        contexto = "latest.calidad[" + str(indice) + "]"
        _exigir_claves(entrada, CAMPOS_CALIDAD, contexto)
        if entrada["nivel"] not in ("error", "advertencia"):
            raise ErrorContrato(
                contexto + ".nivel tiene que ser 'error' o 'advertencia', no "
                + repr(entrada["nivel"])
            )
        codigo = entrada["codigo"]
        if (not isinstance(codigo, str)
                or not PATRON_CODIGO_REGLA.match(codigo)):
            raise ErrorContrato(
                contexto + ".codigo tiene que ser un codigo de regla "
                "(R01-R14), no " + repr(codigo)
            )
        _exigir_entero(entrada["vehiculos_afectados"],
                       contexto + ".vehiculos_afectados")
        if not isinstance(entrada["ejemplos"], list):
            raise ErrorContrato(contexto + ".ejemplos tiene que ser un array")

    movimiento = d["movimiento"]
    if movimiento is None:
        if meta.get("fecha_comparacion") is not None:
            raise ErrorContrato(
                "latest.movimiento es null pero fecha_comparacion no lo es"
            )
        for fila in modelos:
            for campo in CAMPOS_MOVIMIENTO:
                if fila[campo] != 0:
                    raise ErrorContrato(
                        "el primer dia, latest.modelos[]. "
                        + campo + " tiene que ser 0"
                    )
    else:
        _exigir_claves(movimiento, CAMPOS_MOVIMIENTO, "latest.movimiento")
        if meta.get("fecha_comparacion") is None:
            raise ErrorContrato(
                "latest.movimiento no es null pero fecha_comparacion si"
            )
        for campo in CAMPOS_MOVIMIENTO:
            _exigir_entero(movimiento[campo], "latest.movimiento." + campo)

    # Invariantes del contrato (seccion 3.8).
    total = mercado["total_vehiculos"]
    sin_errores = mercado["sin_errores"]
    con_errores = mercado["con_errores"]
    if total != sin_errores + con_errores:
        raise ErrorContrato(
            "invariante rota: total_vehiculos ("
            + str(total) + ") != sin_errores ("
            + str(sin_errores) + ") + con_errores ("
            + str(con_errores) + ")"
        )
    if mercado["con_advertencias"] > sin_errores:
        raise ErrorContrato(
            "invariante rota: con_advertencias ("
            + str(mercado["con_advertencias"])
            + ") > sin_errores (" + str(sin_errores) + ")"
        )
    if (mercado["mediana_pedido_usd"] is not None
            and mercado["base_mediana"] <= 0):
        raise ErrorContrato(
            "invariante rota: hay mediana_pedido_usd pero base_mediana es 0"
        )
    if cambios["total"] != cambios["bajadas"] + cambios["subidas"]:
        raise ErrorContrato(
            "invariante rota: cambios_precio.total != bajadas + subidas"
        )
    if movimiento is not None:
        if (movimiento["desaparecidos"]
                != movimiento["desaparecidos_vendidos"]
                + movimiento["desaparecidos_retirados"]):
            raise ErrorContrato(
                "invariante rota: desaparecidos != vendidos + retirados"
            )
    for indice, fila in enumerate(modelos):
        if (fila["desaparecidos"]
                != fila["desaparecidos_vendidos"]
                + fila["desaparecidos_retirados"]):
            raise ErrorContrato(
                "invariante rota en latest.modelos["
                + str(indice) + "]: desaparecidos != vendidos + retirados"
            )


def validar_history(d: Any) -> None:
    """Valida history.json contra la seccion 4 y sus invariantes."""
    _exigir_claves(d, ("meta", "serie"), "history")

    meta = d["meta"]
    _exigir_claves(meta, CAMPOS_META_HISTORY, "history.meta")
    if meta.get("contrato_version") != config.CONTRATO_VERSION:
        raise ErrorContrato(
            "history.meta.contrato_version no es "
            + str(config.CONTRATO_VERSION)
        )
    _exigir_instante(meta.get("generado_utc"), "history.meta.generado_utc")
    _exigir_entero(meta.get("dias"), "history.meta.dias")

    serie = d["serie"]
    if not isinstance(serie, list):
        raise ErrorContrato("history.serie tiene que ser un array")
    if meta["dias"] != len(serie):
        raise ErrorContrato(
            "invariante rota: history.meta.dias ("
            + str(meta["dias"]) + ") != numero de filas de la serie ("
            + str(len(serie)) + ")"
        )

    fechas: List[str] = []
    for indice, fila in enumerate(serie):
        contexto = "history.serie[" + str(indice) + "]"
        _exigir_claves(fila, CAMPOS_SERIE, contexto)
        fecha = fila["fecha"]
        _exigir_fecha(fecha, contexto + ".fecha")
        fechas.append(fecha)

        for campo in ("total_vehiculos", "sin_errores", "con_errores",
                      "con_advertencias", "nuevos", "desaparecidos",
                      "desaparecidos_vendidos", "desaparecidos_retirados",
                      "cambios_bajadas", "cambios_subidas"):
            _exigir_entero(fila[campo], contexto + "." + campo)
        _exigir_mediana(fila["mediana_pedido_usd"],
                        contexto + ".mediana_pedido_usd")
        _exigir_mediana(fila["mediana_cierre_usd"],
                        contexto + ".mediana_cierre_usd")

        if (fila["total_vehiculos"]
                != fila["sin_errores"] + fila["con_errores"]):
            raise ErrorContrato(
                contexto + ": total_vehiculos != sin_errores + con_errores"
            )
        if fila["con_advertencias"] > fila["sin_errores"]:
            raise ErrorContrato(
                contexto + ": con_advertencias > sin_errores"
            )
        if (fila["desaparecidos"]
                != fila["desaparecidos_vendidos"]
                + fila["desaparecidos_retirados"]):
            raise ErrorContrato(
                contexto + ": desaparecidos != vendidos + retirados"
            )

        modelos = fila["modelos"]
        if not isinstance(modelos, list):
            raise ErrorContrato(contexto + ".modelos tiene que ser un array")
        for posicion, modelo in enumerate(modelos):
            subcontexto = contexto + ".modelos[" + str(posicion) + "]"
            _exigir_claves(modelo, CAMPOS_MODELO, subcontexto)
            for campo in ("activos", "nuevos", "desaparecidos",
                          "desaparecidos_vendidos",
                          "desaparecidos_retirados"):
                _exigir_entero(modelo[campo], subcontexto + "." + campo)
            _exigir_mediana(modelo["mediana_pedido_usd"],
                            subcontexto + ".mediana_pedido_usd")
            if (modelo["desaparecidos"]
                    != modelo["desaparecidos_vendidos"]
                    + modelo["desaparecidos_retirados"]):
                raise ErrorContrato(
                    subcontexto + ": desaparecidos != vendidos + retirados"
                )

    if fechas != sorted(fechas):
        raise ErrorContrato(
            "history.serie no esta ordenada por fecha ascendente"
        )
    if len(set(fechas)) != len(fechas):
        raise ErrorContrato("history.serie tiene fechas repetidas")


def validar_health(d: Any) -> None:
    """Valida health.json contra la seccion 5."""
    _exigir_claves(d, CAMPOS_HEALTH, "health")
    estado = d["estado"]
    if estado not in ("ok", "fallo"):
        raise ErrorContrato(
            "health.estado tiene que ser 'ok' o 'fallo', no " + repr(estado)
        )
    if estado == "ok" and d["mensaje_error"] is not None:
        raise ErrorContrato(
            "health.estado es 'ok' pero mensaje_error no es null"
        )
    if estado == "fallo" and not d["mensaje_error"]:
        raise ErrorContrato(
            "health.estado es 'fallo' y falta mensaje_error"
        )
    _exigir_fecha_o_nulo(d["fecha_ultimo_reporte"],
                         "health.fecha_ultimo_reporte")
    _exigir_instante_o_nulo(d["ultimo_exito_utc"],
                            "health.ultimo_exito_utc")
    _exigir_instante(d["ultimo_intento_utc"],
                     "health.ultimo_intento_utc")
    if not d["version_pipeline"]:
        raise ErrorContrato("health.version_pipeline esta vacio")


# ---------------------------------------------------------------------------
# Autoverificacion: python src\publicacion\reporte.py
# ---------------------------------------------------------------------------

class _MetricasEjemplo:
    """Objeto minimo con la interfaz que usa armar_latest."""

    fecha_reporte = "2026-12-10"
    rango_mediana = {
        "min_usd": config.PRECIO_MIN,
        "max_usd": config.PRECIO_MAX,
    }

    def mercado(self) -> Dict[str, Any]:
        return {
            "total_vehiculos": 100,
            "sin_errores": 95,
            "con_errores": 5,
            "con_advertencias": 20,
            "mediana_pedido_usd": 24500,
            "mediana_cierre_usd": 15900,
            "ventas_reales_total": 470,
            "base_mediana": 80,
        }

    def calidad(self) -> List[Dict[str, Any]]:
        return [
            {"codigo": "R10", "nivel": "advertencia",
             "vehiculos_afectados": 2, "ejemplos": ["a", "b"]},
        ]


class _PresenciaEjemplo:
    """Objeto minimo con la interfaz que usa armar_latest."""

    def bloque_movimiento(self) -> Dict[str, Any]:
        return {
            "nuevos": 3,
            "desaparecidos": 2,
            "desaparecidos_vendidos": 1,
            "desaparecidos_retirados": 1,
        }

    def bloque_modelos(self) -> List[Dict[str, Any]]:
        return [{
            "marca": "Toyota",
            "modelo": "Corolla",
            "activos": 10,
            "nuevos": 1,
            "desaparecidos": 2,
            "desaparecidos_vendidos": 1,
            "desaparecidos_retirados": 1,
            "mediana_pedido_usd": 18500,
        }]


def _filas_ejemplo() -> List[Dict[str, Any]]:
    """Dos dias de reporte_diario para la autoverificacion."""
    base = {
        "total_vehiculos": 10,
        "sin_errores": 9,
        "con_errores": 1,
        "con_advertencias": 2,
        "mediana_pedido_usd": 10000,
        "mediana_cierre_usd": 9000,
        "nuevos": 1,
        "desaparecidos": 1,
        "desaparecidos_vendidos": 1,
        "desaparecidos_retirados": 0,
        "cambios_bajadas": 1,
        "cambios_subidas": 0,
        "generado_utc": "2026-12-10T06:30:00Z",
    }
    dia1 = dict(base, fecha_reporte="2026-12-09", total_vehiculos=10,
                sin_errores=9, con_errores=1)
    dia2 = dict(base, fecha_reporte="2026-12-10", total_vehiculos=12,
                sin_errores=11, con_errores=1, cambios_bajadas=2,
                cambios_subidas=1)
    return [dia2, dia1]


def _autoverificar() -> List[str]:
    """Comprueba los tres armados, las invariantes y el mapeo de codigo."""
    problemas: List[str] = []
    generado = "2026-12-10T06:30:00Z"
    cambios = {"total": 3, "bajadas": 2, "subidas": 1}

    # Los 57 campos del contrato salen de las constantes.
    if TOTAL_CAMPOS_CONTRATO != 57:
        problemas.append(
            "TOTAL_CAMPOS_CONTRATO es " + str(TOTAL_CAMPOS_CONTRATO)
            + ", deberia ser 57"
        )

    # latest con los 6 bloques.
    latest = armar_latest(_MetricasEjemplo(), _PresenciaEjemplo(), cambios,
                          "2026-12-09", generado)
    if set(latest) != set(BLOQUES_LATEST):
        problemas.append("latest no tiene exactamente los 6 bloques")
    if latest["calidad"][0]["codigo"] != "R10":
        problemas.append("la calidad no conserva el codigo de la regla")
    if latest["mercado"]["total_vehiculos"] != 100:
        problemas.append("el mercado no sale de las metricas")

    # Primer dia: movimiento null, fecha_comparacion null y modelos a cero.
    primero = armar_latest(_MetricasEjemplo(), _PresenciaEjemplo(), cambios,
                           None, generado)
    if primero["movimiento"] is not None:
        problemas.append("el primer dia el movimiento deberia ser null")
    if primero["meta"]["fecha_comparacion"] is not None:
        problemas.append("el primer dia fecha_comparacion deberia ser null")
    for campo in CAMPOS_MOVIMIENTO:
        if primero["modelos"][0][campo] != 0:
            problemas.append(
                "el primer dia el movimiento del modelo deberia ser 0"
            )
            break

    # El mapeo codigo_regla -> codigo.
    class _MetricasCodigoRegla(_MetricasEjemplo):
        def calidad(self):
            return [{"codigo_regla": "R03", "nivel": "error",
                     "vehiculos_afectados": 1, "ejemplos": ["x"]}]

    con_mapeo = armar_latest(_MetricasCodigoRegla(), _PresenciaEjemplo(),
                             cambios, "2026-12-09", generado)
    if con_mapeo["calidad"][0]["codigo"] != "R03":
        problemas.append("el mapeo codigo_regla -> codigo no funciona")

    # Invariante rota: total != sin_errores + con_errores.
    class _MetricasRotas(_MetricasEjemplo):
        def mercado(self):
            datos = super().mercado()
            datos["total_vehiculos"] = 999
            return datos

    try:
        armar_latest(_MetricasRotas(), _PresenciaEjemplo(), cambios,
                     "2026-12-09", generado)
    except ErrorContrato as error:
        if "total_vehiculos" not in str(error):
            problemas.append("la invariante rota no nombra total_vehiculos")
    else:
        problemas.append("una invariante rota no produjo ErrorContrato")

    # history: orden ascendente, dias y numeros sin decimales.
    history = armar_history(_filas_ejemplo(), [], generado_utc=generado)
    if history["meta"]["dias"] != 2:
        problemas.append("history.meta.dias deberia ser 2")
    fechas = [fila["fecha"] for fila in history["serie"]]
    if fechas != sorted(fechas):
        problemas.append("la serie no esta ordenada por fecha")
    if history["serie"][0]["mediana_pedido_usd"] != 10000:
        problemas.append("la mediana de la serie no es un entero publicable")

    # health ok y fallo.
    ok = armar_health("ok", "2026-12-10", generado, generado, None)
    if ok["mensaje_error"] is not None:
        problemas.append("health ok deberia tener mensaje_error null")
    fallo = armar_health("fallo", "2026-12-09", generado, generado,
                         "TimeoutError: sin respuesta")
    if "TimeoutError" not in str(fallo["mensaje_error"]):
        problemas.append("health fallo pierde el mensaje de error")

    # Orden de modelos: config primero y desconocidos al final, en ambos JSON.
    class _PresenciaDesordenada(_PresenciaEjemplo):
        def bloque_modelos(self):
            return [
                {"marca": "Otra", "modelo": "Rara", "activos": 1,
                 "nuevos": 0, "desaparecidos": 0,
                 "desaparecidos_vendidos": 0,
                 "desaparecidos_retirados": 0,
                 "mediana_pedido_usd": None},
                {"marca": "Toyota", "modelo": "4Runner", "activos": 1,
                 "nuevos": 0, "desaparecidos": 0,
                 "desaparecidos_vendidos": 0,
                 "desaparecidos_retirados": 0,
                 "mediana_pedido_usd": None},
                {"marca": "Toyota", "modelo": "Corolla", "activos": 1,
                 "nuevos": 0, "desaparecidos": 0,
                 "desaparecidos_vendidos": 0,
                 "desaparecidos_retirados": 0,
                 "mediana_pedido_usd": None},
            ]

    ordenado = armar_latest(_MetricasEjemplo(), _PresenciaDesordenada(),
                            cambios, "2026-12-09", generado)
    pares = [(fila["marca"], fila["modelo"]) for fila in ordenado["modelos"]]
    if pares != [("Toyota", "Corolla"), ("Toyota", "4Runner"),
                 ("Otra", "Rara")]:
        problemas.append("latest no ordena los modelos por config")

    modelos_historia = [
        {"fecha_reporte": "2026-12-10", "marca": "Toyota",
         "modelo": "4Runner", "activos": 1, "nuevos": 0,
         "desaparecidos": 0, "desaparecidos_vendidos": 0,
         "desaparecidos_retirados": 0, "mediana_pedido_usd": None},
        {"fecha_reporte": "2026-12-10", "marca": "Toyota",
         "modelo": "Corolla", "activos": 1, "nuevos": 0,
         "desaparecidos": 0, "desaparecidos_vendidos": 0,
         "desaparecidos_retirados": 0, "mediana_pedido_usd": None},
    ]
    historia_modelos = armar_history(_filas_ejemplo(), modelos_historia,
                                     generado_utc=generado)
    pares_historia = [
        (fila["marca"], fila["modelo"])
        for fila in historia_modelos["serie"][-1]["modelos"]
    ]
    if pares_historia != [("Toyota", "Corolla"), ("Toyota", "4Runner")]:
        problemas.append("history no ordena los modelos por config")

    # generado_utc de history: nunca vacio.
    try:
        armar_history([], [])
    except ErrorContrato as error:
        if "generado_utc" not in str(error):
            problemas.append("history sin generado_utc no lo nombra")
    else:
        problemas.append("history sin generado_utc no fallo")

    # Un numero con coma no se convierte a ciegas.
    if _numero_publicable("19.500,50") != "19.500,50":
        problemas.append("un numero con coma se malinterpreta")

    # Formatos y nivel de calidad.
    class _MetricasFechaMala(_MetricasEjemplo):
        fecha_reporte = "10/12/2026"

    try:
        armar_latest(_MetricasFechaMala(), _PresenciaEjemplo(), cambios,
                     "2026-12-09", generado)
    except ErrorContrato:
        pass
    else:
        problemas.append("una fecha_reporte invalida no produjo ErrorContrato")

    class _MetricasCalidadMala(_MetricasEjemplo):
        def calidad(self):
            return [{"codigo": "R10", "nivel": "WARNING",
                     "vehiculos_afectados": 1, "ejemplos": []}]

    try:
        armar_latest(_MetricasCalidadMala(), _PresenciaEjemplo(), cambios,
                     "2026-12-09", generado)
    except ErrorContrato:
        pass
    else:
        problemas.append("un nivel de calidad invalido no produjo ErrorContrato")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    if problemas:
        print("FALLOS en el reporte: " + str(len(problemas)))
        for problema in problemas:
            print("  - " + problema)
        return 1
    print(
        "REPORTE OK: latest, history y health del contrato v1 ("
        + str(TOTAL_CAMPOS_CONTRATO) + " campos) sin red ni disco"
    )
    return 0


if __name__ == "__main__":
    sys.exit(_imprimir())
