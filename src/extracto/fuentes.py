"""
fuentes.py -- CARRO_DATA_VE

Las dos fuentes de datos del pipeline: el catalogo de vehiculos y el feed de
ventas. Esta capa NO interpreta ni transforma: devuelve lo que dio la API,
tal cual.

Por que verbatim (D-004, D-022, PLAN.md):
- El crudo se archiva sin cambios, para reprocesar el historico si las
  reglas cambian sin gastar una sola peticion nueva.
- Un vehiculo sin precio lo detecta la regla R04; un esquema roto lo
  detecta el cliente HTTP. Aqui no se corrige nada: se conserva. Los valores
  sucios de la fuente (precio 0, version vacia, ciudad "None") llegan tal
  cual al evaluador de reglas, que es quien decide.

Que expone:
- catalogo()          -> lista de vehiculos del endpoint /landing/catalog
- ventas()            -> lista de ventas del endpoint /landing/sale-prices
- respuesta_catalogo() y respuesta_ventas(): la respuesta completa, con el
  cuerpo crudo en bytes, para la capa de archivo (R2).

Una peticion por endpoint: llama una vez a respuesta_* si ademas necesitas el
cuerpo crudo, y saca los registros de ahi. Si llamas a las dos funciones de
la misma fuente, se hacen dos peticiones.

Ref: docs/ARQUITECTURA.md seccion 5 (responsabilidad de fuentes.py) y
seccion 10 (extraccion).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Final

try:  # Ejecucion normal: python -m src.main
    from src import config
    from src.extracto import cliente_api
except ImportError:  # Ejecucion directa: python src\extracto\fuentes.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src import config
    from src.extracto import cliente_api


__all__ = [
    "RUTA_CATALOGO",
    "RUTA_VENTAS",
    "URL_CATALOGO",
    "URL_VENTAS",
    "catalogo",
    "respuesta_catalogo",
    "respuesta_ventas",
    "ventas",
]


URL_CATALOGO: Final[str] = config.API_BASE_URL + config.ENDPOINT_CATALOG
URL_VENTAS: Final[str] = config.API_BASE_URL + config.ENDPOINT_SALE_PRICES

RUTA_CATALOGO: Final[tuple[str, ...]] = ("data",)
"""Donde esta la lista de vehiculos dentro de la respuesta del catalogo."""

RUTA_VENTAS: Final[tuple[str, ...]] = ("data", "sales")
"""Donde esta la lista de ventas.

Ojo: en /sale-prices hay dos listas, data.models (agregados por modelo, sin
slug ni price) y data.sales (una venta por fila). La que interesa es
sales. Ver docs/TRAMPAS-DE-DATOS.md, trampa 12.
"""


def _cliente(cliente: cliente_api.ClienteAPI | None) -> cliente_api.ClienteAPI:
    """Cliente a usar: el que le pasen o el de la configuracion."""
    if cliente is not None:
        return cliente
    return cliente_api.ClienteAPI()


def respuesta_catalogo(
    cliente: cliente_api.ClienteAPI | None = None,
) -> cliente_api.RespuestaAPI:
    """Descarga el catalogo y devuelve la respuesta completa."""
    return _cliente(cliente).obtener_json(
        URL_CATALOGO,
        campos_esperados=config.CAMPOS_ESPERADOS_CATALOGO,
        ruta_items=RUTA_CATALOGO,
    )


def respuesta_ventas(
    cliente: cliente_api.ClienteAPI | None = None,
) -> cliente_api.RespuestaAPI:
    """Descarga el feed de ventas y devuelve la respuesta completa."""
    return _cliente(cliente).obtener_json(
        URL_VENTAS,
        campos_esperados=config.CAMPOS_ESPERADOS_VENTAS,
        ruta_items=RUTA_VENTAS,
    )


def catalogo(cliente: cliente_api.ClienteAPI | None = None) -> list[dict]:
    """Vehiculos del catalogo, verbatim: los mismos objetos que dio la API."""
    return respuesta_catalogo(cliente).datos["data"]


def ventas(cliente: cliente_api.ClienteAPI | None = None) -> list[dict]:
    """Ventas del feed, verbatim: los mismos objetos que dio la API."""
    return respuesta_ventas(cliente).datos["data"]["sales"]


# ---------------------------------------------------------------------------
# Auto-verificacion: python src\extracto\fuentes.py
# ---------------------------------------------------------------------------

def _vehiculo_de_ejemplo() -> dict[str, Any]:
    """Vehiculo con los valores sucios reales de la fuente.

    Anio imposible, precio 0, version vacia y ciudad con el string "None":
    esta capa tiene que devolverlos TAL CUAL. Que los detecte la regla R03,
    R04, R08 o R14, no esta capa.
    """
    return {
        "id": 10775,
        "slug": "chevrolet-silverado-1415",
        "url": "https://conduceapp.com/listing/chevrolet-silverado-1415",
        "image": "",
        "year": "1415",
        "brand": "Chevrolet",
        "model": "Silverado",
        "version": "",
        "vehicle_type": "car",
        "city_id": None,
        "city_name": "None",
        "country_id": None,
        "price": 0,
    }


def _venta_de_ejemplo() -> dict[str, Any]:
    """Venta con las anomalias reales del feed de ventas.

    Precio de 70 dolares y 1.400.000 km: se archivan verbatim y se filtran
    al analizar, no al capturar (PLAN.md, D-022).
    """
    return {
        "slug": "2012-suzuki-v-strom-650-prhdqtb",
        "url": "https://conduceapp.com/catalogo/2012-suzuki-v-strom-650-prhdqtb",
        "year": "2012",
        "brand": "Suzuki",
        "model": "V-Strom 650",
        "version": "",
        "vehicle_type": "motorcycle",
        "mileage": 1400000,
        "price": 70,
        "sold_date": "2026-11-28",
    }


def _autoverificar() -> list[str]:
    """Comprueba las fuentes SIN RED: un transporte falso responde por URL."""
    problemas: list[str] = []

    vehiculo = _vehiculo_de_ejemplo()
    venta = _venta_de_ejemplo()

    cuerpo_catalogo = json.dumps(
        {"success": True, "data": [vehiculo]}
    ).encode("utf-8")
    cuerpo_ventas = json.dumps(
        {
            "success": True,
            "data": {
                "models": [
                    {
                        "brand": "Toyota",
                        "model": "Corolla",
                        "sales": 39,
                        "median": 23900,
                        "min": 7500,
                        "max": 44000,
                    }
                ],
                "sales": [venta],
                "summary": {
                    "first_sale": "2026-01-01",
                    "last_sale": "2026-11-28",
                    "median_overall": 9500,
                    "models_count": 1,
                    "total_sales": 1,
                },
            },
        }
    ).encode("utf-8")

    pedidos: list[str] = []

    def transporte_falso(
        url: str, timeout: float, user_agent: str
    ) -> cliente_api.RespuestaCruda:
        pedidos.append(url)
        if url == URL_CATALOGO:
            return cliente_api.RespuestaCruda(
                status=200, cabeceras={}, cuerpo=cuerpo_catalogo
            )
        if url == URL_VENTAS:
            return cliente_api.RespuestaCruda(
                status=200, cabeceras={}, cuerpo=cuerpo_ventas
            )
        raise AssertionError(f"se pidio una URL inesperada: {url}")

    cliente = cliente_api.ClienteAPI(
        cache=False,
        transportador=transporte_falso,
        dormir=lambda segundos: None,
    )

    # 1) Las URLs son las de la configuracion.
    try:
        catalogo(cliente)
        ventas(cliente)
    except cliente_api.ErrorClienteAPI as error:
        problemas.append(f"la descarga fallo: {error}")
    if URL_CATALOGO not in pedidos or URL_VENTAS not in pedidos:
        problemas.append(f"no se pidieron las URLs de config: {pedidos}")
    if URL_CATALOGO != config.API_BASE_URL + config.ENDPOINT_CATALOG:
        problemas.append("la URL del catalogo no sale de config")
    if URL_VENTAS != config.API_BASE_URL + config.ENDPOINT_SALE_PRICES:
        problemas.append("la URL de ventas no sale de config")

    # 2) El catalogo se devuelve tal cual: mismas claves, mismos valores.
    try:
        vehiculos = catalogo(cliente)
    except cliente_api.ErrorClienteAPI as error:
        problemas.append(f"el catalogo fallo: {error}")
    else:
        if len(vehiculos) != 1:
            problemas.append(f"el catalogo devolvio {len(vehiculos)} vehiculos")
        elif vehiculos[0] != vehiculo:
            problemas.append("el catalogo no devolvio el vehiculo tal cual")
        elif list(vehiculos[0].keys()) != list(vehiculo.keys()):
            problemas.append("el catalogo cambio las claves del vehiculo")
        elif vehiculos[0]["price"] != 0 or vehiculos[0]["city_name"] != "None":
            problemas.append("el catalogo limpio valores sucios de la fuente")

    # 3) Las ventas son data.sales, nunca data.models.
    try:
        lista_ventas = ventas(cliente)
    except cliente_api.ErrorClienteAPI as error:
        problemas.append(f"las ventas fallaron: {error}")
    else:
        if len(lista_ventas) != 1:
            problemas.append(f"las ventas devolvieron {len(lista_ventas)} registros")
        elif lista_ventas[0] != venta:
            problemas.append("las ventas no se devolvieron tal cual")
        elif "slug" not in lista_ventas[0]:
            problemas.append("las ventas no traen slug: parece que se leyeron los models")
        elif lista_ventas[0]["price"] != 70 or lista_ventas[0]["mileage"] != 1400000:
            problemas.append("las ventas limpieron las anomalias del feed")

    # 4) El envoltorio y el cuerpo crudo se conservan para el archivo.
    try:
        respuesta = respuesta_catalogo(cliente)
    except cliente_api.ErrorClienteAPI as error:
        problemas.append(f"la respuesta del catalogo fallo: {error}")
    else:
        if respuesta.datos.get("success") is not True:
            problemas.append("la respuesta no conserva el envoltorio success")
        if respuesta.cuerpo != cuerpo_catalogo:
            problemas.append("el cuerpo crudo no es el que envio el servidor")
        if respuesta.cuerpo != respuesta.cuerpo.strip():
            problemas.append("el cuerpo crudo fue alterado")

    # 5) Un esquema roto falla con ErrorEsquema, no con ceros.
    def transporte_roto(
        url: str, timeout: float, user_agent: str
    ) -> cliente_api.RespuestaCruda:
        return cliente_api.RespuestaCruda(
            status=200,
            cabeceras={},
            cuerpo=json.dumps({"success": True, "data": [{"slug": "x"}]}).encode("utf-8"),
        )

    cliente_roto = cliente_api.ClienteAPI(
        cache=False,
        transportador=transporte_roto,
        dormir=lambda segundos: None,
    )
    try:
        catalogo(cliente_roto)
    except cliente_api.ErrorEsquema:
        pass
    except cliente_api.ErrorClienteAPI as error:
        problemas.append(f"un esquema roto dio otra excepcion: {error}")
    else:
        problemas.append("un esquema roto no fallo")

    return problemas


def _imprimir() -> int:
    """Muestra el resumen de las fuentes y devuelve el codigo de salida."""
    print("=" * 66)
    print(" CARRO_DATA_VE -- fuentes de datos")
    print("=" * 66)
    print(f"   {'URL catalogo':<28} {URL_CATALOGO}")
    print(f"   {'URL ventas':<28} {URL_VENTAS}")
    print(f"   {'Ruta del catalogo':<28} {'.'.join(RUTA_CATALOGO)}")
    print(f"   {'Ruta de las ventas':<28} {'.'.join(RUTA_VENTAS)}")
    print(f"   {'Campos esperados catalogo':<28} {', '.join(config.CAMPOS_ESPERADOS_CATALOGO)}")
    print(f"   {'Campos esperados ventas':<28} {', '.join(config.CAMPOS_ESPERADOS_VENTAS)}")
    print(f"   {'Transformaciones':<28} ninguna (verbatim)")

    problemas = _autoverificar()
    print("")
    print("=" * 66)
    if problemas:
        print(f" FUENTES INVALIDAS -- {len(problemas)} problema(s):")
        for problema in problemas:
            print(f"   - {problema}")
        print("=" * 66)
        return 1
    print(" FUENTES OK -- devuelven la respuesta verbatim, sin transformarla")
    print("=" * 66)
    return 0


if __name__ == "__main__":
    raise SystemExit(_imprimir())
