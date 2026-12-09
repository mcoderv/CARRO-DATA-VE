# -*- coding: utf-8 -*-
"""
presencia.py -- CARRO_DATA_VE

Pieza 8: quien aparecio, quien se fue y como van los modelos vigilados.

QUE HACE ESTE MODULO
--------------------
  1. Compara el catalogo de hoy con el de ayer y arma el bloque
     "movimiento" del contrato v1:
       - nuevos: ids de hoy que ayer no estaban
       - desaparecidos: ids de ayer que hoy no estan
       - de los desaparecidos, cuales tienen venta confirmada (su slug
         aparece en el feed de ventas) y cuales se retiraron sin venta
  2. Repite el desglose por modelo vigilado (bloque "modelos"): activos,
     nuevos, desaparecidos, vendidos, retirados y la mediana de precio
     pedido del modelo.

QUE NO HACE, Y POR QUE
----------------------
  - No escribe en disco ni en la red.
  - No lee de D1: recibe el catalogo de ayer como entrada. Leerlo de D1 es
    de la pieza 11 (src/almacenamiento/d1.py).
  - No cuenta los vehiculos con error ni las reglas: eso es de la pieza 7
    (src/metricas/diarias.py). Aqui solo hay presencia.
  - No decide nada de negocio: los modelos vigilados salen de src/config.py.

REGLAS DE NEGOCIO QUE APLICA
----------------------------
  - La identidad de un vehiculo es su id (D-035). El feed de ventas NO
    trae id (D-022), asi que el cruce de ventas es por slug (D-018).
  - Un vehiculo sin id no se puede seguir de un dia a otro: no cuenta como
    nuevo ni como desaparecido, porque no se puede saber si estaba ayer.
  - El bloque "movimiento" es null cuando no hay catalogo de ayer con el
    que comparar (contrato v1, seccion 3.3). No es un objeto con ceros.
  - La mediana de pedido de un modelo usa las MISMAS reglas que la mediana
    general (D-017): fuera los marcados por R10 y fuera del rango. Se
    reutiliza la funcion de la pieza 7 para que no puedan divergir.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

if __package__ in (None, ""):  # ejecucion directa: python src/metricas/presencia.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src import config
from src import utilidades as ut
from src.calidad import evaluador as ev
from src.metricas import diarias as dia


__all__ = [
    "Movimiento",
    "ModeloMetricas",
    "Presencia",
    "calcular",
]


# ---------------------------------------------------------------------------
# Estructuras
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Movimiento:
    """El bloque "movimiento" del contrato v1 (seccion 3.3)."""

    nuevos: int
    desaparecidos: int
    desaparecidos_vendidos: int
    desaparecidos_retirados: int

    def a_dict(self) -> Dict[str, Any]:
        """El bloque tal como lo publica el contrato v1."""
        return {
            "nuevos": self.nuevos,
            "desaparecidos": self.desaparecidos,
            "desaparecidos_vendidos": self.desaparecidos_vendidos,
            "desaparecidos_retirados": self.desaparecidos_retirados,
        }


@dataclass(frozen=True)
class ModeloMetricas:
    """Una fila del bloque "modelos" del contrato v1 (seccion 3.5)."""

    marca: str
    modelo: str
    activos: int
    nuevos: int
    desaparecidos: int
    desaparecidos_vendidos: int
    desaparecidos_retirados: int
    mediana_pedido_usd: Optional[float]

    def a_dict(self) -> Dict[str, Any]:
        """La fila tal como la publica el contrato v1."""
        return {
            "marca": self.marca,
            "modelo": self.modelo,
            "activos": self.activos,
            "nuevos": self.nuevos,
            "desaparecidos": self.desaparecidos,
            "desaparecidos_vendidos": self.desaparecidos_vendidos,
            "desaparecidos_retirados": self.desaparecidos_retirados,
            "mediana_pedido_usd": self.mediana_pedido_usd,
        }


@dataclass(frozen=True)
class Presencia:
    """Lo que produce esta pieza: el bloque movimiento y el bloque modelos."""

    fecha_reporte: str
    movimiento: Optional[Movimiento]
    modelos: Tuple[ModeloMetricas, ...]

    def bloque_movimiento(self) -> Optional[Dict[str, Any]]:
        """El bloque movimiento, o null si no habia con que comparar."""
        if self.movimiento is None:
            return None
        return self.movimiento.a_dict()

    def bloque_modelos(self) -> List[Dict[str, Any]]:
        """El bloque modelos: un array, en el orden de config.py."""
        return [modelo.a_dict() for modelo in self.modelos]

    def a_dict(self) -> Dict[str, Any]:
        """Los dos bloques que calcula esta pieza."""
        return {"movimiento": self.bloque_movimiento(),
                "modelos": self.bloque_modelos()}


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------

def _id_de(vehiculo: Any) -> Optional[str]:
    """La identidad del vehiculo: su id como texto. None si no lo tiene.

    El id es la llave de la tabla vehiculos_vistos (D-019) y la que permite
    seguir un vehiculo de un dia a otro.
    """
    if not isinstance(vehiculo, dict):
        return None
    valor = vehiculo.get("id")
    if valor is None or isinstance(valor, bool):
        return None
    texto = str(valor).strip()
    return texto or None


def _slug_de(vehiculo: Any) -> str:
    """El slug del vehiculo, normalizado para el cruce con las ventas.

    El feed de ventas no trae id (D-022): la llave del cruce es el slug
    (D-018). Se compara en texto normalizado, como el resto del pipeline.
    """
    if not isinstance(vehiculo, dict):
        return ""
    return ut.normalizar_texto(vehiculo.get("slug"))


def _slugs_de_ventas(ventas: Sequence[Dict[str, Any]]) -> Set[str]:
    """Los slugs con venta confirmada: los que trae el feed de ventas."""
    slugs: Set[str] = set()
    for venta in ventas or ():
        if not isinstance(venta, dict):
            continue
        slug = ut.normalizar_texto(venta.get("slug"))
        if slug:
            slugs.add(slug)
    return slugs


def _mapa_por_id(vehiculos: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Los vehiculos con id, indexados por id. El primero de cada id gana.

    Un id repetido (R02) es el mismo vehiculo: se guarda una sola vez.
    """
    mapa: Dict[str, Dict[str, Any]] = {}
    for vehiculo in vehiculos:
        identificador = _id_de(vehiculo)
        if identificador and identificador not in mapa:
            mapa[identificador] = vehiculo
    return mapa


def _es_del_modelo(vehiculo: Dict[str, Any], vigilado: Any) -> bool:
    """True si el vehiculo es del modelo vigilado (igualdad normalizada).

    Coincidencia por igualdad, nunca por subcadena (D-027): "Corolla Cross"
    no cuenta como Corolla.
    """
    return ut.coincide_modelo(vehiculo, vigilado.marca, vigilado.modelo,
                              vigilado.alias)


# ---------------------------------------------------------------------------
# Calculo
# ---------------------------------------------------------------------------

def calcular(
    catalogo_hoy: Sequence[Dict[str, Any]],
    catalogo_ayer: Optional[Sequence[Dict[str, Any]]] = None,
    ventas: Sequence[Dict[str, Any]] = (),
    fecha: Optional[date] = None,
    cfg: Any = None,
) -> Presencia:
    """Calcula la presencia del dia.

    "catalogo_ayer" es el catalogo del ultimo dia con datos. Si es None no
    hay con que comparar: el bloque movimiento sale en null (contrato v1,
    seccion 3.3) y los cuatro campos de movimiento de cada modelo salen
    en 0, porque el contrato los exige enteros.

    "ventas" es el feed de ventas: sirve para saber cuales de los
    desaparecidos tienen venta confirmada (cruce por slug, D-018).
    """
    fecha_efectiva = fecha if fecha is not None else config.hoy_utc()
    cfg_efectivo = (cfg if cfg is not None
                    else config.config_con_fecha(fecha_efectiva))

    hoy = [v for v in (catalogo_hoy or ()) if isinstance(v, dict)]
    hay_ayer = catalogo_ayer is not None
    ayer = ([v for v in (catalogo_ayer or ()) if isinstance(v, dict)]
            if hay_ayer else [])

    mapa_hoy = _mapa_por_id(hoy)
    mapa_ayer = _mapa_por_id(ayer)

    ids_nuevos = (set(mapa_hoy) - set(mapa_ayer)) if hay_ayer else set()
    ids_desaparecidos = (set(mapa_ayer) - set(mapa_hoy)) if hay_ayer else set()

    slugs_vendidos = _slugs_de_ventas(ventas)

    movimiento: Optional[Movimiento] = None
    if hay_ayer:
        vendidos = 0
        for identificador in sorted(ids_desaparecidos):
            slug = _slug_de(mapa_ayer[identificador])
            if slug and slug in slugs_vendidos:
                vendidos += 1
        desaparecidos = len(ids_desaparecidos)
        movimiento = Movimiento(
            nuevos=len(ids_nuevos),
            desaparecidos=desaparecidos,
            desaparecidos_vendidos=vendidos,
            desaparecidos_retirados=desaparecidos - vendidos,
        )

    veredictos = ev.evaluar_lote(hoy, cfg_efectivo)

    modelos: List[ModeloMetricas] = []
    for vigilado in config.MODELOS_VIGILADOS:
        claves: Set[str] = set()
        ids_nuevos_del_modelo: Set[str] = set()
        precios: List[float] = []
        for indice, vehiculo in enumerate(hoy):
            if not _es_del_modelo(vehiculo, vigilado):
                continue
            clave = ev.clave_vehiculo(vehiculo, indice)
            if clave not in claves:
                claves.add(clave)
            identificador = _id_de(vehiculo)
            if identificador and identificador in ids_nuevos:
                ids_nuevos_del_modelo.add(identificador)
            precio = dia.precio_de_pedido(vehiculo, veredictos.get(clave))
            if precio is not None:
                precios.append(precio)

        desaparecidos = 0
        vendidos = 0
        for identificador in sorted(ids_desaparecidos):
            vehiculo = mapa_ayer[identificador]
            if not _es_del_modelo(vehiculo, vigilado):
                continue
            desaparecidos += 1
            slug = _slug_de(vehiculo)
            if slug and slug in slugs_vendidos:
                vendidos += 1

        modelos.append(ModeloMetricas(
            marca=vigilado.marca,
            modelo=vigilado.modelo,
            activos=len(claves),
            nuevos=len(ids_nuevos_del_modelo),
            desaparecidos=desaparecidos,
            desaparecidos_vendidos=vendidos,
            desaparecidos_retirados=desaparecidos - vendidos,
            mediana_pedido_usd=dia.mediana_publicable(precios),
        ))

    return Presencia(
        fecha_reporte=fecha_efectiva.isoformat(),
        movimiento=movimiento,
        modelos=tuple(modelos),
    )


# ---------------------------------------------------------------------------
# Autoverificacion: python src\metricas\presencia.py
# ---------------------------------------------------------------------------

def _vehiculo(identificador: str, slug: str, marca: str, modelo: str,
              precio: str) -> Dict[str, Any]:
    """Vehiculo de prueba completo (todos los campos que exige el feed)."""
    return {
        "id": identificador,
        "slug": slug,
        "url": f"https://conduceapp.com/vehiculo/{slug}",
        "brand": marca,
        "model": modelo,
        "year": "2024",
        "price": precio,
        "city_name": "Caracas",
        "city_id": "1",
        "image": f"https://cdn.conduceapp.com/fotos/{identificador}.jpg",
        "version": "LE",
        "vehicle_type": "car",
        "country_id": "5",
    }


def _autoverificar() -> List[str]:
    """Comprueba los casos del criterio de aceptacion. Vacio = OK."""
    problemas: List[str] = []
    fecha = date(2026, 12, 8)

    ayer = [
        _vehiculo("1", "toyota-corolla-le-2024-caracas", "Toyota", "Corolla", "18500"),
        _vehiculo("2", "toyota-4runner-2023-caracas", "Toyota", "4Runner", "42000"),
        _vehiculo("3", "chevrolet-silverado-2020-caracas", "Chevrolet", "Silverado", "30000"),
        _vehiculo("5", "toyota-hilux-2020-caracas", "Toyota", "Hilux", "32000"),
        _vehiculo("6", "toyota-corolla-cross-2025-caracas", "Toyota", "Corolla Cross", "19500"),
    ]
    hoy = [
        _vehiculo("1", "toyota-corolla-le-2024-caracas", "Toyota", "Corolla", "18500"),
        _vehiculo("4", "toyota-corolla-glx-2025-caracas", "Toyota", "Corolla", "19000"),
        _vehiculo("3", "chevrolet-silverado-2020-caracas", "Chevrolet", "Silverado", "30000"),
        _vehiculo("6", "toyota-corolla-cross-2025-caracas", "Toyota", "Corolla Cross", "19500"),
        _vehiculo("7", "toyota-corolla-le-2024-caracas-b", "Toyota", "Corolla", "600000"),
    ]
    ventas = [{"slug": "toyota-4runner-2023-caracas", "price": "41000",
               "sold_date": "2026-12-01"}]

    p = calcular(hoy, ayer, ventas, fecha=fecha)

    # El bloque movimiento: 2 nuevos, 2 desaparecidos, 1 vendido, 1 retirado.
    if p.movimiento is None:
        problemas.append("con catalogo de ayer deberia haber movimiento")
    else:
        m = p.movimiento
        if m.nuevos != 2:
            problemas.append(f"nuevos deberia ser 2, es {m.nuevos}")
        if m.desaparecidos != 2:
            problemas.append(f"desaparecidos deberia ser 2, es {m.desaparecidos}")
        if m.desaparecidos_vendidos != 1:
            problemas.append(f"vendidos deberia ser 1, es {m.desaparecidos_vendidos}")
        if m.desaparecidos_retirados != 1:
            problemas.append(f"retirados deberia ser 1, es {m.desaparecidos_retirados}")
        if m.desaparecidos != m.desaparecidos_vendidos + m.desaparecidos_retirados:
            problemas.append("no se cumple desaparecidos = vendidos + retirados")

    # Sin catalogo de ayer el bloque completo es null, no un objeto con ceros.
    primero = calcular(hoy, None, ventas, fecha=fecha)
    if primero.movimiento is not None:
        problemas.append("sin catalogo de ayer el movimiento deberia ser null")
    if primero.bloque_movimiento() is not None:
        problemas.append("sin catalogo de ayer el bloque deberia ser null")

    # Los modelos: Corolla (2 activos, 1 nuevo, mediana 18750) y 4Runner.
    corolla = [mo for mo in p.modelos if mo.modelo == "Corolla"]
    if not corolla:
        problemas.append("falta el modelo Corolla")
    else:
        c = corolla[0]
        if c.activos != 3:
            problemas.append(f"Corolla activos deberia ser 3, es {c.activos}")
        if c.nuevos != 2:
            problemas.append(f"Corolla nuevos deberia ser 2, es {c.nuevos}")
        if c.desaparecidos != 0:
            problemas.append(f"Corolla desaparecidos deberia ser 0, es {c.desaparecidos}")
        if c.mediana_pedido_usd != 18750:
            problemas.append(f"Corolla mediana deberia ser 18750, es {c.mediana_pedido_usd}")

    runner = [mo for mo in p.modelos if mo.modelo == "4Runner"]
    if not runner:
        problemas.append("falta el modelo 4Runner")
    else:
        r = runner[0]
        if r.activos != 0:
            problemas.append(f"4Runner activos deberia ser 0, es {r.activos}")
        if r.desaparecidos != 1:
            problemas.append(f"4Runner desaparecidos deberia ser 1, es {r.desaparecidos}")
        if r.desaparecidos_vendidos != 1:
            problemas.append(f"4Runner vendidos deberia ser 1, es {r.desaparecidos_vendidos}")
        if r.mediana_pedido_usd is not None:
            problemas.append("4Runner sin vehiculos deberia dar mediana nula")

    # El orden de los modelos es el de config.py.
    esperados = [(mo.marca, mo.modelo) for mo in config.MODELOS_VIGILADOS]
    if [(mo.marca, mo.modelo) for mo in p.modelos] != esperados:
        problemas.append("el bloque modelos no sigue el orden de config.py")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    if problemas:
        print(f"FALLOS en la presencia: {len(problemas)}")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    print("PRESENCIA OK: nuevos / desaparecidos / vendidos vs retirados "
          "+ desglose por modelo vigilado")
    return 0


if __name__ == "__main__":
    sys.exit(_imprimir())
