# -*- coding: utf-8 -*-
"""Cliente de Cloudflare R2 - CARRO_DATA_VE.

Pieza 10 de la Fase 2. Sube el crudo inmutable de las dos fuentes al bucket
privado y publica los tres JSON en el bucket publico.

QUE HACE ESTE MODULO
--------------------
  1. Sube el CRUDO INMUTABLE de las dos fuentes al bucket privado
     `conduce-raw`, con la clave `raw/<origen>/YYYY-MM-DD.json`, donde la
     fecha es la FECHA DE REPORTE en VET (no la de descarga).
  2. Calcula el SHA-256 de cada crudo subido y lo devuelve (guardarlo en
     D1 es de la pieza 11).
  3. Publica los tres JSON (`latest.json`, `history.json`, `health.json`)
     en el bucket publico `conduce-publico`, con la clave `publico/*.json`.

El contenido de los tres JSON no se arma aqui: eso es de la pieza 12
(`src/publicacion/reporte.py`). Este modulo RECIBE dicts ya armados y los
sube: es transporte mas hash.

QUE NO HACE, Y POR QUE
----------------------
  - No lee de D1 ni escribe en D1: eso es de la pieza 11.
  - No arma `latest.json` / `history.json` / `health.json`: pieza 12.
  - No llama a la API de ConduceApp: pieza 3.
  - No lee el `.env`: lo carga `src/entorno.py` al importar `config`. Aqui
    las credenciales se leen de `os.environ` (o del `environ` que se pase).
  - No borra ni renombra nada en los buckets: sube y nada mas.
  - No reescribe el crudo: sube los BYTES EXACTOS que dio la API (D-004).

REGLAS DE NEGOCIO QUE APLICA
----------------------------
  - El crudo se archiva VERBATIM (D-004): se suben los `bytes` tal cual,
    nunca un dict re-serializado. El SHA-256 se calcula sobre esos bytes.
  - La fecha de la clave es la de REPORTE en VET, no la de descarga.
  - Reejecutar el mismo dia vuelve a subir el mismo contenido: el PUT es
    idempotente. Si el contenido cambia, cambia el SHA-256 y eso NO es un
    error: es la senal de que la fuente cambio (ARQUITECTURA.md 8.1). Por
    eso no se usan cabeceras condicionales.
  - Solo dos nombres de archivo publicos: los tres de `config.NOMBRE_ARCHIVOS`.
    Cualquier otro es un error: en `conduce-publico` solo viven esos tres.
  - Los tres JSON se serializan y se validan ANTES de subir nada (R7). Si
    uno falla, no se sube ninguno. Luego suben en orden fijo: latest,
    history, health (health al final: dice si la corrida fue buena o mala).
  - La firma es AWS Signature V4, region "auto" y servicio "s3", con
    `urllib` de la libreria estandar e `hmac` (D-029). Sin boto3.
  - Cualquier 2xx es exito; un 4xx/5xx es error y el mensaje dice el estado
    y la clave, nunca el secreto.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

try:  # Ejecucion normal: python -m src.main
    from src import config
except ImportError:  # Ejecucion directa: python src\almacenamiento\r2.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src import config


__all__ = [
    "ClienteR2",
    "ErrorClave",
    "ErrorCredenciales",
    "ErrorHTTP",
    "ErrorR2",
    "ErrorRed",
    "RespuestaR2",
    "ResultadoLectura",
    "ResultadoSubida",
    "clave_crudo",
    "clave_publica",
    "cliente_desde_entorno",
    "firmar_peticion",
    "serializar_json",
    "sha256_bytes",
]

# Origenes validos para el crudo, y el orden fijo de publicacion (R7).
ORIGENES_CRUDO: Tuple[str, ...] = ("catalogo", "ventas")
ORDEN_PUBLICACION: Tuple[str, ...] = (
    config.NOMBRE_ARCHIVO_LATEST,
    config.NOMBRE_ARCHIVO_HISTORY,
    config.NOMBRE_ARCHIVO_HEALTH,
)

REGION_POR_DEFECTO: str = "auto"
SERVICIO_POR_DEFECTO: str = "s3"
ALGORITMO: str = "AWS4-HMAC-SHA256"
TIPO_CONTENIDO_JSON: str = "application/json"

Transportador = Callable[[str, str, Mapping[str, str], bytes], "RespuestaR2"]
"""Firma del transporte: (metodo, url, cabeceras_finales, cuerpo) -> RespuestaR2."""


# ---------------------------------------------------------------------------
# Errores
# ---------------------------------------------------------------------------

class ErrorR2(Exception):
    """Fallo del cliente de R2. La corrida entera falla con este error."""


class ErrorCredenciales(ErrorR2):
    """Falta alguna variable de entorno de credenciales (nunca dice su valor)."""


class ErrorHTTP(ErrorR2):
    """El servidor respondio con un estado que no es 2xx."""


class ErrorRed(ErrorR2):
    """Fallo de red al hablar con R2."""


class ErrorClave(ErrorR2, ValueError):
    """Clave u origen invalido: es un error de programacion.

    Hereda de `ErrorR2` (para que el orquestador lo capture como cualquier
    fallo de R2) y tambien de `ValueError` (porque el dato que falla es un
    valor, no una condicion de red).
    """


# ---------------------------------------------------------------------------
# Respuestas
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RespuestaR2:
    """Lo que devuelve el transporte: estado, cabeceras y cuerpo."""

    status: int
    cabeceras: Mapping[str, str]
    cuerpo: bytes


@dataclass(frozen=True)
class ResultadoSubida:
    """Resultado de subir un objeto a R2."""

    clave: str
    bucket: str
    bytes_subidos: int
    sha256: str
    etag: Optional[str]
    status: int


@dataclass(frozen=True)
class ResultadoLectura:
    """Resultado de leer un objeto de R2 (D-053)."""

    clave: str
    bucket: str
    contenido: bytes
    sha256: str
    status: int


# ---------------------------------------------------------------------------
# Funciones puras (testeables sin red y sin credenciales)
# ---------------------------------------------------------------------------

def sha256_bytes(datos: bytes) -> str:
    """SHA-256 en hexadecimal minusculas de los bytes exactos."""
    return hashlib.sha256(datos).hexdigest()


def serializar_json(datos: Any) -> bytes:
    """Serializa un JSON de forma determinista, byte a byte (R6).

    Sin BOM, sin salto de linea final y sin espacios sobrantes. `allow_nan=False`
    impide que un NaN se publique como `NaN`, que no es JSON valido.
    """
    return json.dumps(
        datos,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=False,
    ).encode("utf-8")


def clave_crudo(origen: str, fecha: date, id_corrida: str) -> str:
    """Clave del crudo inmutable: `raw/<origen>/<AAAA-MM-DD>/<corrida>.json` (R1, D-052).

    El id de corrida va en la clave para que dos corridas del mismo dia no se
    pisen: el crudo de cada corrida es un objeto distinto e inmutable (D-052).
    """
    if origen not in ORIGENES_CRUDO:
        raise ErrorClave(
            "origen invalido: " + repr(origen) + "; validos: "
            + ", ".join(ORIGENES_CRUDO)
        )
    if not str(id_corrida).strip():
        raise ErrorClave("el id de corrida no puede ir vacio")
    return (
        config.R2_PREFIJO_CRUDO + origen + "/" + fecha.isoformat()
        + "/" + str(id_corrida).strip() + ".json"
    )


def clave_publica(nombre: str) -> str:
    """Clave publica: `publico/<nombre>.json` (R2)."""
    if nombre not in config.NOMBRE_ARCHIVOS.values():
        raise ErrorClave(
            "nombre publico invalido: " + repr(nombre) + "; validos: "
            + ", ".join(config.NOMBRE_ARCHIVOS.values())
        )
    return config.R2_PREFIJO_PUBLICO + nombre


# ---------------------------------------------------------------------------
# AWS Signature V4
# ---------------------------------------------------------------------------

def _limpiar_valor(valor: Any) -> str:
    """Recorta y colapsa los espacios de un valor de cabecera."""
    return " ".join(str(valor).split())


def _host_de_url(url: str) -> str:
    """Host de la URL: minusculas y sin puerto (precaucion 1 de la pieza)."""
    partes = urllib.parse.urlsplit(url)
    if partes.hostname:
        return partes.hostname.lower()
    return partes.netloc.lower()


def _querystring_canonica(query: str) -> str:
    """Query string canonica: pares codificados y ordenados. Vacia si no hay."""
    if not query:
        return ""
    pares: List[Tuple[str, str]] = []
    for trozo in query.split("&"):
        if not trozo:
            continue
        nombre, _, valor = trozo.partition("=")
        nombre = urllib.parse.unquote_plus(nombre)
        valor = urllib.parse.unquote_plus(valor)
        pares.append((
            urllib.parse.quote(nombre, safe="-_.~"),
            urllib.parse.quote(valor, safe="-_.~"),
        ))
    pares.sort()
    return "&".join(nombre + "=" + valor for nombre, valor in pares)


def _clave_firma(secreto: str, fecha_ymd: str, region: str, servicio: str) -> bytes:
    """Clave de firma derivada: kDate -> kRegion -> kService -> kSigning."""
    k = hmac.new(("AWS4" + secreto).encode("utf-8"),
                 fecha_ymd.encode("utf-8"), hashlib.sha256).digest()
    k = hmac.new(k, region.encode("utf-8"), hashlib.sha256).digest()
    k = hmac.new(k, servicio.encode("utf-8"), hashlib.sha256).digest()
    return hmac.new(k, b"aws4_request", hashlib.sha256).digest()


def firmar_peticion(
    metodo: str,
    url: str,
    cabeceras: Mapping[str, str],
    cuerpo: bytes,
    access_key_id: str,
    clave_secreta: str,
    amz_date: str,
    region: str = REGION_POR_DEFECTO,
    servicio: str = SERVICIO_POR_DEFECTO,
) -> Dict[str, str]:
    """Firma una peticion con AWS Signature V4 y devuelve las cabeceras finales.

    Funcion pura: no toca la red ni el reloj; el `amz_date` se recibe por
    parametro (formato %Y%m%dT%H%M%SZ).

    Se firman las cabeceras `host` y todas las `x-amz-*` presentes mas el
    `x-amz-date` que se recibe. `Content-Type` se envia pero NO se firma (R9).
    El hash del cuerpo va en la ultima linea del canonical request.

    Nota: la especificacion de la API omitia `access_key_id`, pero la cabecera
    Authorization exige `Credential=<access_key_id>/...`; sin el no se puede
    reproducir ningun vector ni hablar con R2. Se anade como parametro.
    """
    partes = urllib.parse.urlsplit(url)
    host = _host_de_url(url)

    # Mapa de cabeceras a firmar, en minusculas.
    mapa: Dict[str, str] = {k.lower(): v for k, v in cabeceras.items()}
    mapa["host"] = host
    mapa["x-amz-date"] = amz_date

    firmadas: List[str] = sorted(
        nombre for nombre in mapa
        if nombre == "host" or nombre.startswith("x-amz-")
    )
    cabeceras_canonicas = "".join(
        nombre + ":" + _limpiar_valor(mapa[nombre]) + "\n" for nombre in firmadas
    )

    cuerpo_sha = sha256_bytes(cuerpo)
    peticion_canonica = "\n".join([
        metodo,
        partes.path or "/",
        _querystring_canonica(partes.query),
        cabeceras_canonicas,
        ";".join(firmadas),
        cuerpo_sha,
    ])

    fecha_ymd = amz_date[:8]
    alcance = fecha_ymd + "/" + region + "/" + servicio + "/aws4_request"
    a_ffirmar = "\n".join([
        ALGORITMO,
        amz_date,
        alcance,
        sha256_bytes(peticion_canonica.encode("utf-8")),
    ])

    firma = hmac.new(
        _clave_firma(clave_secreta, fecha_ymd, region, servicio),
        a_ffirmar.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    autorizacion = (
        ALGORITMO
        + " Credential=" + access_key_id + "/" + alcance
        + ", SignedHeaders=" + ";".join(firmadas)
        + ", Signature=" + firma
    )

    # Cabeceras finales listas para enviar: las de entrada (sin duplicar
    # x-amz-date ni x-amz-content-sha256) mas Authorization.
    resultado: Dict[str, str] = {}
    for nombre, valor in cabeceras.items():
        resultado[nombre] = valor
    _poner_cabecera(resultado, "x-amz-date", amz_date)
    if "x-amz-content-sha256" in mapa:
        _poner_cabecera(resultado, "x-amz-content-sha256", mapa["x-amz-content-sha256"])
    resultado["Authorization"] = autorizacion
    return resultado


def _poner_cabecera(mapa: Dict[str, str], nombre: str, valor: str) -> None:
    """Pone una cabecera borrando cualquier variante con otra capitalizacion."""
    for existente in list(mapa):
        if existente.lower() == nombre:
            del mapa[existente]
    mapa[nombre] = valor


def _cabeceras_planas(cabeceras: Any) -> Dict[str, str]:
    """Normaliza las cabeceras de respuesta a minusculas."""
    if not cabeceras:
        return {}
    try:
        elementos = cabeceras.items()
    except AttributeError:
        return {}
    return {str(nombre).lower(): str(valor) for nombre, valor in elementos}


def _etag_sin_comillas(cabeceras: Mapping[str, str]) -> Optional[str]:
    """ETag sin las comillas que R2 suele devolver (precaucion 6)."""
    valor = cabeceras.get("etag")
    if valor is None:
        for nombre, posible in cabeceras.items():
            if nombre.lower() == "etag":
                valor = posible
                break
    if valor is None:
        return None
    return str(valor).strip().strip('"')


# ---------------------------------------------------------------------------
# El cliente
# ---------------------------------------------------------------------------

class ClienteR2:
    """Cliente S3 de R2 con transporte inyectable (sin red en las pruebas)."""

    def __init__(
        self,
        access_key_id: str,
        secret_access_key: str,
        account_id: str,
        endpoint: Optional[str] = None,
        region: str = REGION_POR_DEFECTO,
        timeout_s: int = config.HTTP_TIMEOUT_S,
        transportador: Optional[Transportador] = None,
    ) -> None:
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.account_id = account_id
        self.endpoint = (
            endpoint
            if endpoint is not None
            else config.R2_ENDPOINT_TEMPLATE.format(account_id=account_id)
        ).rstrip("/")
        self.region = region
        self.timeout_s = int(timeout_s)
        self._transportador: Transportador = (
            transportador if transportador is not None else self._abrir_por_defecto
        )

    # -- Transporte por defecto --------------------------------------------

    def _abrir_por_defecto(
        self,
        metodo: str,
        url: str,
        cabeceras: Mapping[str, str],
        cuerpo: bytes,
    ) -> RespuestaR2:
        """PUT real con `urllib` de la libreria estandar (D-029)."""
        datos = cuerpo if metodo in ("PUT", "POST", "PATCH") else None
        peticion = urllib.request.Request(
            url, data=datos, headers=dict(cabeceras), method=metodo
        )
        try:
            with urllib.request.urlopen(peticion, timeout=self.timeout_s) as resp:
                return RespuestaR2(
                    status=int(resp.status),
                    cabeceras=_cabeceras_planas(resp.headers),
                    cuerpo=resp.read(),
                )
        except urllib.error.HTTPError as error:
            cuerpo_error = b""
            try:
                cuerpo_error = error.read()
            except Exception:  # pragma: no cover - depende del servidor
                cuerpo_error = b""
            return RespuestaR2(
                status=int(error.code),
                cabeceras=_cabeceras_planas(error.headers),
                cuerpo=cuerpo_error,
            )

    # -- Utilidades internas ------------------------------------------------

    def _bucket_de_clave(self, clave: str) -> str:
        """Bucket que corresponde a una clave, por su prefijo.

        El bucket publico solo admite las tres claves publicas del contrato
        (R2): en `conduce-publico` no puede vivir ningun otro fichero.
        """
        if clave.startswith(config.R2_PREFIJO_CRUDO):
            return config.R2_BUCKET_RAW
        if clave.startswith(config.R2_PREFIJO_PUBLICO):
            permitidas = {
                config.R2_PREFIJO_PUBLICO + nombre
                for nombre in config.NOMBRE_ARCHIVOS.values()
            }
            if clave not in permitidas:
                raise ErrorR2(
                    "la clave publica " + repr(clave) + " no es ninguno de los "
                    "tres archivos publicos; en " + config.R2_BUCKET_PUBLICO
                    + " no puede vivir ningun otro fichero"
                )
            return config.R2_BUCKET_PUBLICO
        raise ErrorR2(
            "la clave " + repr(clave) + " no empieza por "
            + repr(config.R2_PREFIJO_CRUDO) + " ni por "
            + repr(config.R2_PREFIJO_PUBLICO)
        )

    def _url(self, bucket: str, clave: str) -> str:
        """URL estilo RUTA: {endpoint}/{bucket}/{clave codificada} (R9)."""
        return (
            self.endpoint
            + "/"
            + bucket
            + "/"
            + urllib.parse.quote(clave, safe="/")
        )

    @staticmethod
    def _cuerpo_legible(cuerpo: bytes) -> str:
        """Mensaje del servidor, recortado y en ASCII legible."""
        texto = cuerpo.decode("utf-8", errors="replace").strip()
        if not texto:
            return "sin cuerpo en la respuesta"
        return texto[:200].encode("ascii", errors="replace").decode("ascii")

    # -- API publica --------------------------------------------------------

    def subir_bytes(
        self,
        clave: str,
        contenido: bytes,
        content_type: str = "application/octet-stream",
    ) -> ResultadoSubida:
        """Sube `contenido` (bytes exactos) a la clave indicada (R10)."""
        if not isinstance(contenido, (bytes, bytearray)):
            raise TypeError(
                "el contenido tiene que ser bytes, no "
                + type(contenido).__name__
            )
        contenido = bytes(contenido)
        bucket = self._bucket_de_clave(clave)
        url = self._url(bucket, clave)

        amz_date = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        cuerpo_sha = sha256_bytes(contenido)
        cabeceras = {
            "x-amz-content-sha256": cuerpo_sha,
            "x-amz-date": amz_date,
            "Content-Type": content_type,
        }
        cabeceras_finales = firmar_peticion(
            "PUT", url, cabeceras, contenido,
            self.access_key_id, self.secret_access_key, amz_date,
            self.region, SERVICIO_POR_DEFECTO,
        )

        try:
            respuesta = self._transportador(
                "PUT", url, cabeceras_finales, contenido
            )
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as error:
            raise ErrorRed(
                "fallo de red subiendo " + clave + ": "
                + type(error).__name__ + ": " + str(error)
            ) from error

        if not (200 <= respuesta.status < 300):
            raise ErrorHTTP(
                "R2 respondio " + str(respuesta.status) + " al subir " + clave
                + ": " + self._cuerpo_legible(respuesta.cuerpo)
            )

        return ResultadoSubida(
            clave=clave,
            bucket=bucket,
            bytes_subidos=len(contenido),
            sha256=cuerpo_sha,
            etag=_etag_sin_comillas(respuesta.cabeceras),
            status=respuesta.status,
        )

    def subir_crudo(
        self,
        origen: str,
        fecha: date,
        contenido: bytes,
        id_corrida: str,
    ) -> ResultadoSubida:
        """Sube un crudo inmutable al bucket privado (R1).

        La clave lleva el id de corrida (D-052): una clave por corrida, para que
        dos corridas del mismo dia no se sobrescriban.
        """
        return self.subir_bytes(
            clave_crudo(origen, fecha, id_corrida), contenido, TIPO_CONTENIDO_JSON
        )

    def leer_bytes(self, clave: str) -> ResultadoLectura:
        """Lee un objeto con GET firmado (D-053).

        Acepta tanto la clave por corrida (`raw/<origen>/<fecha>/<id>.json`,
        D-052) como la clave plana heredada (`raw/<origen>/<fecha>.json`).
        El bucket se deduce del prefijo, igual que al subir: solo se lee del
        bucket privado `conduce-raw`. Un 4xx/5xx o un fallo de red aborta la
        corrida; el orquestador decide que hacer con el error.
        """
        bucket = self._bucket_de_clave(clave)
        url = self._url(bucket, clave)

        amz_date = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        cuerpo_sha = sha256_bytes(b"")
        cabeceras = {
            "x-amz-content-sha256": cuerpo_sha,
            "x-amz-date": amz_date,
        }
        cabeceras_finales = firmar_peticion(
            "GET", url, cabeceras, b"",
            self.access_key_id, self.secret_access_key, amz_date,
            self.region, SERVICIO_POR_DEFECTO,
        )

        try:
            respuesta = self._transportador(
                "GET", url, cabeceras_finales, b""
            )
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as error:
            raise ErrorRed(
                "fallo de red leyendo " + clave + ": "
                + type(error).__name__ + ": " + str(error)
            ) from error

        if not (200 <= respuesta.status < 300):
            raise ErrorHTTP(
                "R2 respondio " + str(respuesta.status) + " al leer " + clave
                + ": " + self._cuerpo_legible(respuesta.cuerpo)
            )

        contenido = bytes(respuesta.cuerpo)
        return ResultadoLectura(
            clave=clave,
            bucket=bucket,
            contenido=contenido,
            sha256=sha256_bytes(contenido),
            status=respuesta.status,
        )

    def publicar(self, nombre: str, datos: Any) -> ResultadoSubida:
        """Serializa y publica uno de los tres JSON publicos (R2, R6)."""
        return self.subir_bytes(clave_publica(nombre), serializar_json(datos),
                                TIPO_CONTENIDO_JSON)

    def publicar_lote(
        self,
        datos_por_nombre: Mapping[str, Any],
    ) -> Dict[str, ResultadoSubida]:
        """Publica los tres JSON: valida, serializa los tres y luego sube (R7).

        Los nombres tienen que ser EXACTAMENTE los tres de config.NOMBRE_ARCHIVOS.
        Si falta uno, sobra uno o uno no se puede serializar, no se sube nada.
        El orden de subida es fijo: latest, history, health.
        """
        nombres = set(datos_por_nombre)
        esperados = set(config.NOMBRE_ARCHIVOS.values())
        if nombres != esperados:
            sobran = sorted(nombres - esperados)
            faltan = sorted(esperados - nombres)
            raise ErrorR2(
                "publicar_lote exige los tres archivos publicos; "
                + ("sobran: " + ", ".join(sobran) + "; " if sobran else "")
                + ("faltan: " + ", ".join(faltan) if faltan else "")
            )

        # R7: serializar y validar los tres ANTES de subir nada.
        contenidos: Dict[str, bytes] = {}
        for nombre in ORDEN_PUBLICACION:
            try:
                contenidos[nombre] = serializar_json(datos_por_nombre[nombre])
            except (TypeError, ValueError) as error:
                raise ErrorR2(
                    "no se pudo serializar " + nombre + ": " + str(error)
                ) from error

        resultados: Dict[str, ResultadoSubida] = {}
        for nombre in ORDEN_PUBLICACION:
            try:
                resultados[nombre] = self.subir_bytes(
                    clave_publica(nombre), contenidos[nombre], TIPO_CONTENIDO_JSON
                )
            except ErrorR2 as error:
                # R8: no se borra nada, pero el error dice QUE claves quedaron
                # escritas, para que el orquestador sepa que estado quedo a medias.
                # Se conserva el tipo de error (ErrorHTTP, ErrorRed, ...).
                escritas = sorted(resultados)
                raise type(error)(
                    "fallo publicando " + nombre + ": " + str(error)
                    + ("; ya quedaron escritas: " + ", ".join(escritas)
                       if escritas else "; no se escribio ninguna")
                ) from error
        return resultados


def cliente_desde_entorno(
    environ: Optional[Mapping[str, str]] = None,
) -> ClienteR2:
    """Construye el ClienteR2 leyendo las tres variables de credenciales.

    Si falta alguna, lanza ErrorCredenciales nombrando la variable que falta,
    nunca su valor.
    """
    entorno = os.environ if environ is None else environ
    faltantes: List[str] = []
    access = entorno.get(config.ENV_R2_ACCESS_KEY_ID)
    secret = entorno.get(config.ENV_R2_SECRET_ACCESS_KEY)
    account = entorno.get(config.ENV_CF_ACCOUNT_ID)
    if not access:
        faltantes.append(config.ENV_R2_ACCESS_KEY_ID)
    if not secret:
        faltantes.append(config.ENV_R2_SECRET_ACCESS_KEY)
    if not account:
        faltantes.append(config.ENV_CF_ACCOUNT_ID)
    if faltantes:
        raise ErrorCredenciales(
            "faltan variables de entorno para R2: " + ", ".join(faltantes)
        )
    return ClienteR2(access, secret, account)


# ---------------------------------------------------------------------------
# Autoverificacion: python src\almacenamiento\r2.py
# ---------------------------------------------------------------------------

def _autoverificar() -> List[str]:
    """Comprueba claves, hash, serializacion, firma y PUT sin red."""
    problemas: List[str] = []

    # a) Clave del crudo del catalogo.
    id_corrida_test = "test-corrida-123"
    if clave_crudo("catalogo", date(2026, 12, 10), id_corrida_test) != "raw/catalogo/2026-12-10/test-corrida-123.json":
        problemas.append("clave_crudo('catalogo') no da raw/catalogo/2026-12-10/test-corrida-123.json")
    if clave_crudo("ventas", date(2026, 12, 10), id_corrida_test) != "raw/ventas/2026-12-10/test-corrida-123.json":
        problemas.append("clave_crudo('ventas') no da raw/ventas/2026-12-10/test-corrida-123.json")
    try:
        clave_crudo("otra_cosa", date(2026, 12, 10), id_corrida_test)
    except ValueError:
        pass
    else:
        problemas.append("clave_crudo acepta un origen invalido")
    try:
        clave_crudo("catalogo", date(2026, 12, 10), "  ")
    except ErrorClave:
        pass
    else:
        problemas.append("clave_crudo con id de corrida vacio deberia fallar")

    # b) Clave publica.
    for nombre in ORDEN_PUBLICACION:
        if clave_publica(nombre) != "publico/" + nombre:
            problemas.append("clave_publica(" + nombre + ") incorrecta")
    try:
        clave_publica("otro.json")
    except ValueError:
        pass
    else:
        problemas.append("clave_publica acepta un nombre invalido")

    # c) SHA-256 conocido de b"abc".
    if sha256_bytes(b"abc") != (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    ):
        problemas.append("sha256_bytes(b'abc') no da el valor conocido")

    # d) serializar_json: determinista, sin espacios y rechaza NaN.
    datos = {"b": 1, "a": [2, 3], "texto": "Jos" + chr(233)}
    primero = serializar_json(datos)
    segundo = serializar_json(datos)
    if primero != segundo:
        problemas.append("serializar_json no es determinista")
    if b" " in primero or b", " in primero:
        problemas.append("serializar_json mete espacios")
    if primero[:1] == b"\xef" or primero[-1:] == b"\n":
        problemas.append("serializar_json mete BOM o salto de linea final")
    if json.loads(primero.decode("utf-8"))["texto"] != "Jos" + chr(233):
        problemas.append("serializar_json no conserva las tildes en UTF-8")
    try:
        serializar_json({"x": float("nan")})
    except ValueError:
        pass
    else:
        problemas.append("serializar_json acepta NaN")

    # e) Firma: VECTOR A (AWS get-vanilla).
    vector_a = firmar_peticion(
        "GET",
        "https://example.amazonaws.com/",
        {"host": "example.amazonaws.com", "x-amz-date": "20150830T123600Z"},
        b"",
        "AKIDEXAMPLE",
        "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY",
        "20150830T123600Z",
        region="us-east-1",
        servicio="service",
    )
    esperado_a = (
        "AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/20150830/us-east-1/service/"
        "aws4_request, SignedHeaders=host;x-amz-date, "
        "Signature=5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31"
    )
    if vector_a.get("Authorization") != esperado_a:
        problemas.append(
            "VECTOR A: Authorization "
            + repr(vector_a.get("Authorization")) + " != " + repr(esperado_a)
        )

    # e) Firma: VECTOR B (PUT real sobre R2).
    cuerpo_b = b'{"data":[]}'
    sha_b = sha256_bytes(cuerpo_b)
    vector_b = firmar_peticion(
        "PUT",
        "https://1234567890abcdef1234567890abcdef.r2.cloudflarestorage.com/"
        "conduce-raw/raw/catalogo/2026-12-10.json",
        {
            "host": "1234567890abcdef1234567890abcdef.r2.cloudflarestorage.com",
            "x-amz-content-sha256": sha_b,
            "x-amz-date": "20261210T030000Z",
        },
        cuerpo_b,
        "AKIAEJEMPLO1234567890",
        "secretoDeEjemploParaLasPruebasNoUsarEnProduccion",
        "20261210T030000Z",
        region="auto",
        servicio="s3",
    )
    esperado_b = (
        "AWS4-HMAC-SHA256 Credential=AKIAEJEMPLO1234567890/20261210/auto/s3/"
        "aws4_request, SignedHeaders=host;x-amz-content-sha256;x-amz-date, "
        "Signature=ce6c421e0ca2d6231280725406df2639db19b223952e51065c641316dd7b9528"
    )
    if vector_b.get("Authorization") != esperado_b:
        problemas.append(
            "VECTOR B: Authorization "
            + repr(vector_b.get("Authorization")) + " != " + repr(esperado_b)
        )

    # f) PUT con transportador falso: metodo, URL, cabeceras y cuerpo.
    capturado: Dict[str, Any] = {}

    def transporte_falso(
        metodo: str, url: str, cabeceras: Mapping[str, str], cuerpo: bytes
    ) -> RespuestaR2:
        capturado["metodo"] = metodo
        capturado["url"] = url
        capturado["cabeceras"] = dict(cabeceras)
        capturado["cuerpo"] = cuerpo
        return RespuestaR2(200, {"etag": '"etag-de-prueba"'}, b"")

    cliente = ClienteR2(
        "AKIDPRUEBA", "secreto-de-prueba", "cuenta-de-prueba",
        endpoint="https://cuenta-de-prueba.r2.cloudflarestorage.com",
        transportador=transporte_falso,
    )
    contenido = b'{"data":[]}'
    resultado = cliente.subir_crudo("catalogo", date(2026, 12, 10), contenido, "test-corrida-123")
    if capturado.get("metodo") != "PUT":
        problemas.append("subir_crudo no usa el metodo PUT")
    esperado_url = (
        "https://cuenta-de-prueba.r2.cloudflarestorage.com/"
        "conduce-raw/raw/catalogo/2026-12-10/test-corrida-123.json"
    )
    if capturado.get("url") != esperado_url:
        problemas.append("subir_crudo no usa la URL estilo ruta esperada")
    if capturado.get("cuerpo") != contenido:
        problemas.append("subir_crudo no manda el cuerpo byte a byte")
    cabeceras = capturado.get("cabeceras", {})
    if "Authorization" not in cabeceras:
        problemas.append("subir_crudo no firma la peticion")
    elif not cabeceras["Authorization"].startswith(
        "AWS4-HMAC-SHA256 Credential=AKIDPRUEBA/"
    ):
        problemas.append("la Authorization no lleva el access key correcto")
    elif ";x-amz-content-sha256;" not in cabeceras["Authorization"]:
        problemas.append("la Authorization no firma x-amz-content-sha256")
    if cabeceras.get("x-amz-content-sha256") != sha256_bytes(contenido):
        problemas.append("x-amz-content-sha256 no es el sha256 del cuerpo")
    if resultado.sha256 != sha256_bytes(contenido):
        problemas.append("ResultadoSubida.sha256 no es el del contenido")
    if resultado.etag != "etag-de-prueba":
        problemas.append("ResultadoSubida.etag no quita las comillas")
    if resultado.bucket != config.R2_BUCKET_RAW:
        problemas.append("subir_crudo no usa el bucket privado")
    if resultado.bytes_subidos != len(contenido):
        problemas.append("ResultadoSubida.bytes_subidos incorrecto")
    if resultado.status != 200:
        problemas.append("ResultadoSubida.status incorrecto")

    # f-bis) GET firmado de una clave por corrida y de una clave plana (D-053).
    capturado_get: Dict[str, Any] = {}

    def transporte_get(
        metodo: str, url: str, cabeceras: Mapping[str, str], cuerpo: bytes
    ) -> RespuestaR2:
        capturado_get["metodo"] = metodo
        capturado_get["url"] = url
        capturado_get["cabeceras"] = dict(cabeceras)
        capturado_get["cuerpo"] = cuerpo
        return RespuestaR2(200, {}, b'{"data":[]}')

    cliente_get = ClienteR2(
        "AKIDPRUEBA", "secreto-de-prueba", "cuenta-de-prueba",
        endpoint="https://cuenta-de-prueba.r2.cloudflarestorage.com",
        transportador=transporte_get,
    )
    clave_get = "raw/catalogo/2026-12-10/test-corrida-123.json"
    leido = cliente_get.leer_bytes(clave_get)
    if capturado_get.get("metodo") != "GET":
        problemas.append("leer_bytes no usa el metodo GET")
    if capturado_get.get("url") != esperado_url:
        problemas.append("leer_bytes no usa la URL estilo ruta esperada")
    if "Authorization" not in capturado_get.get("cabeceras", {}):
        problemas.append("leer_bytes no firma la peticion GET")
    elif ";x-amz-content-sha256;" not in capturado_get["cabeceras"]["Authorization"]:
        problemas.append("la firma del GET no incluye x-amz-content-sha256")
    if capturado_get.get("cuerpo") != b"":
        problemas.append("el GET no lleva el cuerpo vacio que se firmo")
    if leido.contenido != b'{"data":[]}' or leido.bucket != config.R2_BUCKET_RAW:
        problemas.append("leer_bytes no devuelve el contenido del bucket privado")
    cliente_get.leer_bytes("raw/catalogo/2026-12-10.json")
    if capturado_get.get("url") != (
        "https://cuenta-de-prueba.r2.cloudflarestorage.com/"
        "conduce-raw/raw/catalogo/2026-12-10.json"
    ):
        problemas.append("leer_bytes no acepta la clave plana heredada")

    # f) Un 403 produce ErrorHTTP.
    def transporte_403(
        metodo: str, url: str, cabeceras: Mapping[str, str], cuerpo: bytes
    ) -> RespuestaR2:
        return RespuestaR2(403, {}, b"SignatureDoesNotMatch")

    cliente_403 = ClienteR2(
        "AKIDPRUEBA", "secreto-de-prueba", "cuenta-de-prueba",
        endpoint="https://cuenta-de-prueba.r2.cloudflarestorage.com",
        transportador=transporte_403,
    )
    try:
        cliente_403.subir_crudo("catalogo", date(2026, 12, 10), b"x", "test-corrida-123")
    except ErrorHTTP:
        pass
    else:
        problemas.append("un 403 no produjo ErrorHTTP")

    # El nombre del bucket publico queda en la clave publica.
    try:
        clave_publica("latest.json")
    except ValueError:
        problemas.append("clave_publica('latest.json') fallo")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    if problemas:
        print("FALLOS en R2: " + str(len(problemas)))
        for problema in problemas:
            print("  - " + problema)
        return 1
    print("R2 OK: claves, SHA-256, serializacion, firma V4 y PUT sin red")
    return 0


if __name__ == "__main__":
    sys.exit(_imprimir())
