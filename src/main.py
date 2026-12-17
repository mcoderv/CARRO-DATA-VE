# -*- coding: utf-8 -*-
"""Orquestador del pipeline - CARRO_DATA_VE.

Pieza 13 de la Fase 2. Corre una corrida completa, de principio a fin, y la
hace idempotente: la fecha de reporte en VET es la clave.

QUE HACE ESTE MODULO
--------------------
  1. Calcula la fecha de reporte (VET) y abre la corrida en D1.corridas.
  2. Extrae el catalogo y el feed de ventas (una peticion por endpoint).
  3. Sube los dos crudos VERBATIM a R2 y guarda sus claves y SHA-256.
  4. Evalua la calidad, calcula metricas, presencia y cambios de precio.
  5. Borra por fecha las 4 tablas del dia y las reescribe en D1.
  6. Actualiza las 2 tablas acumulativas (vehiculos_vistos y ventas_reales).
  7. Arma los 3 JSON del contrato v1 y los publica en R2.
  8. Cierra la corrida (ok o fallo) y escribe health.json SIEMPRE.

QUE NO HACE, Y POR QUE
----------------------
  - No decide reglas de calidad: eso es src/calidad/.
  - No inventa SQL: usa src/almacenamiento/d1.py (ESQUEMA, CLAVES_PRIMARIAS
    y DDL); las columnas no se escriben a mano.
  - No firma peticiones ni decide el bucket: eso es src/almacenamiento/r2.py.
  - No arma el JSON: eso es src/publicacion/reporte.py.
  - No recalcula medianas, conteos ni eventos: eso es src/metricas/.
  - No habla con la API real en las pruebas: los tres clientes se inyectan.

REGLAS DE NEGOCIO QUE APLICA
----------------------------
  - Idempotencia por fecha (D-024): antes de escribir el dia D se borra por
    fecha de las 4 tablas diarias; vehiculos_vistos y ventas_reales son
    acumulativas y se actualizan con upsert, nunca se borran.
  - Nunca JSON parcial: si un paso falla, latest.json NO se escribe.
  - health.json se escribe siempre, tambien en las corridas fallidas: es lo
    que vigila UptimeRobot, y la palabra que dispara la alerta es el valor
    de "estado".
  - El crudo se sube verbatim (D-004): los bytes de la respuesta, no un dict
    re-serializado.
  - El mensaje de error no lleva el token ni las credenciales.

Como se corre:
    python -m src.main     la corrida real (red y credenciales)
    python src\\main.py    la autoverificacion sin red (la usa el gate)
"""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # Ejecucion normal: python -m src.main
    from src import config
    from src import utilidades as ut
    from src.calidad import evaluador
    from src.extracto import cliente_api as cliente_api_mod
    from src.extracto import fuentes
    from src.metricas import cambios_precio, diarias
    from src.metricas import presencia as presencia_mod
    from src.almacenamiento import d1, r2
    from src.publicacion import reporte
except ImportError:  # Ejecucion directa: python src\main.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src import config
    from src import utilidades as ut
    from src.calidad import evaluador
    from src.extracto import cliente_api as cliente_api_mod
    from src.extracto import fuentes
    from src.metricas import cambios_precio, diarias
    from src.metricas import presencia as presencia_mod
    from src.almacenamiento import d1, r2
    from src.publicacion import reporte


__all__ = [
    "ErrorCorrida",
    "ResultadoCorrida",
    "SQL_BASE_DIA",
    "SQL_CATALOGO_AYER",
    "SQL_FECHA_COMPARACION_BASE",
    "SQL_CLAVE_CORRIDA_BASE",
    "SQL_DIAS",
    "SQL_FECHA_COMPARACION",
    "SQL_MODELOS_HISTORIA",
    "SQL_PRECIOS_PREVIOS",
    "SQL_VEHICULOS_VISTOS",
    "SQL_VENTAS_OBSERVADAS",
    "TABLAS_ACUMULATIVAS",
    "TABLAS_DIARIAS",
    "correr",
]

TABLAS_DIARIAS_FECHA_REPORTE: Tuple[str, ...] = (
    "reporte_diario",
    "metricas_modelo",
    "reglas_diarias",
)
"""Las 3 tablas diarias cuya columna de fecha es `fecha_reporte`."""

TABLAS_DIARIAS_FECHA: Tuple[str, ...] = ("cambios_precio",)
"""La tabla diaria cuya columna de fecha es `fecha` (no `fecha_reporte`)."""

TABLAS_DIARIAS: Tuple[str, ...] = (
    TABLAS_DIARIAS_FECHA_REPORTE + TABLAS_DIARIAS_FECHA
)
"""Las 4 tablas que se borran por fecha antes de reescribir el dia (D-024)."""

TABLAS_ACUMULATIVAS: Tuple[str, ...] = ("vehiculos_vistos", "ventas_reales")
"""Las 2 tablas que se actualizan con upsert y NUNCA se borran."""

# Las consultas de lectura, como constantes para que las pruebas puedan
# responderlas sin interpretar SQL.
SQL_FECHA_COMPARACION = (
    "SELECT fecha_reporte FROM reporte_diario "
    "WHERE fecha_reporte < ? ORDER BY fecha_reporte DESC LIMIT 1"
)
SQL_BASE_DIA = (
    "SELECT fecha_reporte, id_corrida, fecha_comparacion, id_corrida_base "
    "FROM reporte_diario WHERE fecha_reporte = ?"
)
"""Fila ya publicada de HOY, para reutilizar su base en una reejecucion."""

SQL_FECHA_COMPARACION_BASE = (
    "SELECT id_corrida FROM reporte_diario WHERE fecha_reporte = ?"
)
"""Corrida que genero el reporte del dia de referencia."""

SQL_CLAVE_CORRIDA_BASE = (
    "SELECT clave_r2_catalogo FROM corridas WHERE id_corrida = ?"
)
"""Clave del crudo base, por la cadena reporte_diario -> corridas (D-053)."""

SQL_DIAS = "SELECT * FROM reporte_diario ORDER BY fecha_reporte"
SQL_MODELOS_HISTORIA = (
    "SELECT * FROM metricas_modelo ORDER BY fecha_reporte, marca, modelo"
)
SQL_VEHICULOS_VISTOS = "SELECT * FROM vehiculos_vistos"
SQL_CATALOGO_AYER = (
    "SELECT * FROM vehiculos_vistos "
    "WHERE primera_vista <= ? AND ultima_vista >= ? "
    "ORDER BY id_vehiculo"
)
SQL_PRECIOS_PREVIOS = (
    "SELECT id_vehiculo, ultimo_precio_usd FROM vehiculos_vistos"
)
SQL_CAMBIOS_DEL_DIA = (
    "SELECT * FROM cambios_precio WHERE fecha = ?"
)
SQL_VENTAS_OBSERVADAS = (
    "SELECT slug, primera_observacion FROM ventas_reales"
)


# ---------------------------------------------------------------------------
# Resultado y error
# ---------------------------------------------------------------------------

class ErrorCorrida(Exception):
    """La corrida fallo. El mensaje no lleva credenciales ni el token."""

    def __init__(self, mensaje: str, health: Optional[Dict[str, Any]] = None):
        super().__init__(mensaje)
        self.health = health


@dataclass(frozen=True)
class ResultadoCorrida:
    """Lo que deja una corrida exitosa, para quien la inspeccione."""

    estado: str
    fecha_reporte: str
    id_corrida: str
    generado_utc: str
    duracion_s: float
    peticiones: int
    n_catalogo: int
    n_ventas: int
    latest: Dict[str, Any]
    history: Dict[str, Any]
    health: Dict[str, Any]
    filas_escritas: Dict[str, int] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _instante(momento: datetime) -> str:
    """Instante ISO-8601 con Z (contrato v1, seccion 2.2)."""
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _mensaje_seguro(error: BaseException) -> str:
    """Mensaje de error corto, sin credenciales ni token."""
    texto = type(error).__name__ + ": " + str(error)
    return texto[:500]


def _id_de(vehiculo: Any) -> Optional[str]:
    """La identidad del vehiculo como texto, o None si no tiene id."""
    if not isinstance(vehiculo, dict):
        return None
    valor = vehiculo.get("id")
    if valor is None or isinstance(valor, bool):
        return None
    texto = str(valor).strip()
    return texto or None


def _vehiculo_desde_visto(fila: Mapping[str, Any]) -> Dict[str, Any]:
    """Una fila de vehiculos_vistos como vehiculo del catalogo (para ayer)."""
    return {
        "id": fila.get("id_vehiculo"),
        "slug": fila.get("slug"),
        "brand": fila.get("marca"),
        "model": fila.get("modelo"),
        "version": fila.get("version"),
        "vehicle_type": fila.get("tipo"),
        "city_name": fila.get("ciudad"),
        "price": fila.get("ultimo_precio_usd"),
    }


def _actualizar_corrida(
    cliente_d1: Any,
    id_corrida: str,
    campos: Mapping[str, Any],
) -> None:
    """Upsert de la fila de la corrida con las columnas que se le pasen."""
    columnas = ["id_corrida"] + [
        nombre for nombre in campos if nombre != "id_corrida"
    ]
    fila = {"id_corrida": id_corrida}
    fila.update(campos)
    cliente_d1.escribir_filas(
        "corridas", columnas, [fila], d1.CLAVES_PRIMARIAS["corridas"]
    )


# ---------------------------------------------------------------------------
# Lectura del estado de D1
# ---------------------------------------------------------------------------

def _fecha_ultimo_reporte(cliente_d1: Any, fecha_str: str) -> Optional[str]:
    """El ultimo dia con reporte ANTERIOR al dia que se esta escribiendo."""
    respuesta = cliente_d1.leer(SQL_FECHA_COMPARACION, [fecha_str])
    if not respuesta.filas:
        return None
    return respuesta.filas[0].get("fecha_reporte")


@dataclass(frozen=True)
class BaseReporte:
    """La base report-to-report de una corrida (D-053).

    `id_corrida_base` es la corrida del reporte publicado contra el que se
    compara. Es None solo el primer dia (sin reporte previo). `catalogo` y
    `precios` salen del crudo de ESA corrida, no de la union de corridas del
    dia (D-053).
    """

    id_corrida_base: Optional[str]
    fecha_comparacion: Optional[str]
    catalogo: Optional[List[Dict[str, Any]]]
    precios: Dict[str, Any]


def _catalogo_del_crudo(contenido: bytes) -> List[Dict[str, Any]]:
    """Los vehiculos del crudo crudo de `/landing/catalog` (verbatim)."""
    datos = json.loads(contenido.decode("utf-8"))
    vehiculos = datos["data"]
    if not isinstance(vehiculos, list):
        raise ValueError("el crudo base no trae una lista en data")
    return [vehiculo for vehiculo in vehiculos if isinstance(vehiculo, dict)]


def _precios_del_catalogo(catalogo: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Precios de la base, indexados por id (texto y valor crudo)."""
    precios: Dict[str, Any] = {}
    for vehiculo in catalogo:
        identificador = _id_de(vehiculo)
        if identificador is None:
            continue
        precio = ut.a_numero(vehiculo.get("price"))
        if precio is None or precio <= 0:
            continue
        precios[identificador] = precio
        crudo = vehiculo.get("id")
        if crudo is not None:
            precios[crudo] = precio  # compatibilidad con id numerico (D-044)
    return precios


def _base_reporte(
    cliente_d1: Any,
    cliente_r2: Any,
    fecha_str: str,
) -> BaseReporte:
    """Resuelve y lee la base report-to-report (D-053).

    En una reejecucion del mismo dia se reutiliza la base ya guardada en la
    fila de `reporte_diario` de hoy: es lo que mantiene la idempotencia (la
    comparacion contra el mismo "ayer" en la primera y la segunda pasada).
    Si hoy aun no hay fila, se usa el ultimo dia exitoso anterior.

    Si hay dia previo pero el crudo no se puede leer, se propaga el error:
    la corrida falla y no se publican cifras inventadas.
    """
    fila_hoy = cliente_d1.leer(SQL_BASE_DIA, [fecha_str]).filas
    fila = fila_hoy[0] if fila_hoy else None
    id_base = fila.get("id_corrida_base") if fila is not None else None
    if id_base is not None:
        # Reejecucion: se reutiliza la base guardada, sin recalcularla.
        fecha_base = fila.get("fecha_comparacion")
    else:
        # Sin fila de hoy, o fila de hoy sin base (dia 1 o anterior a D-053):
        # base = el ultimo reporte con fecha_reporte < hoy.
        fecha_base = _fecha_ultimo_reporte(cliente_d1, fecha_str)
        if fecha_base is None:
            return BaseReporte(None, None, None, {})
        filas_previas = cliente_d1.leer(
            SQL_FECHA_COMPARACION_BASE, [fecha_base]
        ).filas
        if not filas_previas or not filas_previas[0].get("id_corrida"):
            raise ErrorCorrida(
                "no se encontro la corrida del reporte base " + str(fecha_base)
            )
        id_base = filas_previas[0].get("id_corrida")

    filas_clave = cliente_d1.leer(SQL_CLAVE_CORRIDA_BASE, [id_base]).filas
    if not filas_clave or not filas_clave[0].get("clave_r2_catalogo"):
        raise ErrorCorrida(
            "la corrida base " + str(id_base) + " no tiene clave_r2_catalogo"
        )
    clave = str(filas_clave[0]["clave_r2_catalogo"])
    contenido = cliente_r2.leer_bytes(clave).contenido
    catalogo = _catalogo_del_crudo(contenido)
    return BaseReporte(
        id_corrida_base=str(id_base),
        fecha_comparacion=fecha_base,
        catalogo=catalogo,
        precios=_precios_del_catalogo(catalogo),
    )


def _filas_diario(cliente_d1: Any) -> List[Dict[str, Any]]:
    """Todas las filas de reporte_diario (para la serie historica)."""
    return [dict(fila) for fila in cliente_d1.leer(SQL_DIAS).filas]


def _filas_modelo(cliente_d1: Any) -> List[Dict[str, Any]]:
    """Todas las filas de metricas_modelo (para la serie historica)."""
    return [dict(fila) for fila in cliente_d1.leer(SQL_MODELOS_HISTORIA).filas]


def _combinar_modelos(
    anteriores: Sequence[Mapping[str, Any]],
    nuevos: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """Une las filas de metricas_modelo sin duplicar (fecha, marca, modelo).

    En una reejecucion, las filas del dia ya estan en D1 y ademas se acaban
    de calcular: la ultima gana, para que la serie no repita el modelo.
    """
    posiciones: Dict[tuple, int] = {}
    resultado: List[Dict[str, Any]] = []
    for fila in list(anteriores) + list(nuevos):
        clave = (
            fila.get("fecha_reporte"),
            fila.get("marca"),
            fila.get("modelo"),
        )
        if clave in posiciones:
            resultado[posiciones[clave]] = dict(fila)
        else:
            posiciones[clave] = len(resultado)
            resultado.append(dict(fila))
    return resultado


def _vehiculos_vistos(cliente_d1: Any) -> Dict[str, Dict[str, Any]]:
    """El indice de presencia actual, indexado por id_vehiculo."""
    respuesta = cliente_d1.leer(SQL_VEHICULOS_VISTOS)
    indice: Dict[str, Dict[str, Any]] = {}
    for fila in respuesta.filas:
        identificador = fila.get("id_vehiculo")
        if identificador is not None:
            indice[str(identificador)] = dict(fila)
    return indice


def _observaciones_ventas(cliente_d1: Any) -> Dict[str, str]:
    """La primera observacion de cada venta, por slug."""
    respuesta = cliente_d1.leer(SQL_VENTAS_OBSERVADAS)
    observaciones: Dict[str, str] = {}
    for fila in respuesta.filas:
        slug = fila.get("slug")
        primera = fila.get("primera_observacion")
        if slug is not None and primera:
            observaciones[str(slug)] = str(primera)
    return observaciones


# ---------------------------------------------------------------------------
# Construccion de las filas de D1
# ---------------------------------------------------------------------------

def _fila_reporte_diario(
    fecha_str: str,
    id_corrida: str,
    generado: str,
    mercado: Mapping[str, Any],
    movimiento: Optional[Mapping[str, Any]],
    bloque_cambios: Mapping[str, Any],
    fecha_comparacion: Optional[str],
    id_corrida_base: Optional[str] = None,
) -> Dict[str, Any]:
    """Una fila de reporte_diario con las 19 columnas del esquema (D-053)."""
    mov = (
        movimiento
        if movimiento is not None
        else {campo: 0 for campo in reporte.CAMPOS_MOVIMIENTO}
    )
    return {
        "fecha_reporte": fecha_str,
        "total_vehiculos": mercado["total_vehiculos"],
        "sin_errores": mercado["sin_errores"],
        "con_errores": mercado["con_errores"],
        "con_advertencias": mercado["con_advertencias"],
        "mediana_pedido_usd": mercado["mediana_pedido_usd"],
        "mediana_cierre_usd": mercado["mediana_cierre_usd"],
        "base_mediana": mercado["base_mediana"],
        "nuevos": mov["nuevos"],
        "desaparecidos": mov["desaparecidos"],
        "desaparecidos_vendidos": mov["desaparecidos_vendidos"],
        "desaparecidos_retirados": mov["desaparecidos_retirados"],
        "cambios_bajadas": bloque_cambios["bajadas"],
        "cambios_subidas": bloque_cambios["subidas"],
        "fecha_comparacion": fecha_comparacion,
        "version_reglas": config.VERSION_REGLAS,
        "id_corrida": id_corrida,
        "generado_utc": generado,
        "id_corrida_base": id_corrida_base,
    }


def _filas_metricas_modelo(
    fecha_str: str,
    presencia: Any,
) -> List[Dict[str, Any]]:
    """Una fila de metricas_modelo por modelo vigilado."""
    filas: List[Dict[str, Any]] = []
    for modelo in presencia.bloque_modelos():
        fila = {"fecha_reporte": fecha_str}
        fila.update(modelo)
        filas.append(fila)
    return filas


def _filas_reglas_diarias(
    fecha_str: str,
    metricas: Any,
) -> List[Dict[str, Any]]:
    """Una fila de reglas_diarias por regla que se activo."""
    filas: List[Dict[str, Any]] = []
    for entrada in metricas.calidad():
        filas.append({
            "fecha_reporte": fecha_str,
            "codigo_regla": entrada["codigo"],
            "nivel": entrada["nivel"],
            "vehiculos_afectados": entrada["vehiculos_afectados"],
            "ejemplos": json.dumps(
                entrada["ejemplos"], ensure_ascii=False
            ),
            "version_reglas": config.VERSION_REGLAS,
        })
    return filas


def _filas_cambios_precio(cambios: Any) -> List[Dict[str, Any]]:
    """Las filas de la tabla cambios_precio que produce la pieza 9."""
    return [dict(fila) for fila in cambios.eventos_para_d1()]


def _verificar_cambios(
    cliente_d1: Any,
    fecha_str: str,
    bloque: Mapping[str, Any],
    filas: Sequence[Mapping[str, Any]],
    fila_diario: Mapping[str, Any],
) -> None:
    """La base, reporte_diario y latest.json tienen que decir lo mismo.

    Comprueba el bloque `cambios_precio`, las dos columnas de reporte_diario
    y las filas realmente escritas en D1 para la fecha. Si no cuadran, la
    corrida falla antes de publicar un JSON que no coincide con la base.
    """
    total = len(filas)
    bajadas = sum(
        1 for fila in filas
        if float(fila["precio_nuevo"]) < float(fila["precio_anterior"])
    )
    subidas = sum(
        1 for fila in filas
        if float(fila["precio_nuevo"]) > float(fila["precio_anterior"])
    )
    if (bloque.get("total") != total
            or bloque.get("bajadas") != bajadas
            or bloque.get("subidas") != subidas):
        raise ErrorCorrida(
            "el bloque cambios_precio no cuadra con los eventos del dia"
        )
    if (fila_diario.get("cambios_bajadas") != bloque.get("bajadas")
            or fila_diario.get("cambios_subidas") != bloque.get("subidas")):
        raise ErrorCorrida(
            "reporte_diario no cuadra con el bloque cambios_precio"
        )

    leidas = cliente_d1.leer(SQL_CAMBIOS_DEL_DIA, [fecha_str]).filas
    if len(leidas) != total:
        raise ErrorCorrida(
            "la tabla cambios_precio no tiene las filas del dia: "
            + str(len(leidas)) + " frente a " + str(total)
        )
    por_id = {str(fila.get("id_vehiculo")): fila for fila in leidas}
    for fila in filas:
        identificador = str(fila.get("id_vehiculo"))
        guardada = por_id.get(identificador)
        if guardada is None:
            raise ErrorCorrida(
                "falta en D1 el cambio de precio de " + identificador
            )
        for campo in ("precio_anterior", "precio_nuevo", "delta_pct"):
            valor = fila.get(campo)
            en_base = guardada.get(campo)
            if valor is None or en_base is None:
                raise ErrorCorrida(
                    "el cambio de precio de " + identificador
                    + " tiene " + campo + " vacio"
                )
            if abs(float(en_base) - float(valor)) > 1e-9:
                raise ErrorCorrida(
                    "el cambio de precio de " + identificador
                    + " no coincide con D1 en " + campo
                )


def _verificar_invariante(
    catalogo_base: Optional[Sequence[Dict[str, Any]]],
    mercado: Mapping[str, Any],
    movimiento: Optional[Mapping[str, Any]],
) -> None:
    """`total_ayer + nuevos - desaparecidos = total_hoy` (D-053).

    Solo se puede comprobar cuando hay base: el total de ayer es el numero
    de vehiculos con id del crudo del reporte anterior. Si no cuadra, la
    corrida falla antes de publicar: no se inventan cifras.
    """
    if catalogo_base is None or movimiento is None:
        return
    total_ayer = len({_id_de(vehiculo) for vehiculo in catalogo_base
                      if _id_de(vehiculo) is not None})
    total_hoy = int(mercado["total_vehiculos"])
    nuevos = int(movimiento["nuevos"])
    desaparecidos = int(movimiento["desaparecidos"])
    if total_ayer + nuevos - desaparecidos != total_hoy:
        raise ErrorCorrida(
            "invariante rota: total_ayer (" + str(total_ayer) + ") + nuevos ("
            + str(nuevos) + ") - desaparecidos (" + str(desaparecidos)
            + ") != total_hoy (" + str(total_hoy) + ")"
        )


def _filas_vehiculos_vistos(
    vehiculos: Sequence[Dict[str, Any]],
    catalogo_ayer: Optional[Sequence[Dict[str, Any]]],
    existentes: Mapping[str, Mapping[str, Any]],
    ventas: Sequence[Dict[str, Any]],
    fecha_str: str,
) -> List[Dict[str, Any]]:
    """Las filas de vehiculos_vistos del dia: activos y desaparecidos.

    Es idempotente: si el vehiculo ya tenia ultima_vista = hoy (reejecucion),
    no se incrementa dias_visto ni se toca primera_vista.
    """
    filas: List[Dict[str, Any]] = []
    ids_hoy = set()
    slugs_vendidos = {
        ut.normalizar_texto(venta.get("slug"))
        for venta in ventas
        if isinstance(venta, dict)
    }

    for vehiculo in vehiculos:
        identificador = _id_de(vehiculo)
        if identificador is None:
            continue
        ids_hoy.add(identificador)
        anterior = existentes.get(identificador) or {}
        primera = anterior.get("primera_vista") or fecha_str
        dias = int(anterior.get("dias_visto") or 0)
        if anterior.get("ultima_vista") != fecha_str:
            dias += 1
        filas.append({
            "id_vehiculo": identificador,
            "slug": vehiculo.get("slug"),
            "marca": vehiculo.get("brand"),
            "modelo": vehiculo.get("model"),
            "version": vehiculo.get("version"),
            "tipo": vehiculo.get("vehicle_type"),
            "ciudad": vehiculo.get("city_name"),
            "primera_vista": primera,
            "ultima_vista": fecha_str,
            "dias_visto": dias,
            "ultimo_precio_usd": ut.a_numero(vehiculo.get("price")),
            "ultimo_estado": "activo",
            "venta_confirmada_fecha": anterior.get("venta_confirmada_fecha"),
        })

    for vehiculo in catalogo_ayer or ():
        identificador = _id_de(vehiculo)
        if identificador is None or identificador in ids_hoy:
            continue
        anterior = existentes.get(identificador) or {}
        slug = ut.normalizar_texto(vehiculo.get("slug"))
        vendido = bool(slug and slug in slugs_vendidos)
        filas.append({
            "id_vehiculo": identificador,
            "slug": anterior.get("slug") or vehiculo.get("slug"),
            "marca": anterior.get("marca") or vehiculo.get("brand"),
            "modelo": anterior.get("modelo") or vehiculo.get("model"),
            "version": anterior.get("version") or vehiculo.get("version"),
            "tipo": anterior.get("tipo") or vehiculo.get("vehicle_type"),
            "ciudad": anterior.get("ciudad") or vehiculo.get("city_name"),
            "primera_vista": anterior.get("primera_vista") or fecha_str,
            "ultima_vista": anterior.get("ultima_vista") or fecha_str,
            "dias_visto": int(anterior.get("dias_visto") or 1),
            "ultimo_precio_usd": anterior.get("ultimo_precio_usd"),
            "ultimo_estado": "vendido" if vendido else "desaparecido",
            "venta_confirmada_fecha": (
                anterior.get("venta_confirmada_fecha")
                or (fecha_str if vendido else None)
            ),
        })

    return filas


def _filas_ventas_reales(
    ventas: Sequence[Dict[str, Any]],
    observaciones: Mapping[str, str],
    fecha_str: str,
) -> List[Dict[str, Any]]:
    """Las filas de ventas_reales (acumulativa, upsert por slug)."""
    filas: List[Dict[str, Any]] = []
    for venta in ventas:
        if not isinstance(venta, dict):
            continue
        slug = venta.get("slug")
        if not slug:
            continue
        filas.append({
            "slug": str(slug),
            "precio_usd": ut.a_numero(venta.get("price")),
            "fecha_venta": venta.get("sold_date"),
            "km": ut.a_entero(venta.get("mileage")),
            "marca": venta.get("brand"),
            "modelo": venta.get("model"),
            "version": venta.get("version"),
            "anio": ut.a_entero(venta.get("year")),
            "tipo": venta.get("vehicle_type"),
            "primera_observacion": (
                observaciones.get(str(slug)) or fecha_str
            ),
        })
    return filas


# ---------------------------------------------------------------------------
# La corrida
# ---------------------------------------------------------------------------

def correr(
    fecha: Optional[date] = None,
    cliente_api: Any = None,
    cliente_r2: Any = None,
    cliente_d1: Any = None,
    ahora: Optional[Any] = None,
) -> ResultadoCorrida:
    """Corre una corrida completa e idempotente.

    Los tres clientes y el reloj son inyectables para poder probar sin red.
    Devuelve ResultadoCorrida si todo sale bien; lanza ErrorCorrida si algo
    falla (despues de dejar health.json con estado="fallo").
    """
    fecha_efectiva = fecha if fecha is not None else config.hoy_utc()
    fecha_str = fecha_efectiva.isoformat()
    reloj = ahora if ahora is not None else (
        lambda: datetime.now(timezone.utc)
    )

    if cliente_api is None:
        cliente_api = cliente_api_mod.ClienteAPI()
    if cliente_r2 is None:
        cliente_r2 = r2.cliente_desde_entorno()
    if cliente_d1 is None:
        cliente_d1 = d1.cliente_desde_entorno()

    inicio = reloj()
    generado = _instante(inicio)
    id_corrida = str(uuid.uuid4())
    peticiones_inicio = int(getattr(cliente_api, "peticiones", 0) or 0)
    corrida_abierta = False
    fecha_comparacion: Optional[str] = None
    base: Optional[BaseReporte] = None

    try:
        cliente_d1.crear_tablas()
        cliente_d1.asegurar_columna_id_corrida_base()
        _actualizar_corrida(cliente_d1, id_corrida, {
            "fecha_reporte": fecha_str,
            "inicio_utc": generado,
            "estado": "iniciando",
            "version_reglas": config.VERSION_REGLAS,
            "version_pipeline": config.VERSION_PIPELINE,
        })
        corrida_abierta = True

        # Estado que hay que leer ANTES de escribir el dia (D-053): la base
        # es el crudo del ultimo reporte publicado, no la union de corridas.
        base = _base_reporte(cliente_d1, cliente_r2, fecha_str)
        fecha_comparacion = base.fecha_comparacion
        catalogo_ayer = base.catalogo
        precios_previos = base.precios
        filas_diario = _filas_diario(cliente_d1)
        filas_modelo = _filas_modelo(cliente_d1)
        existentes = _vehiculos_vistos(cliente_d1)
        observaciones = _observaciones_ventas(cliente_d1)

        # Extraccion: una peticion por endpoint, con el cuerpo verbatim.
        respuesta_catalogo = fuentes.respuesta_catalogo(cliente_api)
        respuesta_ventas = fuentes.respuesta_ventas(cliente_api)
        vehiculos = respuesta_catalogo.datos["data"]
        ventas = respuesta_ventas.datos["data"]["sales"]

        # Crudos inmutables y sus hashes.
        subida_catalogo = cliente_r2.subir_crudo(
            "catalogo", fecha_efectiva, respuesta_catalogo.cuerpo, id_corrida
        )
        subida_ventas = cliente_r2.subir_crudo(
            "ventas", fecha_efectiva, respuesta_ventas.cuerpo, id_corrida
        )
        _actualizar_corrida(cliente_d1, id_corrida, {
            "clave_r2_catalogo": subida_catalogo.clave,
            "clave_r2_ventas": subida_ventas.clave,
            "sha256_catalogo": subida_catalogo.sha256,
            "sha256_ventas": subida_ventas.sha256,
        })

        # Calculo de negocio, delegado en las piezas 5-9.
        cfg = config.config_con_fecha(fecha_efectiva)
        veredictos = evaluador.evaluar_lote(vehiculos, cfg)
        metricas = diarias.calcular(
            vehiculos, ventas, fecha=fecha_efectiva, cfg=cfg
        )
        presencia = presencia_mod.calcular(
            vehiculos, catalogo_ayer, ventas,
            fecha=fecha_efectiva, cfg=cfg,
        )
        cambios = cambios_precio.calcular(
            vehiculos, veredictos, precios_previos,
            fecha=fecha_efectiva, cfg=cfg,
        )
        bloque_cambios = cambios.bloque_cambios_precio()
        movimiento = presencia.bloque_movimiento()

        # Filas de D1.
        _verificar_invariante(catalogo_ayer, metricas.mercado(), movimiento)
        fila_diario = _fila_reporte_diario(
            fecha_str, id_corrida, generado, metricas.mercado(),
            movimiento, bloque_cambios, fecha_comparacion,
            base.id_corrida_base,
        )
        filas_modelos = _filas_metricas_modelo(fecha_str, presencia)
        filas_reglas = _filas_reglas_diarias(fecha_str, metricas)
        filas_cambios = _filas_cambios_precio(cambios)
        filas_vistos = _filas_vehiculos_vistos(
            vehiculos, catalogo_ayer, existentes, ventas, fecha_str
        )
        filas_ventas = _filas_ventas_reales(ventas, observaciones, fecha_str)

        # Borrar el dia y reescribirlo (idempotencia por fecha, D-024).
        # `cambios_precio` usa la columna `fecha`, no `fecha_reporte`; el
        # cliente D1 acepta un solo nombre de columna por llamada.
        cliente_d1.borrar_por_fecha(
            fecha_str, TABLAS_DIARIAS_FECHA_REPORTE, "fecha_reporte"
        )
        cliente_d1.borrar_por_fecha(
            fecha_str, TABLAS_DIARIAS_FECHA, "fecha"
        )
        escritas: Dict[str, int] = {}
        escritas["reporte_diario"] = cliente_d1.escribir_filas(
            "reporte_diario", d1.ESQUEMA["reporte_diario"],
            [fila_diario], d1.CLAVES_PRIMARIAS["reporte_diario"],
        )
        escritas["metricas_modelo"] = cliente_d1.escribir_filas(
            "metricas_modelo", d1.ESQUEMA["metricas_modelo"],
            filas_modelos, d1.CLAVES_PRIMARIAS["metricas_modelo"],
        )
        escritas["reglas_diarias"] = cliente_d1.escribir_filas(
            "reglas_diarias", d1.ESQUEMA["reglas_diarias"],
            filas_reglas, d1.CLAVES_PRIMARIAS["reglas_diarias"],
        )
        escritas["cambios_precio"] = cliente_d1.escribir_filas(
            "cambios_precio", d1.ESQUEMA["cambios_precio"],
            filas_cambios, d1.CLAVES_PRIMARIAS["cambios_precio"],
        )
        escritas["vehiculos_vistos"] = cliente_d1.escribir_filas(
            "vehiculos_vistos", d1.ESQUEMA["vehiculos_vistos"],
            filas_vistos, d1.CLAVES_PRIMARIAS["vehiculos_vistos"],
        )
        escritas["ventas_reales"] = cliente_d1.escribir_filas(
            "ventas_reales", d1.ESQUEMA["ventas_reales"],
            filas_ventas, d1.CLAVES_PRIMARIAS["ventas_reales"],
        )

        # La base y el JSON tienen que decir lo mismo (cambios de precio).
        _verificar_cambios(
            cliente_d1, fecha_str, bloque_cambios, filas_cambios,
            fila_diario,
        )

        # Los 3 JSON del contrato v1.
        fin = reloj()
        duracion = (fin - inicio).total_seconds()
        generado_fin = _instante(fin)
        latest = reporte.armar_latest(
            metricas, presencia, bloque_cambios,
            fecha_comparacion, generado,
        )
        history = reporte.armar_history(
            filas_diario + [fila_diario],
            _combinar_modelos(filas_modelo, filas_modelos),
            generado_utc=generado,
        )
        health = reporte.armar_health(
            "ok", fecha_str, generado_fin, generado, None
        )
        cliente_r2.publicar_lote({
            config.NOMBRE_ARCHIVO_LATEST: latest,
            config.NOMBRE_ARCHIVO_HISTORY: history,
            config.NOMBRE_ARCHIVO_HEALTH: health,
        })

        peticiones = (
            int(getattr(cliente_api, "peticiones", 0) or 0)
            - peticiones_inicio
        )
        _actualizar_corrida(cliente_d1, id_corrida, {
            "estado": "ok",
            "fin_utc": generado_fin,
            "duracion_s": duracion,
            "n_catalogo": len(vehiculos),
            "n_ventas": len(ventas),
            "peticiones": peticiones,
        })

        return ResultadoCorrida(
            estado="ok",
            fecha_reporte=fecha_str,
            id_corrida=id_corrida,
            generado_utc=generado,
            duracion_s=duracion,
            peticiones=peticiones,
            n_catalogo=len(vehiculos),
            n_ventas=len(ventas),
            latest=latest,
            history=history,
            health=health,
            filas_escritas=escritas,
        )

    except Exception as error:  # noqa: BLE001 - la corrida falla entera
        mensaje = _mensaje_seguro(error)
        fin = reloj()
        duracion = (fin - inicio).total_seconds()
        generado_fin = _instante(fin)

        if corrida_abierta:
            try:
                _actualizar_corrida(cliente_d1, id_corrida, {
                    "estado": "fallo",
                    "fin_utc": generado_fin,
                    "duracion_s": duracion,
                    "error": mensaje,
                })
            except Exception:  # noqa: BLE001 - no puede tapar el error real
                pass

        health_fallo: Optional[Dict[str, Any]] = None
        try:
            health_fallo = reporte.armar_health(
                "fallo", fecha_comparacion, None, generado, mensaje
            )
            cliente_r2.publicar(
                config.NOMBRE_ARCHIVO_HEALTH, health_fallo
            )
        except Exception:  # noqa: BLE001 - health es best effort
            health_fallo = health_fallo or None

        raise ErrorCorrida(mensaje, health=health_fallo) from error


# ---------------------------------------------------------------------------
# Corrida real: python -m src.main
# ---------------------------------------------------------------------------

def _correr_de_verdad() -> int:
    """Corrida real con los clientes del entorno (red y credenciales)."""
    try:
        resultado = correr()
    except Exception as error:  # noqa: BLE001 - se reporta y sale 1
        print("CORRIDA FALLIDA: " + _mensaje_seguro(error))
        return 1
    print(
        "CORRIDA OK: " + resultado.fecha_reporte
        + " | " + str(resultado.n_catalogo) + " vehiculos"
        + " | " + str(resultado.n_ventas) + " ventas"
        + " | " + str(resultado.peticiones) + " peticiones"
    )
    return 0


# ---------------------------------------------------------------------------
# Autoverificacion y clientes falsos (sin red)
# ---------------------------------------------------------------------------

class _APIFalsa:
    """API de ConduceApp falsa: devuelve los crudos de ejemplo."""

    def __init__(self, catalogo: Sequence[Dict[str, Any]],
                 ventas: Sequence[Dict[str, Any]]) -> None:
        self.catalogo = list(catalogo)
        self.ventas = list(ventas)
        self.peticiones = 0

    def obtener_json(self, url: str, *, campos_esperados: Sequence[str] = (),
                     ruta_items: Sequence[str] = ("data",),
                     ttl_horas: float = None) -> Any:
        self.peticiones += 1
        if url == fuentes.URL_CATALOGO:
            datos = {"success": True, "data": self.catalogo}
        elif url == fuentes.URL_VENTAS:
            datos = {
                "success": True,
                "data": {
                    "sales": self.ventas,
                    "models": [],
                    "summary": {},
                },
            }
        else:
            raise AssertionError("URL inesperada: " + url)
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        return cliente_api_mod.RespuestaAPI(
            url=url,
            status=200,
            datos=datos,
            cabeceras={},
            desde_cache=False,
            intentos=1,
            espera_s=0.0,
            remaining=199,
            limite=200,
            bytes_cuerpo=len(cuerpo),
            cuerpo=cuerpo,
        )


class _R2Falsa:
    """R2 falso: guarda los crudos y los JSON publicados en memoria."""

    def __init__(self) -> None:
        self.crudos: Dict[str, bytes] = {}
        self.publicados: Dict[str, Dict[str, Any]] = {}
        self.fallar_en: Optional[str] = None  # "crudo" | "publicar" | "leer"
        self.fallar_leer_clave: Optional[str] = None

    def subir_crudo(self, origen: str, fecha: date,
                    contenido: bytes, id_corrida: str) -> Any:
        if self.fallar_en == "crudo":
            raise RuntimeError("fallo simulado de R2 al subir el crudo")
        clave = r2.clave_crudo(origen, fecha, id_corrida)
        self.crudos[clave] = bytes(contenido)
        return r2.ResultadoSubida(
            clave=clave,
            bucket=config.R2_BUCKET_RAW,
            bytes_subidos=len(contenido),
            sha256=hashlib.sha256(contenido).hexdigest(),
            etag=None,
            status=200,
        )

    def leer_bytes(self, clave: str) -> Any:
        if self.fallar_en == "leer" and self.fallar_leer_clave in (None, clave):
            raise RuntimeError("fallo simulado de R2 al leer el crudo base")
        if clave not in self.crudos:
            raise RuntimeError("crudo base no encontrado: " + clave)
        contenido = self.crudos[clave]
        return r2.ResultadoLectura(
            clave=clave,
            bucket=config.R2_BUCKET_RAW,
            contenido=contenido,
            sha256=hashlib.sha256(contenido).hexdigest(),
            status=200,
        )

    def publicar(self, nombre: str, datos: Any) -> Any:
        if self.fallar_en == "publicar":
            raise RuntimeError("fallo simulado de R2 al publicar")
        self.publicados[nombre] = datos
        return r2.ResultadoSubida(
            clave=r2.clave_publica(nombre),
            bucket=config.R2_BUCKET_PUBLICO,
            bytes_subidos=0,
            sha256="",
            etag=None,
            status=200,
        )

    def publicar_lote(self, datos_por_nombre: Mapping[str, Any]) -> Any:
        if self.fallar_en == "publicar":
            raise RuntimeError("fallo simulado de R2 al publicar")
        self.publicados.update(dict(datos_por_nombre))
        return {
            nombre: r2.ResultadoSubida(
                clave=r2.clave_publica(nombre),
                bucket=config.R2_BUCKET_PUBLICO,
                bytes_subidos=0,
                sha256="",
                etag=None,
                status=200,
            )
            for nombre in datos_por_nombre
        }


class _D1Falsa:
    """D1 falso en memoria: responde las lecturas y guarda las escrituras."""

    def __init__(self) -> None:
        self.tablas: Dict[str, List[Dict[str, Any]]] = {
            tabla: [] for tabla in d1.ESQUEMA
        }
        self.fallar_en: Optional[str] = None

    def crear_tablas(self) -> int:
        return len(d1.DDL_TABLAS)

    def leer(self, sql: str, params: Sequence[Any] = ()) -> Any:
        consulta = " ".join(sql.split())
        valores = list(params)
        if consulta == d1.SQL_COLUMNAS_REPORTE_DIARIO:
            filas = [{"name": nombre}
                     for nombre in d1.ESQUEMA["reporte_diario"]]
        elif consulta == SQL_BASE_DIA:
            filas = [
                {
                    "fecha_reporte": fila.get("fecha_reporte"),
                    "id_corrida": fila.get("id_corrida"),
                    "fecha_comparacion": fila.get("fecha_comparacion"),
                    "id_corrida_base": fila.get("id_corrida_base"),
                }
                for fila in self.tablas["reporte_diario"]
                if fila.get("fecha_reporte") == valores[0]
            ]
        elif consulta == SQL_FECHA_COMPARACION_BASE:
            filas = [
                {"id_corrida": fila.get("id_corrida")}
                for fila in self.tablas["reporte_diario"]
                if fila.get("fecha_reporte") == valores[0]
            ]
        elif consulta == SQL_CLAVE_CORRIDA_BASE:
            filas = [
                {"clave_r2_catalogo": fila.get("clave_r2_catalogo")}
                for fila in self.tablas["corridas"]
                if fila.get("id_corrida") == valores[0]
            ]
        elif consulta == SQL_FECHA_COMPARACION:
            fechas = sorted(
                fila["fecha_reporte"]
                for fila in self.tablas["reporte_diario"]
                if fila.get("fecha_reporte") < valores[0]
            )
            filas = [{"fecha_reporte": fechas[-1]}] if fechas else []
        elif consulta == SQL_DIAS:
            filas = [
                dict(fila)
                for fila in sorted(
                    self.tablas["reporte_diario"],
                    key=lambda f: f.get("fecha_reporte", ""),
                )
            ]
        elif consulta == SQL_MODELOS_HISTORIA:
            filas = [
                dict(fila)
                for fila in sorted(
                    self.tablas["metricas_modelo"],
                    key=lambda f: (
                        f.get("fecha_reporte", ""),
                        f.get("marca", ""),
                        f.get("modelo", ""),
                    ),
                )
            ]
        elif consulta == SQL_VEHICULOS_VISTOS:
            filas = [dict(fila) for fila in self.tablas["vehiculos_vistos"]]
        elif consulta == SQL_CATALOGO_AYER:
            filas = [
                dict(fila)
                for fila in self.tablas["vehiculos_vistos"]
                if (fila.get("primera_vista")
                    and fila.get("ultima_vista")
                    and fila["primera_vista"] <= valores[0]
                    and fila["ultima_vista"] >= valores[0])
            ]
        elif consulta == SQL_PRECIOS_PREVIOS:
            filas = [
                {
                    "id_vehiculo": fila.get("id_vehiculo"),
                    "ultimo_precio_usd": fila.get("ultimo_precio_usd"),
                }
                for fila in self.tablas["vehiculos_vistos"]
            ]
        elif consulta == SQL_CAMBIOS_DEL_DIA:
            filas = [
                dict(fila)
                for fila in self.tablas["cambios_precio"]
                if fila.get("fecha") == valores[0]
            ]
        elif consulta == SQL_VENTAS_OBSERVADAS:
            filas = [
                {
                    "slug": fila.get("slug"),
                    "primera_observacion": fila.get("primera_observacion"),
                }
                for fila in self.tablas["ventas_reales"]
            ]
        else:
            raise AssertionError("SQL no esperado: " + consulta)
        return d1.RespuestaD1(
            status=200,
            exito=True,
            filas=tuple(filas),
            columnas=(),
            filas_listas=(),
            errores=(),
            meta={},
        )

    def ejecutar(self, sql: str, params: Sequence[Any] = ()) -> Any:
        """El D1 falso acepta el ALTER de la migracion (D-053)."""
        if "ALTER TABLE" in sql:
            return d1.RespuestaD1(
                status=200, exito=True, filas=(), columnas=(),
                filas_listas=(), errores=(), meta={},
            )
        return self.leer(sql, params)

    def asegurar_columna_id_corrida_base(self) -> bool:
        """El D1 falso ya tiene la columna en el esquema (D-053)."""
        return True

    def escribir_filas(self, tabla: str, columnas: Sequence[str],
                       filas: Sequence[Mapping[str, Any]],
                       clave_primaria: Sequence[str] = (),
                       upsert: bool = True) -> int:
        # El D1 falso valida como el de verdad: una columna que no esta en
        # el ESQUEMA revienta aqui, no en produccion.
        d1._validar_columnas(tabla, list(columnas))
        for fila in filas:
            sobrantes = sorted(set(fila) - set(d1.ESQUEMA[tabla]))
            if sobrantes:
                raise ValueError(
                    "columnas desconocidas en " + tabla + ": "
                    + ", ".join(sobrantes)
                )
        if self.fallar_en == tabla:
            raise RuntimeError(
                "fallo simulado de D1 al escribir en " + tabla
            )
        claves = list(clave_primaria) or list(d1.CLAVES_PRIMARIAS[tabla])
        for fila in filas:
            existente = None
            for actual in self.tablas[tabla]:
                if all(actual.get(k) == fila.get(k) for k in claves):
                    existente = actual
                    break
            if existente is None:
                self.tablas[tabla].append(dict(fila))
            else:
                for nombre, valor in fila.items():
                    if nombre not in claves:
                        existente[nombre] = valor
        return len(filas)

    def borrar_por_fecha(self, fecha: str, tablas: Sequence[str],
                         columna_fecha: str = "fecha_reporte") -> int:
        # El D1 falso valida la columna como el de verdad (R2 de la pieza 11).
        for tabla in tablas:
            d1._validar_columnas(tabla, [columna_fecha])
        total = 0
        for tabla in tablas:
            antes = len(self.tablas[tabla])
            self.tablas[tabla] = [
                fila for fila in self.tablas[tabla]
                if fila.get(columna_fecha) != fecha
            ]
            total += antes - len(self.tablas[tabla])
        return total


def _vehiculo_ejemplo(identificador: int, slug: str, marca: str,
                      modelo: str, precio: int, anio: str = "2024") -> Dict[str, Any]:
    """Vehiculo de ejemplo completo, con todos los campos del feed."""
    return {
        "id": identificador,
        "slug": slug,
        "url": "https://conduceapp.com/listing/" + slug,
        "image": "https://cdn.conduceapp.com/fotos/" + str(identificador) + ".jpg",
        "year": anio,
        "brand": marca,
        "model": modelo,
        "version": "LE",
        "vehicle_type": "car",
        "city_id": "1",
        "city_name": "Caracas",
        "country_id": 5,
        "price": precio,
    }


def _catalogo_ejemplo() -> List[Dict[str, Any]]:
    """Catalogo de ejemplo de la autoverificacion."""
    return [
        _vehiculo_ejemplo(1, "toyota-corolla-2024-caracas", "Toyota",
                          "Corolla", 18500),
        _vehiculo_ejemplo(2, "toyota-4runner-2023-caracas", "Toyota",
                          "4Runner", 42000, "2023"),
        _vehiculo_ejemplo(3, "chevrolet-silverado-2020-caracas", "Chevrolet",
                          "Silverado", 30000, "2020"),
    ]


def _ventas_ejemplo() -> List[Dict[str, Any]]:
    """Feed de ventas de ejemplo de la autoverificacion."""
    return [{
        "slug": "toyota-4runner-2023-caracas",
        "url": "https://conduceapp.com/catalogo/toyota-4runner-2023-caracas",
        "year": "2023",
        "brand": "Toyota",
        "model": "4Runner",
        "version": "SR5",
        "vehicle_type": "car",
        "mileage": 30000,
        "price": 41000,
        "sold_date": "2026-12-01",
    }]


def _reloj_fijo() -> Any:
    """Reloj fijo para que la corrida sea determinista en la autoverificacion."""
    momento = datetime(2026, 12, 10, 6, 30, 0, tzinfo=timezone.utc)
    return lambda: momento


def _canonico(filas: Sequence[Mapping[str, Any]],
              quitar: Sequence[str] = ()) -> List[Dict[str, Any]]:
    """Copia canonica de unas filas: sin columnas de auditoria y ordenadas."""
    limpio = [
        {clave: valor for clave, valor in fila.items() if clave not in quitar}
        for fila in filas
    ]
    return sorted(
        limpio,
        key=lambda fila: json.dumps(
            fila, sort_keys=True, ensure_ascii=False, default=str
        ),
    )


def _instantanea(cliente: _D1Falsa) -> Dict[str, Any]:
    """Las 6 tablas de datos sin las columnas que cambian en cada corrida."""
    return {
        "reporte_diario": _canonico(
            cliente.tablas["reporte_diario"],
            ("id_corrida", "generado_utc", "id_corrida_base"),
        ),
        "metricas_modelo": _canonico(cliente.tablas["metricas_modelo"]),
        "reglas_diarias": _canonico(cliente.tablas["reglas_diarias"]),
        "cambios_precio": _canonico(cliente.tablas["cambios_precio"]),
        "vehiculos_vistos": _canonico(cliente.tablas["vehiculos_vistos"]),
        "ventas_reales": _canonico(cliente.tablas["ventas_reales"]),
    }


def _autoverificar() -> List[str]:
    """Corre la autoverificacion completa contra clientes falsos."""
    problemas: List[str] = []
    fecha = date(2026, 12, 10)
    reloj = _reloj_fijo()

    api = _APIFalsa(_catalogo_ejemplo(), _ventas_ejemplo())
    r2f = _R2Falsa()
    d1f = _D1Falsa()
    resultado = correr(
        fecha=fecha, cliente_api=api, cliente_r2=r2f, cliente_d1=d1f,
        ahora=reloj,
    )

    if resultado.estado != "ok":
        problemas.append("la corrida de ejemplo no termino en ok")
    if len(d1f.tablas["reporte_diario"]) != 1:
        problemas.append("reporte_diario deberia tener 1 fila")
    if len(d1f.tablas["metricas_modelo"]) != len(config.MODELOS_VIGILADOS):
        problemas.append(
            f"metricas_modelo deberia tener {len(config.MODELOS_VIGILADOS)} filas"
        )
    if len(d1f.tablas["vehiculos_vistos"]) != 3:
        problemas.append("vehiculos_vistos deberia tener 3 filas")
    if len(d1f.tablas["ventas_reales"]) != 1:
        problemas.append("ventas_reales deberia tener 1 fila")
    if r2f.publicados.get("health.json", {}).get("estado") != "ok":
        problemas.append("health.json no salio con estado ok")
    if "latest.json" not in r2f.publicados:
        problemas.append("latest.json no se publico")
    if "history.json" not in r2f.publicados:
        problemas.append("history.json no se publico")

    antes = _instantanea(d1f)
    resultado2 = correr(
        fecha=fecha, cliente_api=api, cliente_r2=r2f, cliente_d1=d1f,
        ahora=reloj,
    )
    despues = _instantanea(d1f)
    if antes != despues:
        problemas.append("la segunda corrida cambio las tablas de datos")
    if len(d1f.tablas["reporte_diario"]) != 1:
        problemas.append("la segunda corrida duplico reporte_diario")
    if len(resultado2.history["serie"]) != 1:
        problemas.append("la segunda corrida alargo la serie")

    # Escenario con cambio de precio: dia 9 a 10000 y dia 10 a 12000.
    def _un_dia(precio: int) -> List[Dict[str, Any]]:
        return [_vehiculo_ejemplo(
            1, "toyota-corolla-2024-caracas", "Toyota", "Corolla", precio
        )]

    r2_precio = _R2Falsa()
    d1_precio = _D1Falsa()
    correr(
        fecha=date(2026, 12, 9),
        cliente_api=_APIFalsa(_un_dia(10000), []),
        cliente_r2=r2_precio, cliente_d1=d1_precio, ahora=reloj,
    )
    subida_1 = correr(
        fecha=date(2026, 12, 10),
        cliente_api=_APIFalsa(_un_dia(12000), []),
        cliente_r2=r2_precio, cliente_d1=d1_precio, ahora=reloj,
    )
    antes_precio = _instantanea(d1_precio)
    subida_2 = correr(
        fecha=date(2026, 12, 10),
        cliente_api=_APIFalsa(_un_dia(12000), []),
        cliente_r2=r2_precio, cliente_d1=d1_precio, ahora=reloj,
    )
    despues_precio = _instantanea(d1_precio)
    esperado_subida = {"total": 1, "bajadas": 0, "subidas": 1}
    if subida_1.latest["cambios_precio"] != esperado_subida:
        problemas.append("la primera corrida no detecto la subida de precio")
    if subida_2.latest["cambios_precio"] != esperado_subida:
        problemas.append("la segunda corrida perdio la subida de precio")
    if antes_precio != despues_precio:
        problemas.append("el cambio de precio no es idempotente")
    if len(d1_precio.tablas["cambios_precio"]) != 1:
        problemas.append("cambios_precio deberia tener 1 fila")

    for con_precio in (subida_1, subida_2):
        bloque = con_precio.latest["cambios_precio"]
        filas_tabla = [
            fila for fila in d1_precio.tablas["cambios_precio"]
            if fila.get("fecha") == "2026-12-10"
        ]
        filas_dia = [
            fila for fila in d1_precio.tablas["reporte_diario"]
            if fila.get("fecha_reporte") == "2026-12-10"
        ]
        if len(filas_tabla) != bloque["total"]:
            problemas.append("latest y cambios_precio no cuadran")
        if not filas_dia:
            problemas.append("falta reporte_diario del dia del cambio")
        elif (filas_dia[0]["cambios_bajadas"] != bloque["bajadas"]
              or filas_dia[0]["cambios_subidas"] != bloque["subidas"]):
            problemas.append("reporte_diario y latest no cuadran")

    # Un fallo a mitad: health fallo y latest NO se publica.
    api_fallo = _APIFalsa(_catalogo_ejemplo(), _ventas_ejemplo())
    r2_fallo = _R2Falsa()
    r2_fallo.fallar_en = "crudo"
    d1_fallo = _D1Falsa()
    try:
        correr(
            fecha=fecha, cliente_api=api_fallo, cliente_r2=r2_fallo,
            cliente_d1=d1_fallo, ahora=reloj,
        )
    except ErrorCorrida:
        if r2_fallo.publicados.get("health.json", {}).get("estado") != "fallo":
            problemas.append("un fallo no publico health con estado fallo")
        if "latest.json" in r2_fallo.publicados:
            problemas.append("un fallo publico latest.json")
        if not d1_fallo.tablas["corridas"]:
            problemas.append("un fallo no dejo fila en corridas")
        elif d1_fallo.tablas["corridas"][-1].get("estado") != "fallo":
            problemas.append("la corrida fallida no quedo en estado fallo")
    else:
        problemas.append("un fallo no produjo ErrorCorrida")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    if problemas:
        print("FALLOS en el orquestador: " + str(len(problemas)))
        for problema in problemas:
            print("  - " + problema)
        return 1
    print(
        "MAIN OK: corrida completa idempotente, 6 tablas, health ok y "
        "health fallo sin latest.json"
    )
    return 0


if __name__ == "__main__":
    if __package__ in (None, ""):
        sys.exit(_imprimir())
    sys.exit(_correr_de_verdad())
