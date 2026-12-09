"""
cliente_api.py -- CARRO_DATA_VE

Cliente HTTP de la API de ConduceApp. Es la UNICA pieza que habla con la red.

Que hace:
- GET de una URL con timeout por peticion (config.HTTP_TIMEOUT_S).
- Reintentos con backoff exponencial y jitter.
- Respeta la cabecera Retry-After cuando la API responde 429.
- Lee x-ratelimit-remaining y pausa de forma proporcional cuando baja del
  umbral (config.HTTP_UMBRAL_RATE_LIMIT).
- Cache en disco SOLO en desarrollo local (DECISIONES.md, D-026).
- Verifica el esquema minimo de la respuesta y falla con un mensaje claro en
  vez de devolver ceros.

Que NO hace:
- No transforma ni limpia los datos: el crudo se archiva tal cual
  (DECISIONES.md, D-004) y las transformaciones van en la capa Silver.
- No sabe que es un catalogo ni una venta. El llamador dice que campos
  espera y en que ruta estan.
- No escribe en disco nada que no sea la cache local.

HTTP: se usa urllib de la libreria estandar, sin dependencias externas
(D-029). El User-Agent es obligatorio: con el UA por defecto de Python
("Python-urllib/3.x") la API responde 403. Medido el 2026-12-03, dos veces.

Ref: docs/ARQUITECTURA.md seccion 10 (EXTRACCION) y seccion 5 (MAPA DE MODULOS).
"""

from __future__ import annotations

import base64
import hashlib
import json
import random
import socket
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Final, Mapping, Sequence
from urllib import error as urllib_error
from urllib import request as urllib_request

try:  # Ejecucion normal: python -m src.main
    from src import config
except ImportError:  # Ejecucion directa: python src\extracto\cliente_api.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src import config


__all__ = [
    "ClienteAPI",
    "ErrorClienteAPI",
    "ErrorEsquema",
    "ErrorHTTP",
    "ErrorRed",
    "RespuestaAPI",
    "RespuestaCruda",
]


# ---------------------------------------------------------------------------
# Constantes propias del cliente
# ---------------------------------------------------------------------------

CABECERA_REMAINING: Final[str] = "x-ratelimit-remaining"
CABECERA_LIMITE: Final[str] = "x-ratelimit-limit"
CABECERA_RETRY_AFTER: Final[str] = "retry-after"

CODIGOS_REINTENTABLES: Final[frozenset[int]] = frozenset({429, 500, 502, 503, 504})
"""Estados que se reintentan. El 404 o el 403 no: no van a mejorar."""

RETRY_AFTER_MAX_S: Final[float] = 300.0
"""Tope de la espera que el pipeline acepta por Retry-After.

Si la API pide esperar mas que esto, el cliente se corta con un error
explicito en vez de quedarse colgado hasta que el cron muera en silencio
(el riesgo que describe P-002 en docs/DECISIONES.md).
"""

JITTER: Final[float] = 0.25
"""Fraccion aleatoria que se suma al backoff, para no sincronizar reintentos."""

SUFIJO_CACHE: Final[str] = ".cache.json"

UA_POR_DEFECTO_PYTHON: Final[str] = "python-urllib"


# ---------------------------------------------------------------------------
# Errores
# ---------------------------------------------------------------------------

class ErrorClienteAPI(Exception):
    """Fallo del cliente HTTP. La corrida entera falla con este error."""


class ErrorEsquema(ErrorClienteAPI):
    """La respuesta llego pero no tiene la forma que el llamador espera."""


class ErrorHTTP(ErrorClienteAPI):
    """El servidor respondio con un estado que no se puede recuperar."""


class ErrorRed(ErrorClienteAPI):
    """Fallo de red que no se recupero tras agotar los reintentos."""


# ---------------------------------------------------------------------------
# Respuesta
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RespuestaAPI:
    """Lo que devuelve el cliente: el JSON de la API, ya parseado."""

    url: str
    status: int
    datos: Any
    cabeceras: Mapping[str, str]
    desde_cache: bool = False
    intentos: int = 0
    espera_s: float = 0.0
    remaining: int | None = None
    limite: int | None = None
    bytes_cuerpo: int = 0
    cuerpo: bytes = b""
    """Cuerpo crudo tal cual lo devolvio el servidor.

    La capa de archivo (R2) guarda ESTOS bytes, no el JSON reserializado:
    es lo unico que conserva la respuesta byte a byte.
    """

    @property
    def ok(self) -> bool:
        """True si la respuesta es utilizable."""
        return self.status == 200


@dataclass(frozen=True)
class RespuestaCruda:
    """Respuesta cruda del transporte: estado, cabeceras y cuerpo."""

    status: int
    cabeceras: dict[str, str]
    cuerpo: bytes


Transportador = Callable[[str, float, str], RespuestaCruda]
"""Firma del transporte: (url, timeout, user_agent) -> RespuestaCruda."""


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _ascii(texto: str) -> str:
    """Convierte a ASCII legible. La consola de Windows no explica tildes."""
    return texto.encode("ascii", errors="replace").decode("ascii")


def _cabeceras_planas(cabeceras: Any) -> dict[str, str]:
    """Normaliza las cabeceras a minusculas, para buscarlas sin distincion."""
    if not cabeceras:
        return {}
    try:
        elementos = cabeceras.items()
    except AttributeError:
        return {}
    return {str(clave).lower(): str(valor) for clave, valor in elementos}


def _abrir_con_urllib(url: str, timeout: float, user_agent: str) -> RespuestaCruda:
    """GET real con la libreria estandar.

    Un estado no 2xx no se lanza como excepcion: se devuelve como RespuestaCruda para
    que la logica de reintentos sea la misma para todos los casos.
    """
    peticion = urllib_request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with urllib_request.urlopen(peticion, timeout=timeout) as respuesta:
            cuerpo = respuesta.read()
            return RespuestaCruda(
                status=int(respuesta.status),
                cabeceras=_cabeceras_planas(respuesta.headers),
                cuerpo=cuerpo,
            )
    except urllib_error.HTTPError as error:
        cuerpo = b""
        try:
            cuerpo = error.read()
        except Exception:  # pragma: no cover - depende del servidor
            cuerpo = b""
        return RespuestaCruda(
            status=int(error.code),
            cabeceras=_cabeceras_planas(error.headers),
            cuerpo=cuerpo,
        )


# ---------------------------------------------------------------------------
# El cliente
# ---------------------------------------------------------------------------

class ClienteAPI:
    """Cliente HTTP con rate-limit, reintentos, cache local y control de esquema.

    Las dependencias externas son inyectables (transporte, reloj, espera) para
    que las pruebas corran SIN RED y sin dormir de verdad.
    """

    def __init__(
        self,
        *,
        timeout: float | None = None,
        reintentos: int | None = None,
        umbral_rate_limit: int | None = None,
        user_agent: str | None = None,
        cache: bool | None = None,
        directorio_cache: str | Path | None = None,
        transportador: Transportador | None = None,
        dormir: Callable[[float], None] | None = None,
        ahora: Callable[[], datetime] | None = None,
    ) -> None:
        self.timeout = float(config.HTTP_TIMEOUT_S if timeout is None else timeout)
        self.reintentos = int(config.HTTP_REINTENTOS if reintentos is None else reintentos)
        self.umbral_rate_limit = int(
            config.HTTP_UMBRAL_RATE_LIMIT if umbral_rate_limit is None else umbral_rate_limit
        )
        self.user_agent = config.HTTP_USER_AGENT if user_agent is None else user_agent
        self.cache = bool(config.cache_habilitada() if cache is None else cache)
        self.directorio_cache = Path(
            directorio_cache if directorio_cache is not None else config.DIR_CACHE
        )

        self._transportador: Transportador = transportador or self._abrir_por_defecto
        self._dormir: Callable[[float], None] = dormir or time.sleep
        self._ahora: Callable[[datetime] and Any] = ahora or (lambda: datetime.now(timezone.utc))

        self._remaining: int | None = None
        self._limite: int | None = None
        self.peticiones: int = 0
        self.espera_total_s: float = 0.0

    # -- Transporte ---------------------------------------------------------

    def _abrir_por_defecto(self, url: str, timeout: float, user_agent: str) -> RespuestaCruda:
        return _abrir_con_urllib(url, timeout, user_agent)

    # -- API publica --------------------------------------------------------

    def obtener_json(
        self,
        url: str,
        *,
        campos_esperados: Sequence[str] = (),
        ruta_items: Sequence[str] = ("data",),
        ttl_horas: float | None = None,
    ) -> RespuestaAPI:
        """Descarga una URL y devuelve su JSON verificado.

        Args:
            url: URL completa a pedir.
            campos_esperados: claves que el PRIMER registro debe traer. Si
                faltan, la respuesta se considera con otra forma y falla.
            ruta_items: camino de claves hasta la lista de registros. Por
                defecto ("data",). Para las ventas es ("data", "sales").
            ttl_horas: vida de la cache. Por defecto la de listados.

        Raises:
            ErrorEsquema: la respuesta no tiene la forma esperada.
            ErrorHTTP: estado no recuperable (por ejemplo 403 o 404).
            ErrorRed: fallo de red agotados los reintentos.
        """
        if self.cache:
            desde_cache = self._leer_cache(url, ttl_horas)
            if desde_cache is not None:
                return desde_cache

        crudo, intentos, espera = self._descargar(url)
        datos = self._parsear(crudo.cuerpo, url)

        problemas = self.verificar_esquema(datos, campos_esperados, ruta_items)
        if problemas:
            raise ErrorEsquema(
                f"la respuesta de {url} no cuadra con lo esperado: "
                + "; ".join(problemas)
            )

        if self.cache:
            self._guardar_cache(url, crudo.cuerpo, crudo.cabeceras)

        return RespuestaAPI(
            url=url,
            status=crudo.status,
            datos=datos,
            cabeceras=crudo.cabeceras,
            desde_cache=False,
            intentos=intentos,
            espera_s=espera,
            remaining=self._remaining,
            limite=self._limite,
            bytes_cuerpo=len(crudo.cuerpo),
            cuerpo=crudo.cuerpo,
        )

    def verificar_esquema(
        self,
        datos: Any,
        campos_esperados: Sequence[str] = (),
        ruta_items: Sequence[str] = ("data",),
    ) -> list[str]:
        """Comprueba la forma minima de la respuesta.

        Devuelve la lista de problemas (vacia si todo cuadra). No lanza
        excepciones: el llamador decide que hacer con la lista.
        """
        problemas: list[str] = []

        if not isinstance(datos, dict):
            return [f"la respuesta no es un objeto JSON sino {type(datos).__name__}"]

        if "success" in datos and datos["success"] is not True:
            problemas.append(f"la API responde success={datos['success']!r}")

        actual: Any = datos
        for clave in ruta_items:
            if not isinstance(actual, dict) or clave not in actual:
                problemas.append(
                    f"falta la clave '{'.'.join(ruta_items)}' en la respuesta"
                )
                return problemas
            actual = actual[clave]

        if not isinstance(actual, list):
            problemas.append(
                f"'{'.'.join(ruta_items)}' deberia ser una lista y es "
                f"{type(actual).__name__}"
            )
            return problemas

        if not actual:
            problemas.append(f"'{'.'.join(ruta_items)}' llego vacia")
            return problemas

        if campos_esperados:
            primero = actual[0]
            if not isinstance(primero, dict):
                problemas.append(
                    f"el primer elemento de '{'.'.join(ruta_items)}' no es un objeto"
                )
            else:
                faltan = [campo for campo in campos_esperados if campo not in primero]
                if faltan:
                    problemas.append(
                        "al primer elemento le faltan las claves: "
                        + ", ".join(faltan)
                    )

        return problemas

    # -- Descarga, reintentos y rate limit ----------------------------------

    def _descargar(self, url: str) -> tuple[RespuestaCruda, int, float]:
        """GET con reintentos. Devuelve (crudo, intentos, espera_total)."""
        self._pausar_por_rate_limit()

        total_intentos = self.reintentos + 1
        espera_total = 0.0
        ultimo_estado: int | None = None
        ultimo_motivo = ""
        cabeceras: Mapping[str, str] = {}

        for intento in range(1, total_intentos + 1):
            try:
                crudo = self._transportador(url, self.timeout, self.user_agent)
            except (urllib_error.URLError, socket.timeout, TimeoutError, OSError) as error:
                ultimo_estado = None
                ultimo_motivo = f"{type(error).__name__}: {error}"
            else:
                self.peticiones += 1
                cabeceras = crudo.cabeceras
                if crudo.status == 200:
                    self._leer_rate_limit(crudo.cabeceras)
                    return crudo, intento, espera_total

                ultimo_estado = crudo.status
                ultimo_motivo = self._motivo(crudo)

                if crudo.status not in CODIGOS_REINTENTABLES:
                    raise ErrorHTTP(self._mensaje_http(url, crudo))

            if intento == total_intentos:
                break

            espera = self._espera_para_reintento(cabeceras, intento)
            espera_total += espera
            self._dormir(espera)

        if ultimo_estado is None:
            raise ErrorRed(
                f"no se pudo obtener {url} tras {total_intentos} intentos: "
                f"{ultimo_motivo}"
            )
        raise ErrorHTTP(
            f"no se pudo obtener {url} tras {total_intentos} intentos: "
            f"HTTP {ultimo_estado} ({ultimo_motivo})"
        )

    def _espera_para_reintento(self, cabeceras: Mapping[str, str], intento: int) -> float:
        """Espera antes del siguiente intento: Retry-After o backoff con jitter."""
        retry_after = self._leer_retry_after(cabeceras)
        if retry_after is not None:
            if retry_after > RETRY_AFTER_MAX_S:
                raise ErrorClienteAPI(
                    f"la API pide esperar {retry_after:.0f}s (Retry-After) y el pipeline "
                    f"acepta hasta {RETRY_AFTER_MAX_S:.0f}s; se corta la corrida en vez "
                    "de dejar el cron colgado"
                )
            return retry_after

        nominal = min(
            config.HTTP_BACKOFF_BASE_S * (2 ** (intento - 1)),
            config.HTTP_BACKOFF_MAX_S,
        )
        return nominal + random.uniform(0, nominal * JITTER)

    def _leer_retry_after(self, cabeceras: Mapping[str, str]) -> float | None:
        """Segundos que pide la API, o None si no viene la cabecera."""
        valor = cabeceras.get(CABECERA_RETRY_AFTER)
        if valor is None:
            return None
        texto = str(valor).strip()
        if texto.isdigit():
            return float(texto)
        try:
            fecha = parsedate_to_datetime(texto)
        except (TypeError, ValueError):
            return None
        if fecha is None:
            return None
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)
        return max(0.0, (fecha - self._ahora()).total_seconds())

    def _leer_rate_limit(self, cabeceras: Mapping[str, str]) -> None:
        """Guarda el estado del limite de tasa de la ultima respuesta."""
        restante = cabeceras.get(CABECERA_REMAINING)
        limite = cabeceras.get(CABECERA_LIMITE)
        self._remaining = int(restante) if restante and restante.isdigit() else None
        self._limite = int(limite) if limite and limite.isdigit() else None

    def _pausar_por_rate_limit(self) -> float:
        """Pausa proporcional si el limite de tasa quedo bajo el umbral.

        Espera = HTTP_BACKOFF_BASE_S por cada unidad que falta para llegar al
        umbral, con tope en HTTP_BACKOFF_MAX_S. Con umbral 20 y remaining 0
        son 40 s; con remaining 19, son 2 s.
        """
        if self._remaining is None or self._remaining >= self.umbral_rate_limit:
            return 0.0
        faltan = self.umbral_rate_limit - self._remaining
        espera = min(
            config.HTTP_BACKOFF_BASE_S * faltan,
            config.HTTP_BACKOFF_MAX_S,
        )
        self._dormir(espera)
        self.espera_total_s += espera
        return espera

    def _motivo(self, crudo: RespuestaCruda) -> str:
        """Razon corta del fallo, legible en la consola de Windows."""
        if crudo.cuerpo:
            texto = crudo.cuerpo.decode("utf-8", errors="replace").strip()
            if texto:
                return _ascii(texto[:200])
        return "sin cuerpo en la respuesta"

    def _mensaje_http(self, url: str, crudo: RespuestaCruda) -> str:
        """Mensaje de error con la pista que corresponde a cada estado."""
        mensaje = f"HTTP {crudo.status} en {url}: {self._motivo(crudo)}"
        if crudo.status == 403:
            mensaje += (
                " | 403 tambien aparece cuando la API rechaza el User-Agent: "
                "este cliente siempre envia config.HTTP_USER_AGENT"
            )
        elif crudo.status == 404:
            mensaje += " | la URL no existe en la API"
        elif crudo.status == 429:
            mensaje += " | se agoto el limite de peticiones de la API"
        return mensaje

    # -- JSON y cache -------------------------------------------------------

    def _parsear(self, cuerpo: bytes, url: str) -> Any:
        """Convierte el cuerpo en JSON, o explica por que no se pudo."""
        try:
            return json.loads(cuerpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ErrorEsquema(
                f"la respuesta de {url} no es JSON valido: {error}"
            ) from error

    def _ruta_cache(self, url: str) -> Path:
        """Ruta del archivo de cache de una URL."""
        huella = hashlib.sha256(url.encode("utf-8")).hexdigest()[:20]
        return self.directorio_cache / f"{huella}{SUFIJO_CACHE}"

    def _leer_cache(self, url: str, ttl_horas: float | None) -> RespuestaAPI | None:
        """Devuelve la respuesta cacheada si sigue vigente, o None.

        El cuerpo se guarda en base64 para que los bytes sean EXACTAMENTE los
        que envio el servidor (D-030: el crudo se archiva byte a byte). Una
        decodificacion con errors="replace" deformaria el crudo en cuanto la
        respuesta no sea UTF-8 valido, y el SHA-256 guardado en la tabla
        `corridas` dejaria de ser el ancla de integridad.

        Ademas se guardan las cabeceras de limite de tasa y se restauran al
        servir la cache: sin eso, la pausa proporcional de la peticion
        siguiente (_pausar_por_rate_limit) se decidiria con un dato obsoleto.
        """
        if not self.cache:
            return None
        ruta = self._ruta_cache(url)
        if not ruta.exists():
            return None
        try:
            registro = json.loads(ruta.read_text(encoding="utf-8"))
            fecha = datetime.fromisoformat(registro["fecha_utc"])
            cuerpo = base64.b64decode(registro["cuerpo_b64"].encode("ascii"))
            cabeceras = {
                str(clave).lower(): str(valor)
                for clave, valor in (registro.get("cabeceras") or {}).items()
            }
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            return None

        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)
        horas = config.HORAS_CACHE_LISTADOS if ttl_horas is None else ttl_horas
        if self._ahora() - fecha > timedelta(hours=horas):
            return None

        restante = cabeceras.get(CABECERA_REMAINING)
        limite = cabeceras.get(CABECERA_LIMITE)
        if restante and restante.isdigit():
            self._remaining = int(restante)
        if limite and limite.isdigit():
            self._limite = int(limite)

        try:
            datos = self._parsear(cuerpo, url)
        except ErrorEsquema:
            # Una cache corrupta no puede tumbar la corrida: se ignora.
            return None

        return RespuestaAPI(
            url=url,
            status=200,
            datos=datos,
            cabeceras=cabeceras,
            desde_cache=True,
            intentos=0,
            espera_s=0.0,
            remaining=self._remaining,
            limite=self._limite,
            bytes_cuerpo=len(cuerpo),
            cuerpo=cuerpo,
        )

    def _guardar_cache(self, url: str, cuerpo: bytes,
                       cabeceras: Mapping[str, str]) -> None:
        """Guarda el cuerpo crudo en la cache local (solo en desarrollo).

        Los bytes van en base64: se guardan EXACTOS, sin pasar por una
        decodificacion con replaces que deformaria el crudo (D-030).
        """
        if not self.cache:
            return
        registro = {
            "url": url,
            "fecha_utc": self._ahora().isoformat(),
            "cuerpo_b64": base64.b64encode(cuerpo).decode("ascii"),
            "cabeceras": {
                clave: valor
                for clave, valor in cabeceras.items()
                if clave in (CABECERA_REMAINING, CABECERA_LIMITE)
            },
        }
        ruta = self._ruta_cache(url)
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(json.dumps(registro, ensure_ascii=False), encoding="utf-8")
        except OSError:
            # La cache es una comodidad: si no se puede guardar, se sigue.
            pass


# ---------------------------------------------------------------------------
# Auto-verificacion: python src\extracto\cliente_api.py
# ---------------------------------------------------------------------------

def _cuerpo_de_ejemplo(registros: int = 2) -> bytes:
    """Cuerpo JSON de ejemplo, con los campos que espera la API."""
    datos = [
        {
            "id": 1,
            "slug": f"ejemplo-{indice}",
            "price": 10000 + indice,
            "year": "2020",
            "brand": "Toyota",
            "model": "Corolla",
            "vehicle_type": "car",
        }
        for indice in range(registros)
    ]
    return json.dumps({"success": True, "data": datos}).encode("utf-8")


def _autoverificar() -> list[str]:
    """Comprueba el cliente SIN RED y SIN dormir de verdad.

    Devuelve la lista de problemas (vacia si todo esta bien).
    """
    problemas: list[str] = []

    # 1) El User-Agent propio es obligatorio: con el de Python la API da 403.
    if not config.HTTP_USER_AGENT.strip():
        problemas.append("HTTP_USER_AGENT esta vacio")
    if config.HTTP_USER_AGENT.lower().startswith(UA_POR_DEFECTO_PYTHON):
        problemas.append(
            "HTTP_USER_AGENT parece el UA por defecto de Python: la API responde 403"
        )

    # 2) Un transporte falso, sin red, que devuelve lo que se le pida.
    guion: list[RespuestaCruda] = []
    esperas: list[float] = []

    def transporte_guion(url: str, timeout: float, user_agent: str) -> RespuestaCruda:
        if not guion:
            raise urllib_error.URLError("guion vacio")
        return guion.pop(0)

    def dormir_falso(segundos: float) -> None:
        esperas.append(segundos)

    def cliente_guion(cache: bool = False) -> ClienteAPI:
        return ClienteAPI(
            cache=cache,
            transportador=transporte_guion,
            dormir=dormir_falso,
            ahora=lambda: datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
        )

    campos = ("slug", "price", "year")

    # 3) Una respuesta buena se acepta y devuelve los datos tal cual.
    guion.clear()
    guion.append(RespuestaCruda(200, {CABECERA_REMAINING: "199", CABECERA_LIMITE: "200"}, _cuerpo_de_ejemplo()))
    cliente = cliente_guion()
    try:
        respuesta = cliente.obtener_json("https://ejemplo.test/catalogo", campos_esperados=campos)
    except ErrorClienteAPI as error:
        problemas.append(f"una respuesta valida fue rechazada: {error}")
    else:
        if respuesta.status != 200:
            problemas.append(f"la respuesta valida devolvio status {respuesta.status}")
        if respuesta.datos.get("success") is not True:
            problemas.append("la respuesta valida no trae success=True")
        if respuesta.remaining != 199 or respuesta.limite != 200:
            problemas.append("no se leyeron las cabeceras de rate limit")
        if respuesta.intentos != 1:
            problemas.append(f"una respuesta valida consumio {respuesta.intentos} intentos")

    # 4) Un 429 con Retry-After se respeta al segundo.
    guion.clear()
    esperas.clear()
    guion.append(RespuestaCruda(429, {CABECERA_RETRY_AFTER: "7"}, b""))
    guion.append(RespuestaCruda(200, {CABECERA_REMAINING: "198"}, _cuerpo_de_ejemplo()))
    cliente = cliente_guion()
    try:
        cliente.obtener_json("https://ejemplo.test/ventas", campos_esperados=campos)
    except ErrorClienteAPI as error:
        problemas.append(f"el 429 con Retry-After no se recupero: {error}")
    else:
        if esperas != [7.0]:
            problemas.append(f"con Retry-After: 7 se esperaron esperas {esperas}")

    # 5) Un 429 sin Retry-After dispara el backoff: 2s, 4s, 8s con jitter.
    guion.clear()
    esperas.clear()
    guion.append(RespuestaCruda(429, {}, b""))
    guion.append(RespuestaCruda(503, {}, b""))
    guion.append(RespuestaCruda(200, {}, _cuerpo_de_ejemplo()))
    cliente = cliente_guion()
    try:
        cliente.obtener_json("https://ejemplo.test/ventas", campos_esperados=campos)
    except ErrorClienteAPI as error:
        problemas.append(f"el backoff no se recupero: {error}")
    else:
        if len(esperas) != 2:
            problemas.append(f"se esperaban 2 esperas y hubo {len(esperas)}")
        else:
            if not (2.0 <= esperas[0] <= 2.0 * (1 + JITTER)):
                problemas.append(f"la primera espera del backoff fue {esperas[0]}, se esperaba ~2s")
            if not (4.0 <= esperas[1] <= 4.0 * (1 + JITTER)):
                problemas.append(f"la segunda espera del backoff fue {esperas[1]}, se esperaba ~4s")

    # 6) Un 404 no se reintenta: falla de una.
    guion.clear()
    esperas.clear()
    guion.append(RespuestaCruda(404, {}, b"no existe"))
    cliente = cliente_guion()
    try:
        cliente.obtener_json("https://ejemplo.test/no-existe", campos_esperados=campos)
    except ErrorHTTP:
        if esperas:
            problemas.append("un 404 no debe esperar antes de fallar")
    except ErrorClienteAPI as error:
        problemas.append(f"un 404 fallo con una excepcion inesperada: {error}")
    else:
        problemas.append("un 404 no fallo")

    # 7) Un 5xx que no se recupera agota los reintentos y lo dice claro.
    guion.clear()
    esperas.clear()
    for _ in range(4):
        guion.append(RespuestaCruda(503, {}, b""))
    cliente = cliente_guion()
    try:
        cliente.obtener_json("https://ejemplo.test/caido", campos_esperados=campos)
    except ErrorHTTP as error:
        if "503" not in str(error):
            problemas.append(f"el error de 503 no menciona el estado: {error}")
        if len(esperas) != 3:
            problemas.append(f"un 503 agotado esperaria 3 veces y espero {len(esperas)}")
    except ErrorClienteAPI as error:
        problemas.append(f"un 503 agotado fallo con una excepcion inesperada: {error}")
    else:
        problemas.append("un 503 agotado no fallo")

    # 8) Un fallo de red agotado da ErrorRed.
    guion.clear()
    cliente = cliente_guion()
    try:
        cliente.obtener_json("https://ejemplo.test/sin-red", campos_esperados=campos)
    except ErrorRed:
        pass
    except ErrorClienteAPI as error:
        problemas.append(f"un fallo de red dio una excepcion inesperada: {error}")
    else:
        problemas.append("un fallo de red no fallo")

    # 9) Un esquema que no cuadra falla con mensaje claro.
    cliente = cliente_guion()
    casos_esquema: list[tuple[Any, str]] = [
        ({"success": True}, "falta la clave 'data'"),
        ({"success": False, "data": []}, "success=False"),
        ({"success": True, "data": {"no": "es lista"}}, "deberia ser una lista"),
        ({"success": True, "data": []}, "llego vacia"),
        ({"success": True, "data": [{"slug": "x"}]}, "le faltan las claves"),
    ]
    for datos, texto_esperado in casos_esquema:
        problemas_esquema = cliente.verificar_esquema(datos, campos, ("data",))
        if not problemas_esquema:
            problemas.append(f"el verificador no detecto: {texto_esperado}")
        elif texto_esperado not in problemas_esquema[0]:
            problemas.append(
                f"el verificador dijo '{problemas_esquema[0]}' y se esperaba "
                f"algo con '{texto_esperado}'"
            )

    # 10) La ruta anidada ("data", "sales") se recorre bien y se detecta mal.
    cliente = cliente_guion()
    venta = {
        "success": True,
        "data": {"sales": [{"slug": "x", "price": 1, "sold_date": "2026-01-01"}]},
    }
    if cliente.verificar_esquema(venta, ("slug", "price", "sold_date"), ("data", "sales")):
        problemas.append("la ruta anidada ('data','sales') dio un falso positivo")
    if not cliente.verificar_esquema(venta, ("slug",), ("data", "modelos")):
        problemas.append("la ruta anidada incorrecta no dio error")

    # 11) La cache sirve la segunda vez sin tocar la red.
    with tempfile.TemporaryDirectory() as temporal:
        guion.clear()
        guion.append(RespuestaCruda(200, {CABECERA_REMAINING: "199"}, _cuerpo_de_ejemplo()))
        cliente = ClienteAPI(
            cache=True,
            directorio_cache=temporal,
            transportador=transporte_guion,
            dormir=dormir_falso,
            ahora=lambda: datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
        )
        try:
            cliente.obtener_json("https://ejemplo.test/cache", campos_esperados=campos)
        except ErrorClienteAPI as error:
            problemas.append(f"la primera llamada con cache fallo: {error}")
        else:
            # El transporte ya no tiene guion: si el cliente lo pidiera, fallaria.
            try:
                repetida = cliente.obtener_json("https://ejemplo.test/cache", campos_esperados=campos)
            except ErrorClienteAPI as error:
                problemas.append(f"la cache no sirvio la segunda vez: {error}")
            else:
                if not repetida.desde_cache:
                    problemas.append("la segunda llamada no vino de la cache")
                if repetida.intentos != 0:
                    problemas.append("una llamada servida por la cache no debe gastar intentos")

    # 12) Con el limite de tasa bajo el umbral, la siguiente peticion espera.
    guion.clear()
    esperas.clear()
    guion.append(RespuestaCruda(200, {CABECERA_REMAINING: "5", CABECERA_LIMITE: "200"}, _cuerpo_de_ejemplo()))
    guion.append(RespuestaCruda(200, {CABECERA_REMAINING: "4"}, _cuerpo_de_ejemplo()))
    cliente = cliente_guion()
    try:
        cliente.obtener_json("https://ejemplo.test/uno", campos_esperados=campos)
        cliente.obtener_json("https://ejemplo.test/dos", campos_esperados=campos)
    except ErrorClienteAPI as error:
        problemas.append(f"la pausa por rate limit fallo: {error}")
    else:
        esperada = config.HTTP_BACKOFF_BASE_S * (config.HTTP_UMBRAL_RATE_LIMIT - 5)
        if not esperas or abs(esperas[0] - esperada) > 0.001:
            problemas.append(
                f"con remaining=5 se esperaba una espera de {esperada}s y hubo {esperas}"
            )

    return problemas


def _imprimir() -> int:
    """Muestra el resumen del cliente y devuelve el codigo de salida."""
    print("=" * 66)
    print(" CARRO_DATA_VE -- cliente HTTP")
    print("=" * 66)
    print(f"   {'Timeout (s)':<28} {config.HTTP_TIMEOUT_S}")
    print(f"   {'Reintentos':<28} {config.HTTP_REINTENTOS}")
    print(f"   {'Backoff base (s)':<28} {config.HTTP_BACKOFF_BASE_S}")
    print(f"   {'Backoff max (s)':<28} {config.HTTP_BACKOFF_MAX_S}")
    print(f"   {'Umbral rate limit':<28} {config.HTTP_UMBRAL_RATE_LIMIT}")
    print(f"   {'User-Agent':<28} {config.HTTP_USER_AGENT}")
    print(f"   {'Cache habilitada':<28} {config.cache_habilitada()}")
    print(f"   {'Carpeta de cache':<28} {config.DIR_CACHE}")
    print(f"   {'Retry-After max (s)':<28} {RETRY_AFTER_MAX_S:.0f}")
    print(f"   {'Codigos reintentables':<28} {sorted(CODIGOS_REINTENTABLES)}")

    problemas = _autoverificar()
    print("")
    print("=" * 66)
    if problemas:
        print(f" CLIENTE API INVALIDO -- {len(problemas)} problema(s):")
        for problema in problemas:
            print(f"   - {problema}")
        print("=" * 66)
        return 1
    print(" CLIENTE API OK -- funciona sin red y sin esperar de verdad")
    print("=" * 66)
    return 0


def _vivo() -> int:
    """Prueba real contra la API. Gasta una peticion por endpoint."""
    cliente = ClienteAPI(cache=False)
    casos = (
        ("catalogo", config.API_BASE_URL + config.ENDPOINT_CATALOG,
         config.CAMPOS_ESPERADOS_CATALOGO, ("data",)),
        ("ventas", config.API_BASE_URL + config.ENDPOINT_SALE_PRICES,
         config.CAMPOS_ESPERADOS_VENTAS, ("data", "sales")),
    )
    for nombre, url, campos, ruta in casos:
        try:
            respuesta = cliente.obtener_json(url, campos_esperados=campos, ruta_items=ruta)
        except ErrorClienteAPI as error:
            print(f" {nombre}: FALLO -- {error}")
            return 1
        registros = respuesta.datos
        for clave in ruta:
            registros = registros[clave]
        print(
            f" {nombre}: HTTP {respuesta.status} | {len(registros)} registros | "
            f"{respuesta.bytes_cuerpo} bytes | remaining={respuesta.remaining} | "
            f"intentos={respuesta.intentos} | espera={respuesta.espera_s:.1f}s"
        )
    return 0


if __name__ == "__main__":
    if "--vivo" in sys.argv:
        raise SystemExit(_vivo())
    raise SystemExit(_imprimir())
