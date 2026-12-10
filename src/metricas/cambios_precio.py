# -*- coding: utf-8 -*-
"""Cambios de precio - CARRO_DATA_VE.

Pieza 9 de la Fase 2. Calcula los eventos de cambio de precio (bajadas y
subidas) comparando el precio de pedido de hoy con el ultimo precio conocido.

QUE HACE ESTE MODULO
--------------------
  1. Recorre los vehiculos de HOY y obtiene su precio de pedido valido
     (reutiliza precio_de_pedido de la pieza 7, D-017).
  2. Compara con el precio anterior que viene de D1
     (vehiculos_vistos.ultimo_precio_usd).
  3. Si hay diferencia, genera un EventoCambio con delta porcentual.
  4. Devuelve el bloque `cambios_precio` del contrato v1 (seccion 3.4)
     y la lista de eventos para escribir en la tabla D1 `cambios_precio`
     (D-020, pieza 11).

QUE NO HACE, Y POR QUE
----------------------
  - No escribe en disco, ni en D1, ni en R2, ni hace peticiones de red.
  - No lee de D1: recibe precios_previos como entrada (leer D1 es de la
    pieza 11, src/almacenamiento/d1.py).
  - No decide umbrales: usa config.PRECIO_MIN/MAX y precio_de_pedido de
    src/metricas/diarias.py para que la mediana y este modulo no diverjan
    (D-017).
  - No toca el contrato ni otros modulos: solo los lee.

REGLAS DE NEGOCIO QUE APLICA
----------------------------
  - La identidad es el `id` del vehiculo (D-035). Sin id no hay evento.
  - El precio de hoy es precio_de_pedido(vehiculo, veredicto): el MISMO
    que entra en la mediana (fuera R10, sin precio numerico, fuera de
    [PRECIO_MIN, PRECIO_MAX]). Si da None, no hay evento (R2).
  - El precio anterior sale de precios_previos, por id. Si falta, es None,
    no es numero, o es <= 0, no hay evento (R3, R7). Se busca el id en texto
    (como lo guarda D1) y, si no esta, el id tal cual viene del catalogo.
  - Solo hay evento si precio_nuevo != precio_anterior (R4).
  - delta_pct = (precio_nuevo - precio_anterior) / precio_anterior * 100,
    redondeado a 2 decimales (R5).
  - Eventos ordenados por id_vehiculo para idempotencia (R8).
  - total = bajadas + subidas; bajadas = delta_pct < 0; subidas = delta_pct > 0
    (R9). Con R4 el delta nunca es 0.
  - Si precios_previos es None o vacio: bloque a ceros (no null, el contrato
    exige entero).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

if __package__ in (None, ""):  # ejecucion directa: python src/metricas/cambios_precio.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src import config
from src import utilidades as ut
from src.metricas import diarias as dia
from src.calidad import evaluador as ev


# ---------------------------------------------------------------------------
# Estructuras
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EventoCambio:
    """Un evento de cambio de precio para un vehiculo."""

    id_vehiculo: str
    fecha: str
    precio_anterior: float
    precio_nuevo: float
    delta_pct: float

    def a_dict(self) -> Dict[str, Any]:
        """Las 5 columnas de la tabla D1 `cambios_precio`, en orden."""
        return {
            "id_vehiculo": self.id_vehiculo,
            "fecha": self.fecha,
            "precio_anterior": self.precio_anterior,
            "precio_nuevo": self.precio_nuevo,
            "delta_pct": self.delta_pct,
        }


@dataclass(frozen=True)
class CambiosPrecio:
    """Resultado del calculo de cambios de precio."""

    eventos: Tuple[EventoCambio, ...]

    def bloque_cambios_precio(self) -> Dict[str, int]:
        """Bloque `cambios_precio` del contrato v1 (seccion 3.4).

        Las cuentas salen de COMPARAR los precios, no del porcentaje ya
        redondeado: un cambio de un centimo en un coche caro redondea a 0.0
        y, si se contara por el delta, el vehiculo no entraria ni en bajadas
        ni en subidas, dejando total != bajadas + subidas.
        """
        total = len(self.eventos)
        bajadas = sum(1 for e in self.eventos if e.precio_nuevo < e.precio_anterior)
        subidas = sum(1 for e in self.eventos if e.precio_nuevo > e.precio_anterior)
        return {
            "total": total,
            "bajadas": bajadas,
            "subidas": subidas,
        }

    def a_dict(self) -> Dict[str, int]:
        """Igual que bloque_cambios_precio (compatibilidad)."""
        return self.bloque_cambios_precio()

    def eventos_para_d1(self) -> List[Dict[str, Any]]:
        """Lista de dicts con las 5 columnas de la tabla D1 `cambios_precio`."""
        return [e.a_dict() for e in self.eventos]


# ---------------------------------------------------------------------------
# Calculo
# ---------------------------------------------------------------------------

def _precio_anterior_valido(valor: Any) -> Optional[float]:
    """Devuelve el precio anterior como float si es un numero > 0, sino None."""
    if valor is None:
        return None
    num = ut.a_numero(valor)
    if num is None or num <= 0:
        return None
    return float(num)


def _precio_anterior_de(
    precios_previos: Mapping[str, Any],
    id_vehiculo: str,
    vehiculo: Dict[str, Any],
) -> Any:
    """El precio anterior de un vehiculo, o None si no se conoce.

    Se busca primero por el id en texto (como lo guarda D1 en
    `vehiculos_vistos.id_vehiculo`) y, si no aparece, por el id tal cual
    viene en el catalogo, que es un numero. Sin esta segunda busqueda, un
    mapa indexado por id numerico devolveria siempre cero eventos y el
    fallo seria silencioso.
    """
    if id_vehiculo in precios_previos:
        return precios_previos[id_vehiculo]
    crudo = vehiculo.get("id")
    if crudo is not None and crudo in precios_previos:
        return precios_previos[crudo]
    return None


def calcular(
    vehiculos: Sequence[Dict[str, Any]],
    veredictos: Mapping[str, ev.Veredicto],
    precios_previos: Optional[Mapping[str, Any]] = None,
    fecha: Optional[date] = None,
    cfg: Any = None,
) -> CambiosPrecio:
    """Calcula los eventos de cambio de precio del dia.

    Args:
        vehiculos: catalogo de HOY, verbatim (list[dict]).
        veredictos: dict de veredictos del evaluador (clave = ev.clave_vehiculo).
        precios_previos: mapping id -> ultimo precio pedido conocido
            (de D1 vehiculos_vistos.ultimo_precio_usd). None o vacio = sin eventos.
        fecha: date VET del reporte (por defecto config.hoy_utc()).
        cfg: opcional; se acepta por simetria con presencia.py y no cambia
            nada (ver el comentario dentro de la funcion).

    Returns:
        CambiosPrecio con eventos y bloque del contrato.
    """
    fecha_efectiva = fecha if fecha is not None else config.hoy_utc()
    fecha_str = fecha_efectiva.isoformat()
    # `cfg` se acepta por simetria con presencia.py, pero el precio de HOY sale
    # de precio_de_pedido(), que usa el rango de config (PRECIO_MIN/MAX):
    # cambiarlo por aqui exigiria duplicar ese filtro, que es justo lo que
    # esta pieza no quiere (las dos medianas no pueden divergir, D-017).

    eventos: List[EventoCambio] = []

    if not precios_previos:
        return CambiosPrecio(eventos=tuple(eventos))

    for indice, vehiculo in enumerate(vehiculos):
        if not isinstance(vehiculo, dict):
            continue

        # Identidad: el id del vehiculo (D-035)
        id_vehiculo = ev.clave_vehiculo(vehiculo, indice)
        if id_vehiculo.startswith("#"):  # sin id real (indice fallback)
            continue

        # Precio de hoy: el MISMO que entra en la mediana (D-017, R2)
        veredicto = veredictos.get(id_vehiculo)
        precio_nuevo = dia.precio_de_pedido(vehiculo, veredicto)
        if precio_nuevo is None:
            continue

        # Precio anterior (R3, R7)
        precio_anterior = _precio_anterior_valido(
            _precio_anterior_de(precios_previos, id_vehiculo, vehiculo))
        if precio_anterior is None:
            continue

        # Solo hay evento si el precio es DISTINTO (R4)
        if precio_nuevo == precio_anterior:
            continue

        # delta_pct redondeado a 2 decimales (R5)
        delta = (precio_nuevo - precio_anterior) / precio_anterior * 100.0
        delta_pct = round(delta, 2)

        eventos.append(EventoCambio(
            id_vehiculo=id_vehiculo,
            fecha=fecha_str,
            precio_anterior=precio_anterior,
            precio_nuevo=precio_nuevo,
            delta_pct=delta_pct,
        ))

    # Orden estable por id_vehiculo para idempotencia (R8)
    eventos.sort(key=lambda e: e.id_vehiculo)

    return CambiosPrecio(eventos=tuple(eventos))


# ---------------------------------------------------------------------------
# Autoverificacion: python src\metricas\cambios_precio.py
# ---------------------------------------------------------------------------

def _vehiculo_test(id_str: str, slug: str, price: str, **extra) -> Dict[str, Any]:
    """Vehiculo de prueba basico."""
    base = {
        "id": id_str,
        "slug": slug,
        "url": f"https://conduceapp.com/vehiculo/{slug}",
        "brand": "Toyota",
        "model": "Corolla",
        "year": "2024",
        "price": price,
        "city_name": "Caracas",
        "city_id": "1",
        "image": f"https://cdn.conduceapp.com/fotos/{id_str}.jpg",
        "version": "LE",
        "vehicle_type": "car",
        "country_id": "5",
    }
    base.update(extra)
    return base


def _autoverificar() -> List[str]:
    """Comprueba los casos del criterio de aceptacion. Vacio = OK."""
    problemas: List[str] = []
    fecha = date(2026, 12, 8)

    # Helper: veredicto limpio (ok) para un vehiculo
    from src.calidad import evaluador as ev

    def veredicto_ok(veh: Dict[str, Any]) -> ev.Veredicto:
        return ev.evaluar_vehiculo(veh, config)

    # 1) El precio baja -> evento con delta negativo, bajadas = 1, total = 1
    v1 = _vehiculo_test("1", "v-1", "18000")
    verd1 = veredicto_ok(v1)
    res = calcular([v1], {"1": verd1}, {"1": 20000.0}, fecha=fecha)
    if len(res.eventos) != 1:
        problemas.append(f"Caso 1: se esperaba 1 evento, hay {len(res.eventos)}")
    else:
        e = res.eventos[0]
        if e.id_vehiculo != "1":
            problemas.append(f"Caso 1: id_vehiculo incorrecto: {e.id_vehiculo}")
        if e.precio_anterior != 20000.0 or e.precio_nuevo != 18000.0:
            problemas.append(f"Caso 1: precios incorrectos: ant={e.precio_anterior}, nuevo={e.precio_nuevo}")
        if e.delta_pct >= 0:
            problemas.append(f"Caso 1: delta_pct deberia ser negativo: {e.delta_pct}")
        bloque = res.bloque_cambios_precio()
        if bloque["total"] != 1 or bloque["bajadas"] != 1 or bloque["subidas"] != 0:
            problemas.append(f"Caso 1: bloque incorrecto: {bloque}")

    # 2) El precio sube -> subidas = 1
    v2 = _vehiculo_test("2", "v-2", "22000")
    verd2 = veredicto_ok(v2)
    res = calcular([v2], {"2": verd2}, {"2": 20000.0}, fecha=fecha)
    if len(res.eventos) != 1:
        problemas.append(f"Caso 2: se esperaba 1 evento, hay {len(res.eventos)}")
    else:
        e = res.eventos[0]
        if e.delta_pct <= 0:
            problemas.append(f"Caso 2: delta_pct deberia ser positivo: {e.delta_pct}")
        bloque = res.bloque_cambios_precio()
        if bloque["subidas"] != 1 or bloque["bajadas"] != 0:
            problemas.append(f"Caso 2: bloque incorrecto: {bloque}")

    # 3) El precio es igual -> no hay evento, total = 0
    v3 = _vehiculo_test("3", "v-3", "20000")
    verd3 = veredicto_ok(v3)
    res = calcular([v3], {"3": verd3}, {"3": 20000.0}, fecha=fecha)
    if len(res.eventos) != 0:
        problemas.append(f"Caso 3: se esperaba 0 eventos, hay {len(res.eventos)}")
    bloque = res.bloque_cambios_precio()
    if bloque["total"] != 0 or bloque["bajadas"] != 0 or bloque["subidas"] != 0:
        problemas.append(f"Caso 3: bloque deberia ser ceros: {bloque}")

    # 4) Vehiculo sin id -> no hay evento
    v4 = _vehiculo_test("", "v-4", "18000")  # id vacio -> clave sera "#0"
    verd4 = veredicto_ok(v4)
    res = calcular([v4], {"#0": verd4}, {"1": 20000.0}, fecha=fecha)
    if len(res.eventos) != 0:
        problemas.append(f"Caso 4: vehiculo sin id no deberia generar evento, hay {len(res.eventos)}")

    # 5) Sin precio anterior -> no hay evento (vehiculo nuevo)
    v5 = _vehiculo_test("5", "v-5", "18000")
    verd5 = veredicto_ok(v5)
    res = calcular([v5], {"5": verd5}, {}, fecha=fecha)  # precios_previos vacio
    if len(res.eventos) != 0:
        problemas.append(f"Caso 5: sin precio anterior no deberia haber evento, hay {len(res.eventos)}")

    # 6) Precio actual fuera de rango o marcado por R10 -> no hay evento
    # 6a) Fuera de rango (R10)
    v6a = _vehiculo_test("6a", "v-6a", "100")  # alquiler -> R10
    verd6a = veredicto_ok(v6a)
    res = calcular([v6a], {"6a": verd6a}, {"6a": 20000.0}, fecha=fecha)
    if len(res.eventos) != 0:
        problemas.append(f"Caso 6a: precio con R10 no deberia generar evento, hay {len(res.eventos)}")

    # 6b) Fuera de rango superior
    v6b = _vehiculo_test("6b", "v-6b", "600000")
    verd6b = veredicto_ok(v6b)
    res = calcular([v6b], {"6b": verd6b}, {"6b": 20000.0}, fecha=fecha)
    if len(res.eventos) != 0:
        problemas.append(f"Caso 6b: precio fuera de rango max no deberia generar evento, hay {len(res.eventos)}")

    # 7) Precio anterior 0 o None -> no hay evento
    v7a = _vehiculo_test("7a", "v-7a", "18000")
    verd7a = veredicto_ok(v7a)
    res = calcular([v7a], {"7a": verd7a}, {"7a": 0}, fecha=fecha)
    if len(res.eventos) != 0:
        problemas.append(f"Caso 7a: precio anterior 0 no deberia generar evento, hay {len(res.eventos)}")

    v7b = _vehiculo_test("7b", "v-7b", "18000")
    verd7b = veredicto_ok(v7b)
    res = calcular([v7b], {"7b": verd7b}, {"7b": None}, fecha=fecha)
    if len(res.eventos) != 0:
        problemas.append(f"Caso 7b: precio anterior None no deberia generar evento, hay {len(res.eventos)}")

    # 8) total = bajadas + subidas y total = numero de eventos
    v8a = _vehiculo_test("8a", "v-8a", "18000")
    v8b = _vehiculo_test("8b", "v-8b", "22000")
    verd8 = {k: veredicto_ok(v) for k, v in {"8a": v8a, "8b": v8b}.items()}
    res = calcular([v8a, v8b], verd8, {"8a": 20000.0, "8b": 20000.0}, fecha=fecha)
    if len(res.eventos) != 2:
        problemas.append(f"Caso 8: se esperaban 2 eventos, hay {len(res.eventos)}")
    bloque = res.bloque_cambios_precio()
    if bloque["total"] != bloque["bajadas"] + bloque["subidas"]:
        problemas.append(f"Caso 8: total != bajadas + subidas: {bloque}")
    if bloque["total"] != len(res.eventos):
        problemas.append(f"Caso 8: total != num eventos: {bloque}")

    # 9) Los eventos salen ordenados por id_vehiculo
    v9a = _vehiculo_test("B", "v-B", "18000")
    v9b = _vehiculo_test("A", "v-A", "22000")
    verd9 = {k: veredicto_ok(v) for k, v in {"B": v9a, "A": v9b}.items()}
    res = calcular([v9a, v9b], verd9, {"A": 20000.0, "B": 20000.0}, fecha=fecha)
    ids = [e.id_vehiculo for e in res.eventos]
    if ids != ["A", "B"]:
        problemas.append(f"Caso 9: eventos no ordenados por id: {ids}")

    # 10) eventos_para_d1() devuelve las 5 claves de la tabla, con fecha YYYY-MM-DD
    v10 = _vehiculo_test("10", "v-10", "18000")
    verd10 = veredicto_ok(v10)
    res = calcular([v10], {"10": verd10}, {"10": 20000.0}, fecha=fecha)
    d1_rows = res.eventos_para_d1()
    if len(d1_rows) != 1:
        problemas.append(f"Caso 10: se esperaba 1 fila para D1, hay {len(d1_rows)}")
    else:
        row = d1_rows[0]
        expected_keys = {"id_vehiculo", "fecha", "precio_anterior", "precio_nuevo", "delta_pct"}
        if set(row.keys()) != expected_keys:
            problemas.append(f"Caso 10: claves incorrectas: {set(row.keys())}")
        if row["fecha"] != "2026-12-08":
            problemas.append(f"Caso 10: fecha incorrecta: {row['fecha']}")

    # 11) a_dict() devuelve exactamente {"total", "bajadas", "subidas"}
    v11 = _vehiculo_test("11", "v-11", "18000")
    verd11 = veredicto_ok(v11)
    res = calcular([v11], {"11": verd11}, {"11": 20000.0}, fecha=fecha)
    d = res.a_dict()
    if set(d.keys()) != {"total", "bajadas", "subidas"}:
        problemas.append(f"Caso 11: claves incorrectas en a_dict: {set(d.keys())}")

    # 12) Con precios_previos vacio el bloque sale a ceros (no null)
    v12 = _vehiculo_test("12", "v-12", "18000")
    verd12 = veredicto_ok(v12)
    res = calcular([v12], {"12": verd12}, None, fecha=fecha)
    bloque = res.bloque_cambios_precio()
    if bloque != {"total": 0, "bajadas": 0, "subidas": 0}:
        problemas.append(f"Caso 12: bloque deberia ser ceros: {bloque}")

    # Verificacion extra: el bloque tiene exactamente las 3 claves del contrato
    if set(res.bloque_cambios_precio().keys()) != {"total", "bajadas", "subidas"}:
        problemas.append("El bloque no tiene exactamente las 3 claves del contrato")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    if problemas:
        print(f"FALLOS en los cambios de precio: {len(problemas)}")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    print("CAMBIOS PRECIO OK: total / bajadas / subidas + eventos para D1")
    return 0


if __name__ == "__main__":
    sys.exit(_imprimir())
