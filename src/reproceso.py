# -*- coding: utf-8 -*-
"""Reproceso puntual de dias pasados desde los crudos de R2 (D-055).

Recalcula las metricas de uno o varios dias ya publicados usando las mismas
reglas (`rules_v2`) y los mismos modulos puros que la corrida diaria
(report-to-report, D-053). No habla con la API de ConduceApp: lee los crudos
que ya existen en el bucket privado `conduce-raw`.

QUE HACE
--------
  1. Lee de D1 las filas de `reporte_diario` y `metricas_modelo`.
  2. Para cada fecha pedida, lee de R2 el crudo de catalogo y ventas de su
     corrida (clave por corrida o clave plana heredada).
  3. Resuelve la base report-to-report: el reporte inmediatamente anterior en
     la serie (su crudo de catalogo). Sin reporte anterior: dia 1.
  4. Calcula todo en memoria y verifica el invariante aditivo
     `total_ayer + nuevos - desaparecidos = total_hoy`.
  5. Solo si todo esta bien: borra por fecha y reescribe en D1 las filas de
     `reporte_diario`, `metricas_modelo`, `reglas_diarias` y
     `cambios_precio`. NO toca `vehiculos_vistos`, `ventas_reales`,
     `corridas` ni los crudos de R2.
  6. Re-publica solo `history.json`. `latest.json` y `health.json` no cambian.

COMANDO
-------
    python -m src.reproceso 2026-12-11 2026-12-12

Sin red en las pruebas: los clientes D1 y R2 se inyectan.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # Ejecucion normal: python -m src.reproceso
    from src import config
    from src import main as orquestador
    from src.almacenamiento import d1, r2
    from src.calidad import evaluador
    from src.metricas import cambios_precio, diarias
    from src.metricas import presencia as presencia_mod
    from src.publicacion import reporte
except ImportError:  # Ejecucion directa: python src\reproceso.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src import config
    from src import main as orquestador
    from src.almacenamiento import d1, r2
    from src.calidad import evaluador
    from src.metricas import cambios_precio, diarias
    from src.metricas import presencia as presencia_mod
    from src.publicacion import reporte


__all__ = [
    "DiaReprocesado",
    "ErrorReproceso",
    "ResultadoReproceso",
    "SQL_CRUDOS_CORRIDA",
    "reprocesar",
]

SQL_CRUDOS_CORRIDA = (
    "SELECT clave_r2_catalogo, clave_r2_ventas FROM corridas "
    "WHERE id_corrida = ?"
)
"""Claves de los crudos de una corrida (catalogo y ventas)."""


class ErrorReproceso(Exception):
    """El reproceso no se puede completar. No lleva credenciales."""


@dataclass(frozen=True)
class DiaReprocesado:
    """Resultado de un dia reprocesado, despues de validar en memoria."""

    fecha: str
    id_corrida: str
    id_corrida_base: Optional[str]
    fecha_comparacion: Optional[str]
    total_vehiculos: int
    movimiento: Optional[Dict[str, Any]]
    cambios: Dict[str, Any]
    fila_diario: Dict[str, Any]
    filas_modelos: Tuple[Dict[str, Any], ...]
    filas_reglas: Tuple[Dict[str, Any], ...]
    filas_cambios: Tuple[Dict[str, Any], ...]


@dataclass(frozen=True)
class ResultadoReproceso:
    """Lo que deja un reproceso exitoso."""

    dias: Tuple[DiaReprocesado, ...]
    history: Dict[str, Any]
    filas_escritas: Dict[str, int] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Lectura de crudos y datos de D1
# ---------------------------------------------------------------------------

def _clave_o_plana(clave: Any, origen: str, fecha_str: str) -> str:
    """La clave guardada en corridas o, si falta, la clave plana heredada."""
    if clave is not None and str(clave).strip():
        return str(clave).strip()
    return config.R2_PREFIJO_CRUDO + origen + "/" + fecha_str + ".json"


def _crudos_de_corrida(
    cliente_d1: Any,
    id_corrida: str,
) -> Tuple[Any, Any]:
    """Las claves de catalogo y ventas de una corrida, o error claro."""
    filas = cliente_d1.leer(SQL_CRUDOS_CORRIDA, [id_corrida]).filas
    if not filas:
        raise ErrorReproceso(
            "no existe la corrida " + str(id_corrida) + " en D1"
        )
    fila = filas[0]
    return fila.get("clave_r2_catalogo"), fila.get("clave_r2_ventas")


def _leer_bytes(cliente_r2: Any, clave: str, contexto: str) -> bytes:
    """Lee un crudo de R2; cualquier fallo se reporta con contexto."""
    try:
        return cliente_r2.leer_bytes(clave).contenido
    except Exception as error:  # noqa: BLE001 - se traduce a error claro
        raise ErrorReproceso(
            "no se pudo leer el crudo " + contexto + " (" + clave + "): "
            + type(error).__name__ + ": " + str(error)
        ) from error


def _catalogo_de(contenido: bytes, contexto: str) -> List[Dict[str, Any]]:
    """Parsea el crudo de catalogo; invalido se reporta con contexto."""
    try:
        return orquestador._catalogo_del_crudo(contenido)
    except Exception as error:  # noqa: BLE001 - JSON o forma invalida
        raise ErrorReproceso(
            "crudo de catalogo invalido " + contexto + ": "
            + type(error).__name__ + ": " + str(error)
        ) from error


def _ventas_de(contenido: bytes, contexto: str) -> List[Dict[str, Any]]:
    """Parsea el crudo de ventas; invalido se reporta con contexto."""
    try:
        datos = json.loads(contenido.decode("utf-8"))
        ventas = datos["data"]["sales"]
        if not isinstance(ventas, list):
            raise ValueError("el crudo de ventas no trae una lista en data.sales")
        return ventas
    except Exception as error:  # noqa: BLE001 - JSON o forma invalida
        raise ErrorReproceso(
            "crudo de ventas invalido " + contexto + ": "
            + type(error).__name__ + ": " + str(error)
        ) from error


def _leer_crudo_catalogo(
    cliente_d1: Any,
    cliente_r2: Any,
    id_corrida: str,
    fecha_str: str,
    contexto: str,
) -> List[Dict[str, Any]]:
    """Lee el catalogo crudo de la corrida indicada (clave o plana)."""
    clave_catalogo, _clave_ventas = _crudos_de_corrida(
        cliente_d1, id_corrida
    )
    clave = _clave_o_plana(clave_catalogo, "catalogo", fecha_str)
    contenido = _leer_bytes(cliente_r2, clave, contexto)
    return _catalogo_de(contenido, contexto)


def _leer_crudos_del_dia(
    cliente_d1: Any,
    cliente_r2: Any,
    id_corrida: str,
    fecha_str: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Lee catalogo y ventas crudos de la corrida del dia pedido."""
    clave_catalogo, clave_ventas = _crudos_de_corrida(
        cliente_d1, id_corrida
    )
    clave_cat = _clave_o_plana(clave_catalogo, "catalogo", fecha_str)
    clave_ven = _clave_o_plana(clave_ventas, "ventas", fecha_str)
    catalogo = _catalogo_de(
        _leer_bytes(cliente_r2, clave_cat, "de catalogo del " + fecha_str),
        "del " + fecha_str,
    )
    ventas = _ventas_de(
        _leer_bytes(cliente_r2, clave_ven, "de ventas del " + fecha_str),
        "del " + fecha_str,
    )
    return catalogo, ventas


def _reemplazar_por_fecha(
    filas: Sequence[Mapping[str, Any]],
    nuevas: Sequence[Mapping[str, Any]],
    fechas: Sequence[str],
) -> List[Dict[str, Any]]:
    """Copia las filas quitando las fechas reprocesadas y anadiendo las nuevas."""
    conjunto = set(fechas)
    resultado = [
        dict(fila) for fila in filas
        if str(fila.get("fecha_reporte")) not in conjunto
    ]
    resultado.extend(dict(fila) for fila in nuevas)
    return resultado


# ---------------------------------------------------------------------------
# Calculo en memoria (sin escribir nada)
# ---------------------------------------------------------------------------

def _preparar_dia(
    fecha: date,
    fila_existente: Mapping[str, Any],
    filas_por_fecha: Mapping[str, Mapping[str, Any]],
    cliente_d1: Any,
    cliente_r2: Any,
) -> DiaReprocesado:
    """Calcula un dia completo en memoria, sin tocar D1 ni R2."""
    fecha_str = fecha.isoformat()
    id_corrida = fila_existente.get("id_corrida")
    if not id_corrida:
        raise ErrorReproceso(
            "el reporte_diario del " + fecha_str + " no tiene id_corrida"
        )
    id_corrida = str(id_corrida)

    vehiculos, ventas = _leer_crudos_del_dia(
        cliente_d1, cliente_r2, id_corrida, fecha_str
    )

    fechas_anteriores = sorted(
        otra for otra in filas_por_fecha if otra < fecha_str
    )
    if fechas_anteriores:
        fecha_base = fechas_anteriores[-1]
        fila_base = filas_por_fecha[fecha_base]
        id_corrida_base = fila_base.get("id_corrida")
        if not id_corrida_base:
            raise ErrorReproceso(
                "el reporte_diario base del " + fecha_base
                + " no tiene id_corrida"
            )
        id_corrida_base = str(id_corrida_base)
        catalogo_base = _leer_crudo_catalogo(
            cliente_d1, cliente_r2, id_corrida_base, fecha_base,
            "base del " + fecha_base + " para el " + fecha_str,
        )
        precios_base = orquestador._precios_del_catalogo(catalogo_base)
    else:
        fecha_base = None
        id_corrida_base = None
        catalogo_base = None
        precios_base = {}

    cfg = config.config_con_fecha(fecha)
    veredictos = evaluador.evaluar_lote(vehiculos, cfg)
    metricas = diarias.calcular(
        vehiculos, ventas, fecha=fecha, cfg=cfg
    )
    presencia = presencia_mod.calcular(
        vehiculos, catalogo_base, ventas, fecha=fecha, cfg=cfg
    )
    cambios = cambios_precio.calcular(
        vehiculos, veredictos, precios_base, fecha=fecha, cfg=cfg
    )
    bloque_cambios = cambios.bloque_cambios_precio()
    movimiento = presencia.bloque_movimiento()

    try:
        orquestador._verificar_invariante(
            catalogo_base, metricas.mercado(), movimiento
        )
    except orquestador.ErrorCorrida as error:
        raise ErrorReproceso(
            "invariante roto en " + fecha_str + ": " + str(error)
        ) from error

    generado = fila_existente.get("generado_utc")
    if not generado:
        generado = orquestador._instante(datetime.now(timezone.utc))

    fila_diario = orquestador._fila_reporte_diario(
        fecha_str, id_corrida, str(generado), metricas.mercado(),
        movimiento, bloque_cambios, fecha_base, id_corrida_base,
    )
    filas_modelos = orquestador._filas_metricas_modelo(fecha_str, presencia)
    filas_reglas = orquestador._filas_reglas_diarias(fecha_str, metricas)
    filas_cambios = orquestador._filas_cambios_precio(cambios)

    return DiaReprocesado(
        fecha=fecha_str,
        id_corrida=id_corrida,
        id_corrida_base=id_corrida_base,
        fecha_comparacion=fecha_base,
        total_vehiculos=int(metricas.mercado()["total_vehiculos"]),
        movimiento=None if movimiento is None else dict(movimiento),
        cambios=dict(bloque_cambios),
        fila_diario=fila_diario,
        filas_modelos=tuple(filas_modelos),
        filas_reglas=tuple(filas_reglas),
        filas_cambios=tuple(filas_cambios),
    )


# ---------------------------------------------------------------------------
# Reproceso completo
# ---------------------------------------------------------------------------

def _validar_fechas(fechas: Sequence[date]) -> List[date]:
    """Fechas no vacias, sin repetidas y en orden ascendente."""
    if not fechas:
        raise ErrorReproceso(
            "hay que indicar al menos una fecha (AAAA-MM-DD)"
        )
    vistas = set()
    resultado: List[date] = []
    for fecha in fechas:
        if not isinstance(fecha, date):
            raise ErrorReproceso("fecha invalida: " + repr(fecha))
        if fecha in vistas:
            raise ErrorReproceso(
                "fecha repetida: " + fecha.isoformat()
            )
        vistas.add(fecha)
        resultado.append(fecha)
    return sorted(resultado)


def reprocesar(
    fechas: Sequence[date],
    cliente_r2: Any = None,
    cliente_d1: Any = None,
) -> ResultadoReproceso:
    """Reprocesa las fechas indicadas desde los crudos existentes de R2.

    Lee y calcula todo en memoria antes de escribir. Si cualquier crudo falta
    o es invalido, si un invariante no cuadra o si falta una corrida, lanza
    ErrorReproceso sin haber escrito en D1 ni publicado nada.
    """
    fechas_ordenadas = _validar_fechas(fechas)
    if cliente_r2 is None:
        cliente_r2 = r2.cliente_desde_entorno()
    if cliente_d1 is None:
        cliente_d1 = d1.cliente_desde_entorno()

    filas_diario = orquestador._filas_diario(cliente_d1)
    filas_modelo = orquestador._filas_modelo(cliente_d1)
    filas_por_fecha: Dict[str, Mapping[str, Any]] = {}
    for fila in filas_diario:
        clave = fila.get("fecha_reporte")
        if clave is not None:
            filas_por_fecha[str(clave)] = fila

    fechas_str = [fecha.isoformat() for fecha in fechas_ordenadas]
    for fecha_str in fechas_str:
        if fecha_str not in filas_por_fecha:
            raise ErrorReproceso(
                "no existe reporte_diario para " + fecha_str
            )

    # Fase 1: leer y calcular todo en memoria. No se escribe nada todavia.
    dias: List[DiaReprocesado] = []
    for fecha in fechas_ordenadas:
        fecha_str = fecha.isoformat()
        dias.append(_preparar_dia(
            fecha,
            filas_por_fecha[fecha_str],
            filas_por_fecha,
            cliente_d1,
            cliente_r2,
        ))

    filas_diario_previo = _reemplazar_por_fecha(
        filas_diario, [dia.fila_diario for dia in dias], fechas_str
    )
    filas_modelo_previo = _reemplazar_por_fecha(
        filas_modelo,
        [fila for dia in dias for fila in dia.filas_modelos],
        fechas_str,
    )
    try:
        history_previo = reporte.armar_history(
            filas_diario_previo, filas_modelo_previo
        )
    except reporte.ErrorContrato as error:
        raise ErrorReproceso(
            "el history resultante no cumple el contrato v1: " + str(error)
        ) from error

    # Fase 2: escribir D1 (borrar por fecha + upsert) solo de las 4 tablas
    # derivadas. No se tocan vehiculos_vistos, ventas_reales ni corridas.
    escritas: Dict[str, int] = {
        "reporte_diario": 0,
        "metricas_modelo": 0,
        "reglas_diarias": 0,
        "cambios_precio": 0,
    }
    for dia in dias:
        cliente_d1.borrar_por_fecha(
            dia.fecha, orquestador.TABLAS_DIARIAS_FECHA_REPORTE,
            "fecha_reporte",
        )
        cliente_d1.borrar_por_fecha(
            dia.fecha, orquestador.TABLAS_DIARIAS_FECHA, "fecha"
        )
        escritas["reporte_diario"] += cliente_d1.escribir_filas(
            "reporte_diario", d1.ESQUEMA["reporte_diario"],
            [dia.fila_diario], d1.CLAVES_PRIMARIAS["reporte_diario"],
        )
        escritas["metricas_modelo"] += cliente_d1.escribir_filas(
            "metricas_modelo", d1.ESQUEMA["metricas_modelo"],
            list(dia.filas_modelos), d1.CLAVES_PRIMARIAS["metricas_modelo"],
        )
        escritas["reglas_diarias"] += cliente_d1.escribir_filas(
            "reglas_diarias", d1.ESQUEMA["reglas_diarias"],
            list(dia.filas_reglas), d1.CLAVES_PRIMARIAS["reglas_diarias"],
        )
        escritas["cambios_precio"] += cliente_d1.escribir_filas(
            "cambios_precio", d1.ESQUEMA["cambios_precio"],
            list(dia.filas_cambios), d1.CLAVES_PRIMARIAS["cambios_precio"],
        )

        try:
            orquestador._verificar_cambios(
                cliente_d1, dia.fecha, dia.cambios, dia.filas_cambios,
                dia.fila_diario,
            )
        except orquestador.ErrorCorrida as error:
            raise ErrorReproceso(
                "cambios_precio no cuadra en " + dia.fecha + ": "
                + str(error)
            ) from error

    # Fase 3: releer D1 y publicar SOLO history.json.
    filas_finales = orquestador._filas_diario(cliente_d1)
    filas_modelos_finales = orquestador._filas_modelo(cliente_d1)
    try:
        history = reporte.armar_history(filas_finales, filas_modelos_finales)
    except reporte.ErrorContrato as error:
        raise ErrorReproceso(
            "el history final no cumple el contrato v1: " + str(error)
        ) from error
    if history != history_previo:
        raise ErrorReproceso(
            "el history leido de D1 no coincide con el calculado en memoria"
        )
    cliente_r2.publicar(config.NOMBRE_ARCHIVO_HISTORY, history)

    return ResultadoReproceso(
        dias=tuple(dias),
        history=history,
        filas_escritas=escritas,
    )


# ---------------------------------------------------------------------------
# Comando: python -m src.reproceso AAAA-MM-DD [AAAA-MM-DD ...]
# ---------------------------------------------------------------------------

def _parsear_fechas(argumentos: Sequence[str]) -> List[date]:
    """Convierte los argumentos de linea de comandos en fechas ISO."""
    if not argumentos:
        raise ErrorReproceso(
            "uso: python -m src.reproceso AAAA-MM-DD [AAAA-MM-DD ...]"
        )
    fechas: List[date] = []
    for texto in argumentos:
        try:
            fechas.append(date.fromisoformat(texto))
        except ValueError as error:
            raise ErrorReproceso(
                "fecha invalida " + repr(texto) + " (se espera AAAA-MM-DD)"
            ) from error
    return fechas


def _cli(argumentos: Optional[Sequence[str]] = None) -> int:
    """Ejecuta el reproceso real y muestra un informe legible."""
    textos = list(sys.argv[1:] if argumentos is None else argumentos)
    try:
        fechas = _parsear_fechas(textos)
        resultado = reprocesar(fechas)
    except Exception as error:  # noqa: BLE001 - se reporta y sale 1
        print("REPROCESO FALLIDO: " + orquestador._mensaje_seguro(error))
        return 1

    for dia in resultado.dias:
        if dia.movimiento is None:
            movimiento = "nuevos=- desaparecidos=- (dia 1)"
        else:
            movimiento = (
                "nuevos=" + str(dia.movimiento["nuevos"])
                + " desaparecidos=" + str(dia.movimiento["desaparecidos"])
            )
        base = dia.id_corrida_base or "-"
        print(
            "DIA " + dia.fecha
            + " | total=" + str(dia.total_vehiculos)
            + " | " + movimiento
            + " | bajadas=" + str(dia.cambios["bajadas"])
            + " subidas=" + str(dia.cambios["subidas"])
            + " | id_corrida_base=" + base
        )
    print(
        "REPROCESO OK: " + str(len(resultado.dias))
        + " dias | history.json actualizado"
    )
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
