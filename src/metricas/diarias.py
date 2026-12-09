# -*- coding: utf-8 -*-
"""Metricas diarias del reporte - CARRO_DATA_VE.

Pieza 7 de la Fase 2. Convierte un lote de vehiculos (con sus veredictos) en
las cifras que publica el bloque `mercado` del contrato v1 y en el desglose
por regla que publica el bloque `calidad`.

QUE HACE ESTE MODULO
--------------------
  1. Evalua el lote con el evaluador (src/calidad/evaluador.py).
  2. Cuenta: total, sin_errores, con_errores, con_advertencias.
  3. Calcula las dos medianas: la de precio pedido (acotada) y la de precio
     de cierre real (testigo externo).
  4. Calcula el tamanho de la muestra de la mediana de pedido (base_mediana),
     para que la web pueda declarar con cuantos vehiculos se calculo.
  5. Resume regla por regla: cuantos vehiculos la activaron y hasta 3 slugs
     de ejemplo.

QUE NO HACE, Y POR QUE
----------------------
  - No escribe en disco ni en la red.
  - No tiene reloj propio: la fecha del reporte la recibe quien llama, y de
    ella depende el techo de R03 (D-032).
  - No sabe nada de D1, de R2 ni del esquema de la web.
  - No decide nada de negocio: los umbrales salen de src/config.py.

REGLAS DE NEGOCIO QUE APLICA
----------------------------
  - `total_vehiculos` cuenta IDs DISTINTOS: un id duplicado cuenta una vez,
    igual que en el evaluador y que en R02.
  - `sin_errores` = los que no tienen ningun ERROR (incluye los que solo
    tienen advertencias). `con_errores` = los que tienen al menos uno.
    Invariante del contrato: total = sin_errores + con_errores.
  - `con_advertencias` es un subconjunto de `sin_errores`: un vehiculo con
    ERROR no cuenta como advertencia, aunque tambien la tenga.
  - `mediana_pedido_usd`: solo precios dentro de [PRECIO_MIN .. PRECIO_MAX]
    y de vehiculos NO marcados por R10 (D-017).
  - `mediana_cierre_usd`: mediana de los precios del feed de ventas, sin
    filtro de rango: la mediana es robusta a los valores extremos y ese feed
    es un testigo externo (D-017).
  - `ventas_reales_total`: cuantas ventas trae el feed ese dia.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

if __package__ in (None, ""):  # ejecucion directa: python src/metricas/diarias.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src import config
from src import utilidades as ut
from src.calidad import evaluador as ev
from src.calidad import reglas as R


@dataclass(frozen=True)
class ResumenRegla:
    """Una regla que se activo ese dia."""

    codigo: str
    nivel: str
    vehiculos_afectados: int
    ejemplos: Tuple[str, ...]

    def a_dict(self) -> Dict[str, Any]:
        """Entrada del bloque `calidad` del contrato v1 (seccion 3.6)."""
        return {
            "codigo": self.codigo,
            "nivel": self.nivel,
            "vehiculos_afectados": self.vehiculos_afectados,
            "ejemplos": list(self.ejemplos),
        }


@dataclass(frozen=True)
class MetricasDiarias:
    """Las cifras del dia, tal como las publica el contrato v1."""

    fecha_reporte: str
    total_vehiculos: int
    sin_errores: int
    con_errores: int
    con_advertencias: int
    ventas_reales_total: int
    mediana_pedido_usd: Optional[float]
    mediana_cierre_usd: Optional[float]
    base_mediana: int
    rango_mediana: Dict[str, int]
    reglas: Tuple[ResumenRegla, ...]

    def mercado(self) -> Dict[str, Any]:
        """Bloque `mercado` del contrato v1 (seccion 3.2)."""
        return {
            "total_vehiculos": self.total_vehiculos,
            "sin_errores": self.sin_errores,
            "con_errores": self.con_errores,
            "con_advertencias": self.con_advertencias,
            "mediana_pedido_usd": self.mediana_pedido_usd,
            "mediana_cierre_usd": self.mediana_cierre_usd,
            "ventas_reales_total": self.ventas_reales_total,
            "base_mediana": self.base_mediana,
        }

    def calidad(self) -> List[Dict[str, Any]]:
        """Bloque `calidad` del contrato v1 (seccion 3.6)."""
        return [regla.a_dict() for regla in self.reglas]

    def a_dict(self) -> Dict[str, Any]:
        """Los dos bloques que calcula esta pieza."""
        return {"mercado": self.mercado(), "calidad": self.calidad()}


def mediana_publicable(valores: Sequence[float]) -> Optional[float]:
    """Mediana sin decimales innecesarios (contrato v1, seccion 2.3).

    Publica: la usa tambien src/metricas/presencia.py para la mediana de
    cada modelo, con las MISMAS reglas que la mediana general (D-017).
    """
    resultado = ut.mediana(valores)
    if resultado is None:
        return None
    if float(resultado).is_integer():
        return int(resultado)
    return round(float(resultado), 2)


def precio_de_pedido(
    vehiculo: Dict[str, Any],
    veredicto: Optional[ev.Veredicto],
) -> Optional[float]:
    """El precio que entra en la mediana de pedido de un vehiculo, o None.

    Fuera los vehiculos marcados por R10 (D-017), los que no tienen precio
    numerico y los que estan fuera del rango de la mediana.

    Publica: la usa tambien src/metricas/presencia.py para la mediana de
    cada modelo, para que las dos medianas no puedan divergir.
    """
    if veredicto is None or "R10" in veredicto.codigos:
        return None
    if not isinstance(vehiculo, dict):
        return None
    precio = ut.a_numero(vehiculo.get("price"))
    if precio is None:
        return None
    if precio < config.PRECIO_MIN or precio > config.PRECIO_MAX:
        return None
    return float(precio)


def precios_de_pedido(
    vehiculos: Sequence[Dict[str, Any]],
    veredictos: Dict[str, ev.Veredicto],
) -> List[float]:
    """Precios que entran en la mediana de pedido.

    Fuera los vehiculos marcados por R10 (D-017), los que no tienen precio
    numerico y los que estan fuera del rango de la mediana.
    """
    precios: List[float] = []
    for indice, vehiculo in enumerate(vehiculos):
        if not isinstance(vehiculo, dict):
            continue
        veredicto = veredictos.get(ev.clave_vehiculo(vehiculo, indice))
        precio = precio_de_pedido(vehiculo, veredicto)
        if precio is not None:
            precios.append(precio)
    return precios


def _precios_de_cierre(ventas: Sequence[Dict[str, Any]]) -> List[float]:
    """Precios de cierre del feed de ventas (testigo externo)."""
    precios: List[float] = []
    for venta in ventas:
        if not isinstance(venta, dict):
            continue
        precio = ut.a_numero(venta.get("price"))
        if precio is None:
            continue
        precios.append(float(precio))
    return precios


def _resumen_de_reglas(
    veredictos: Dict[str, ev.Veredicto],
) -> Tuple[ResumenRegla, ...]:
    """Una entrada por regla que se activo, ordenada por codigo.

    Solo aparecen las reglas que detectaron algo: no se escribe fila de las
    que no se activaron (contrato v1, seccion 3.6).
    """
    nivel_por_codigo = {codigo: nivel for codigo, nivel, _ in R.REGISTRY}
    conteo: Dict[str, int] = {}
    ejemplos: Dict[str, List[str]] = {}
    for veredicto in veredictos.values():
        for codigo in veredicto.codigos:
            conteo[codigo] = conteo.get(codigo, 0) + 1
            lista = ejemplos.setdefault(codigo, [])
            if veredicto.slug and len(lista) < config.LIMITE_EJEMPLOS_POR_REGLA:
                lista.append(veredicto.slug)
    resumen: List[ResumenRegla] = []
    for codigo in sorted(conteo):
        resumen.append(ResumenRegla(
            codigo=codigo,
            nivel=nivel_por_codigo.get(codigo, R.NIVEL_ERROR),
            vehiculos_afectados=conteo[codigo],
            ejemplos=tuple(ejemplos.get(codigo, [])),
        ))
    return tuple(resumen)


def calcular(
    vehiculos: Sequence[Dict[str, Any]],
    ventas: Sequence[Dict[str, Any]] = (),
    fecha: Optional[date] = None,
    cfg: Any = None,
) -> MetricasDiarias:
    """Calcula las metricas del dia.

    `fecha` es la fecha del snapshot (el dia al que pertenecen los datos). De
    ella depende el techo de R03 (D-032): si no se pasa, se usa la fecha de
    ejecucion, que es lo correcto en la corrida diaria.
    """
    fecha_efectiva = fecha if fecha is not None else config.hoy_utc()
    cfg_efectivo = (cfg if cfg is not None
                    else config.config_con_fecha(fecha_efectiva))

    veredictos = ev.evaluar_lote(list(vehiculos), cfg_efectivo)

    # Los precios que entran en la mediana se calculan UNA vez: de esa misma
    # lista sale el tamano de la muestra (base_mediana).
    precios = precios_de_pedido(vehiculos, veredictos)

    total = len(veredictos)
    con_errores = sum(1 for v in veredictos.values()
                      if v.veredicto == ev.VEREDICTO_ERROR)
    con_advertencias = sum(1 for v in veredictos.values()
                           if v.veredicto == ev.VEREDICTO_ADVERTENCIA)
    sin_errores = total - con_errores

    return MetricasDiarias(
        fecha_reporte=fecha_efectiva.isoformat(),
        total_vehiculos=total,
        sin_errores=sin_errores,
        con_errores=con_errores,
        con_advertencias=con_advertencias,
        ventas_reales_total=len(ventas),
        mediana_pedido_usd=mediana_publicable(precios),
        mediana_cierre_usd=mediana_publicable(_precios_de_cierre(ventas)),
        base_mediana=len(precios),
        rango_mediana={"min_usd": config.PRECIO_MIN,
                       "max_usd": config.PRECIO_MAX},
        reglas=_resumen_de_reglas(veredictos),
    )


# ---------------------------------------------------------------------------
# Autoverificacion: python src\metricas\diarias.py
# ---------------------------------------------------------------------------

def _autoverificar() -> List[str]:
    """Comprueba los casos del criterio de aceptacion. Vacio = OK."""
    problemas: List[str] = []
    fecha = date(2026, 12, 8)

    # Lote de tres: uno ok, uno con error, uno con advertencia.
    # Precios distintos: si compartieran clave, R12 loseria gemelos y
    # los tres tendrian advertencias (el caso se comprueba aparte).
    ok = dict(R.VEHICULO_OK, id="1", slug="ok-1", price="18500")
    error = dict(R.VEHICULO_OK, id="2", slug="err-2", model="",
                 price="20000")
    aviso = dict(R.VEHICULO_OK, id="3", slug="adv-3", version="-",
                 price="21000")
    m = calcular([ok, error, aviso], fecha=fecha)
    if m.total_vehiculos != 3:
        problemas.append(f"total deberia ser 3, es {m.total_vehiculos}")
    if m.sin_errores != 2:
        problemas.append(f"sin_errores deberia ser 2, es {m.sin_errores}")
    if m.con_errores != 1:
        problemas.append(f"con_errores deberia ser 1, es {m.con_errores}")
    if m.con_advertencias != 1:
        problemas.append(f"con_advertencias deberia ser 1, es {m.con_advertencias}")
    if m.sin_errores + m.con_errores != m.total_vehiculos:
        problemas.append("no se cumple total = sin_errores + con_errores")
    if m.con_advertencias > m.sin_errores:
        problemas.append("con_advertencias deberia ser subconjunto de sin_errores")

    # Lote vacio: todo a cero y las medianas nulas.
    vacio = calcular([], fecha=fecha)
    if vacio.total_vehiculos != 0 or vacio.sin_errores != 0:
        problemas.append("un lote vacio deberia dar cero vehiculos")
    if vacio.mediana_pedido_usd is not None or vacio.mediana_cierre_usd is not None:
        problemas.append("un lote vacio deberia dar medianas nulas")
    if vacio.reglas:
        problemas.append("un lote vacio no deberia traer reglas")

    # R10 fuera de la mediana: el alquiler de $100 no la contamina.
    con_alquiler = calcular(
        [dict(R.VEHICULO_OK, id="1", slug="a-1", price="100"),
         dict(R.VEHICULO_OK, id="2", slug="a-2", price="20000")],
        fecha=fecha)
    if con_alquiler.mediana_pedido_usd != 20000:
        problemas.append("la mediana deberia ignorar el alquiler: es "
                          f"{con_alquiler.mediana_pedido_usd}")

    # D-032: el techo sale de la fecha del snapshot, no de la de ejecucion.
    futuro = dict(R.VEHICULO_OK, id="1", slug="f-1", year="2028")
    if calcular([futuro], fecha=date(2026, 12, 8)).con_errores != 1:
        problemas.append("con techo 2027, el anio 2028 deberia ser ERROR")
    if calcular([futuro], fecha=date(2027, 12, 8)).con_errores != 0:
        problemas.append("con techo 2028, el anio 2028 no deberia ser ERROR")

    # P-006: un duplicado de identidad no es un gemelo.
    duplicado = calcular([dict(R.VEHICULO_OK), dict(R.VEHICULO_OK)], fecha=fecha)
    codigos = {regla.codigo for regla in duplicado.reglas}
    if "R12" in codigos:
        problemas.append("un duplicado de identidad no deberia activar R12")
    if "R02" not in codigos:
        problemas.append("un duplicado de identidad deberia activar R02")

    # El desglose por regla solo trae las que se activaron, con 3 ejemplos.
    muchos = [dict(R.VEHICULO_OK, id=str(9000 + i), slug=f"slug-{i}",
                   version="-") for i in range(5)]
    detalle = calcular(muchos, fecha=fecha)
    r08 = [regla for regla in detalle.reglas if regla.codigo == "R08"]
    if not r08:
        problemas.append("R08 deberia aparecer en el desglose")
    elif r08[0].vehiculos_afectados != 5:
        problemas.append("R08 deberia afectar a los 5 vehiculos")
    elif len(r08[0].ejemplos) != config.LIMITE_EJEMPLOS_POR_REGLA:
        problemas.append("R08 deberia llevar 3 ejemplos, no "
                          f"{len(r08[0].ejemplos)}")
    if [r.codigo for r in detalle.reglas] != sorted(r.codigo for r in detalle.reglas):
        problemas.append("el desglose deberia ir ordenado por codigo")

    # El bloque `mercado` tiene las claves del contrato v1.
    bloque = m.mercado()
    esperadas = {"total_vehiculos", "sin_errores", "con_errores",
                 "con_advertencias", "mediana_pedido_usd", "mediana_cierre_usd",
                 "ventas_reales_total", "base_mediana"}
    if set(bloque) != esperadas:
        problemas.append("el bloque mercado no tiene las claves del contrato")
    if bloque.get("base_mediana") != 3:
        problemas.append(
            f"base_mediana deberia ser 3, es {bloque.get('base_mediana')}")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    if problemas:
        print(f"FALLOS en las metricas diarias: {len(problemas)}")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    print("METRICAS DIARIAS OK: total / sin_errores / con_errores / "
          "con_advertencias + las dos medianas + desglose por regla")
    return 0


if __name__ == "__main__":
    sys.exit(_imprimir())
