# -*- coding: utf-8 -*-
"""Cliente de Cloudflare D1 por su API REST - CARRO_DATA_VE.

Pieza 11 de la Fase 2. Lee filas y escribe lotes en la base D1, con
reintentos, y define el esquema de las 7 tablas del proyecto.

QUE HACE ESTE MODULO
--------------------
  1. LEE filas con SELECT y parametros vinculados (endpoint /query).
  2. ESCRIBE filas por lotes con INSERT / UPSERT / DELETE (endpoint /raw),
     agrupando las filas en varias sentencias para no pasar del limite de
     100 parametros por sentencia ni hacer una peticion por fila.
  3. REINTENTA lo que se puede reintentar (429, 5xx y fallo de red antes de
     enviar) con backoff exponencial y jitter, y NO reintenta un 400 ni un
     403.
  4. Incluye el ESQUEMA de las 7 tablas y su creacion idempotente
     (CREATE TABLE IF NOT EXISTS), porque este es el unico sitio del repo
     donde ese esquema esta definido.

QUE NO HACE, Y POR QUE
----------------------
  - No sabe de reglas de negocio: no sabe que es un vehiculo nuevo ni que
    son las bajadas de precio. Recibe filas y las escribe.
  - No arma ni lee los JSON del reporte: eso es de la pieza 12.
  - No sube nada a R2: eso es de la pieza 10.
  - No orquesta la corrida: eso es de la pieza 13.
  - No hace peticiones reales en las pruebas: el transporte se inyecta.

REGLAS DE NEGOCIO QUE APLICA
----------------------------
  - R1: el SQL SIEMPRE usa parametros vinculados (`?` y la lista `params`).
    Los valores de la API nunca se concatenan dentro del SQL.
  - R2: los identificadores (tabla y columnas) salen de una lista blanca
    definida en este modulo, nunca de un dato de la API.
  - R3: una sentencia no puede llevar mas de 100 parametros. Las filas que
    caben en una sentencia son floor(100 / numero_de_columnas).
  - R4: el lote son 200 FILAS repartidas en varias sentencias que viajan
    juntas en el `batch` de UNA peticion a /raw.
  - R5: los lotes se trocean de config.D1_BATCH_SIZE filas (200).
  - R6: se reintenta 429, 5xx y fallo de red, con backoff y jitter. Un 400
    o un 403 no se reintentan.
  - R7: toda escritura del pipeline es idempotente (borrar por fecha +
    UPSERT), porque D1 puede confirmar una escritura aunque el cliente no
    reciba la respuesta. Por eso el reintento de una escritura converge al
    mismo estado. Si `escribir_filas` no recibe clave primaria, usa la de
    la tabla (`CLAVES_PRIMARIAS`): la idempotencia no depende de que el
    llamador la pase. Este modulo no borra por su cuenta: ofrece
    `borrar_por_fecha` para que el llamador (la pieza 13) lo use.
  - R8: no se promete atomicidad del `batch`: el diseno del pipeline
    (borrar por fecha + upsert) es lo que hace que una reejecucion
    converja.
  - R9: el TOKEN nunca se imprime, ni en un error, ni en un log, ni en un
    repr. En un error de autenticacion se dice "token invalido o expirado".
  - R10: un error de D1 se propaga con el codigo y el mensaje de Cloudflare.
    Si `success` es false, se lanza el error aunque el HTTP sea 200.
  - R11: la lectura devuelve filas como lista de diccionarios con las claves
    tal cual las da la API.
  - R12: el DDL de las 7 tablas se copia de docs/ARQUITECTURA.md seccion
    8.3 (columnas, tipos y claves primarias compuestas).
  - R13: las claves primarias son las del documento, no inventadas.

  El modulo se escribe solo con la libreria estandar (D-045): `urllib` y
  `json`. Sin `requests`, sin `boto3`, sin `pip install`.
"""

from __future__ import annotations

import json
import os
import random
import socket
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # Ejecucion normal: python -m src.main
    from src import config
    from src.almacenamiento.r2 import RespuestaR2
except ImportError:  # Ejecucion directa: python src\almacenamiento\d1.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src import config
    from src.almacenamiento.r2 import RespuestaR2


__all__ = [
    "CLAVES_PRIMARIAS",
    "ClienteD1",
    "DDL_TABLAS",
    "ESQUEMA",
    "ErrorCredenciales",
    "ErrorD1",
    "ErrorHTTP",
    "ErrorRed",
    "ErrorSQL",
    "RespuestaD1",
    "SQL_COLUMNAS_REPORTE_DIARIO",
    "SQL_ALTER_ID_CORRIDA_BASE",
    "cliente_desde_entorno",
]

Transportador = Callable[[str, str, Mapping[str, str], bytes], RespuestaR2]
"""Firma del transporte: (metodo, url, cabeceras_finales, cuerpo) -> RespuestaR2."""

MAX_PARAMETROS_POR_SENTENCIA: int = 100
"""Limite de D1: una sentencia no puede llevar mas de 100 parametros (R3)."""

RECURSO_LECTURA: str = "query"
RECURSO_LOTE: str = "raw"

JITTER: float = 0.25
"""Fraccion aleatoria que se suma al backoff para no sincronizar reintentos."""

TIPO_CONTENIDO: str = "application/json"

SQL_COLUMNAS_REPORTE_DIARIO: str = (
    "SELECT name FROM pragma_table_info('reporte_diario')"
)
"""Columnas actuales de reporte_diario, para detectar la migracion (D-053)."""

SQL_ALTER_ID_CORRIDA_BASE: str = (
    "ALTER TABLE reporte_diario ADD COLUMN id_corrida_base TEXT NULL"
)
"""Anade la columna de la base report-to-report (D-053)."""

NOMBRE_ID_BASE: str = "id_corrida_base"
"""Nombre de la columna anadida por D-053."""


# ---------------------------------------------------------------------------
# Esquema de las 7 tablas (copia literal de docs/ARQUITECTURA.md 8.3)
# ---------------------------------------------------------------------------

ESQUEMA: Dict[str, Tuple[str, ...]] = {
    "corridas": (
        "id_corrida", "fecha_reporte", "inicio_utc", "fin_utc", "estado",
        "error", "n_catalogo", "n_ventas", "peticiones", "duracion_s",
        "clave_r2_catalogo", "clave_r2_ventas", "sha256_catalogo",
        "sha256_ventas", "version_reglas", "version_pipeline",
    ),
    "reporte_diario": (
        "fecha_reporte", "total_vehiculos", "sin_errores", "con_errores",
        "con_advertencias", "mediana_pedido_usd", "mediana_cierre_usd",
        "base_mediana", "nuevos", "desaparecidos", "desaparecidos_vendidos",
        "desaparecidos_retirados", "cambios_bajadas", "cambios_subidas",
        "fecha_comparacion", "version_reglas", "id_corrida", "generado_utc",
        "id_corrida_base",
    ),
    "metricas_modelo": (
        "fecha_reporte", "marca", "modelo", "activos", "nuevos",
        "desaparecidos", "desaparecidos_vendidos", "desaparecidos_retirados",
        "mediana_pedido_usd",
    ),
    "reglas_diarias": (
        "fecha_reporte", "codigo_regla", "nivel", "vehiculos_afectados",
        "ejemplos", "version_reglas",
    ),
    "vehiculos_vistos": (
        "id_vehiculo", "slug", "marca", "modelo", "version", "tipo",
        "ciudad", "primera_vista", "ultima_vista", "dias_visto",
        "ultimo_precio_usd", "ultimo_estado", "venta_confirmada_fecha",
    ),
    "ventas_reales": (
        "slug", "precio_usd", "fecha_venta", "km", "marca", "modelo",
        "version", "anio", "tipo", "primera_observacion",
    ),
    "cambios_precio": (
        "id_vehiculo", "fecha", "precio_anterior", "precio_nuevo", "delta_pct",
    ),
}

CLAVES_PRIMARIAS: Dict[str, Tuple[str, ...]] = {
    "corridas": ("id_corrida",),
    "reporte_diario": ("fecha_reporte",),
    "metricas_modelo": ("fecha_reporte", "marca", "modelo"),
    "reglas_diarias": ("fecha_reporte", "codigo_regla"),
    "vehiculos_vistos": ("id_vehiculo",),
    "ventas_reales": ("slug",),
    "cambios_precio": ("id_vehiculo", "fecha"),
}

DDL_TABLAS: Tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS corridas (
        id_corrida TEXT PRIMARY KEY,
        fecha_reporte TEXT,
        inicio_utc TEXT,
        fin_utc TEXT,
        estado TEXT,
        error TEXT NULL,
        n_catalogo INTEGER,
        n_ventas INTEGER,
        peticiones INTEGER,
        duracion_s REAL,
        clave_r2_catalogo TEXT,
        clave_r2_ventas TEXT,
        sha256_catalogo TEXT,
        sha256_ventas TEXT,
        version_reglas TEXT,
        version_pipeline TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reporte_diario (
        fecha_reporte TEXT PRIMARY KEY,
        total_vehiculos INTEGER,
        sin_errores INTEGER,
        con_errores INTEGER,
        con_advertencias INTEGER,
        mediana_pedido_usd REAL NULL,
        mediana_cierre_usd REAL NULL,
        base_mediana INTEGER,
        nuevos INTEGER,
        desaparecidos INTEGER,
        desaparecidos_vendidos INTEGER,
        desaparecidos_retirados INTEGER,
        cambios_bajadas INTEGER,
        cambios_subidas INTEGER,
        fecha_comparacion TEXT NULL,
        version_reglas TEXT,
        id_corrida TEXT,
        generado_utc TEXT,
        id_corrida_base TEXT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS metricas_modelo (
        fecha_reporte TEXT,
        marca TEXT,
        modelo TEXT,
        activos INTEGER,
        nuevos INTEGER,
        desaparecidos INTEGER,
        desaparecidos_vendidos INTEGER,
        desaparecidos_retirados INTEGER,
        mediana_pedido_usd REAL NULL,
        PRIMARY KEY (fecha_reporte, marca, modelo)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reglas_diarias (
        fecha_reporte TEXT,
        codigo_regla TEXT,
        nivel TEXT,
        vehiculos_afectados INTEGER,
        ejemplos TEXT,
        version_reglas TEXT,
        PRIMARY KEY (fecha_reporte, codigo_regla)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS vehiculos_vistos (
        id_vehiculo TEXT PRIMARY KEY,
        slug TEXT,
        marca TEXT,
        modelo TEXT,
        version TEXT,
        tipo TEXT,
        ciudad TEXT,
        primera_vista TEXT,
        ultima_vista TEXT,
        dias_visto INTEGER,
        ultimo_precio_usd REAL NULL,
        ultimo_estado TEXT,
        venta_confirmada_fecha TEXT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ventas_reales (
        slug TEXT PRIMARY KEY,
        precio_usd REAL,
        fecha_venta TEXT,
        km INTEGER,
        marca TEXT,
        modelo TEXT,
        version TEXT,
        anio INTEGER,
        tipo TEXT,
        primera_observacion TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS cambios_precio (
        id_vehiculo TEXT,
        fecha TEXT,
        precio_anterior REAL,
        precio_nuevo REAL,
        delta_pct REAL,
        PRIMARY KEY (id_vehiculo, fecha)
    )
    """,
)
"""DDL de las 7 tablas, idempotente (CREATE TABLE IF NOT EXISTS)."""


# ---------------------------------------------------------------------------
# Errores
# ---------------------------------------------------------------------------

class ErrorD1(Exception):
    """Fallo del cliente de D1. La corrida entera falla con este error."""


class ErrorCredenciales(ErrorD1):
    """Falta alguna variable de entorno (nunca dice su valor)."""


class ErrorHTTP(ErrorD1):
    """La API respondio con un estado que no es 2xx."""


class ErrorSQL(ErrorD1):
    """La API respondio success=false: error de SQL (tabla, columna, constraint)."""


class ErrorRed(ErrorD1):
    """Fallo de red al hablar con D1."""


# ---------------------------------------------------------------------------
# Respuesta
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RespuestaD1:
    """Lo que devuelve una peticion a D1, ya interpretado."""

    status: int
    exito: bool
    filas: Tuple[Mapping[str, Any], ...]
    columnas: Tuple[str, ...]
    filas_listas: Tuple[Tuple[Any, ...], ...]
    errores: Tuple[str, ...]
    meta: Mapping[str, Any]


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _cabeceras_planas(cabeceras: Any) -> Dict[str, str]:
    """Normaliza las cabeceras de respuesta a minusculas."""
    if not cabeceras:
        return {}
    try:
        elementos = cabeceras.items()
    except AttributeError:
        return {}
    return {str(nombre).lower(): str(valor) for nombre, valor in elementos}


def _ascii(texto: str) -> str:
    """Texto ASCII legible para la consola de Windows."""
    return texto.encode("ascii", errors="replace").decode("ascii")


def _errores_de(datos: Any) -> Tuple[str, ...]:
    """Mensajes de error de D1, con codigo y texto. Nunca el token."""
    if not isinstance(datos, dict):
        return ()
    errores: List[str] = []
    for error in datos.get("errors") or []:
        if isinstance(error, dict):
            codigo = error.get("code")
            mensaje = error.get("message")
            if codigo is not None and mensaje:
                errores.append(str(codigo) + ": " + str(mensaje))
            elif mensaje:
                errores.append(str(mensaje))
            elif codigo is not None:
                errores.append(str(codigo))
        elif error:
            errores.append(str(error))
    return tuple(errores)


def _fusionar_meta(elementos: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Fusiona la meta de varios elementos de un batch.

    Los contadores (changes, rows_written, rows_read) se suman; el resto se
    queda con el ultimo valor. Para una sentencia sola es la meta tal cual.
    """
    fusion: Dict[str, Any] = {}
    for meta in elementos:
        if not isinstance(meta, dict):
            continue
        for clave, valor in meta.items():
            if (clave in ("changes", "rows_written", "rows_read")
                    and isinstance(valor, (int, float))):
                fusion[clave] = fusion.get(clave, 0) + valor
            else:
                fusion[clave] = valor
    return fusion


def _filas_por_sentencia(numero_de_columnas: int) -> int:
    """Filas que caben en una sentencia sin pasar de 100 parametros (R3)."""
    if numero_de_columnas <= 0:
        raise ValueError("una fila necesita al menos una columna")
    if numero_de_columnas > MAX_PARAMETROS_POR_SENTENCIA:
        raise ValueError(
            "una fila de " + str(numero_de_columnas)
            + " columnas ya pasa del limite de "
            + str(MAX_PARAMETROS_POR_SENTENCIA) + " parametros por sentencia"
        )
    return MAX_PARAMETROS_POR_SENTENCIA // numero_de_columnas


def _validar_tabla(tabla: str) -> None:
    """El nombre de tabla sale de la lista blanca (R2)."""
    if tabla not in ESQUEMA:
        raise ValueError(
            "tabla desconocida: " + repr(tabla) + "; conocidas: "
            + ", ".join(sorted(ESQUEMA))
        )


def _validar_columnas(tabla: str, columnas: Sequence[str]) -> None:
    """Cada nombre de columna sale de la lista blanca (R2)."""
    _validar_tabla(tabla)
    if not columnas:
        raise ValueError("no se puede escribir sin columnas")
    conocidas = ESQUEMA[tabla]
    for columna in columnas:
        if columna not in conocidas:
            raise ValueError(
                "columna desconocida en " + tabla + ": " + repr(columna)
            )


def _sentencia_insert(
    tabla: str,
    columnas: Sequence[str],
    filas: Sequence[Mapping[str, Any]],
    clave_primaria: Sequence[str],
    upsert: bool,
) -> Dict[str, Any]:
    """Arma un INSERT (con o sin ON CONFLICT) con VALUES vinculados (R1)."""
    lista_columnas = ", ".join(columnas)
    grupos: List[str] = []
    params: List[Any] = []
    huecos = "(" + ", ".join(["?"] * len(columnas)) + ")"
    for fila in filas:
        grupos.append(huecos)
        for columna in columnas:
            params.append(fila.get(columna) if isinstance(fila, Mapping) else None)
    sql = (
        "INSERT INTO " + tabla + " (" + lista_columnas + ") VALUES "
        + ", ".join(grupos)
    )
    if upsert and clave_primaria:
        destino = ", ".join(clave_primaria)
        no_clave = [c for c in columnas if c not in clave_primaria]
        if no_clave:
            asignaciones = ", ".join(
                c + " = excluded." + c for c in no_clave
            )
            sql += " ON CONFLICT (" + destino + ") DO UPDATE SET " + asignaciones
        else:
            sql += " ON CONFLICT (" + destino + ") DO NOTHING"
    return {"sql": sql, "params": params}


# ---------------------------------------------------------------------------
# El cliente
# ---------------------------------------------------------------------------

class ClienteD1:
    """Cliente D1 con transporte y espera inyectables (sin red en pruebas)."""

    def __init__(
        self,
        token: str,
        account_id: str,
        database_id: str,
        endpoint: Optional[str] = None,
        timeout_s: int = config.HTTP_TIMEOUT_S,
        reintentos: int = config.HTTP_REINTENTOS,
        transportador: Optional[Transportador] = None,
        dormir: Optional[Callable[[float], None]] = None,
    ) -> None:
        self.token = token
        self.account_id = account_id
        self.database_id = database_id
        self.endpoint = (
            endpoint
            if endpoint is not None
            else config.D1_API_BASE.format(
                account_id=account_id, database_id=database_id
            )
        ).rstrip("/")
        self.timeout_s = int(timeout_s)
        self.reintentos = int(reintentos)
        self._transportador: Transportador = (
            transportador if transportador is not None else self._abrir_por_defecto
        )
        self._dormir: Callable[[float], None] = dormir or time.sleep

    # -- Transporte por defecto --------------------------------------------

    def _abrir_por_defecto(
        self,
        metodo: str,
        url: str,
        cabeceras: Mapping[str, str],
        cuerpo: bytes,
    ) -> RespuestaR2:
        """POST real con `urllib` de la libreria estandar (D-045)."""
        peticion = urllib.request.Request(
            url, data=cuerpo, headers=dict(cabeceras), method=metodo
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

    # -- URL, espera y peticion ---------------------------------------------

    def _url(self, recurso: str) -> str:
        """URL de un recurso: endpoint + /query o /raw."""
        return self.endpoint + "/" + recurso

    def _espera(self, intento: int) -> float:
        """Backoff exponencial con jitter, topeado (R6)."""
        nominal = min(
            config.HTTP_BACKOFF_BASE_S * (2 ** (intento - 1)),
            config.HTTP_BACKOFF_MAX_S,
        )
        return nominal + random.uniform(0, nominal * JITTER)

    def _enviar_con_reintentos(
        self,
        url: str,
        cabeceras: Mapping[str, str],
        cuerpo: bytes,
    ) -> RespuestaR2:
        """POST con reintentos para 429, 5xx y fallo de red (R6)."""
        total = self.reintentos + 1
        for intento in range(1, total + 1):
            try:
                respuesta = self._transportador("POST", url, cabeceras, cuerpo)
            except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as error:
                if intento == total:
                    raise ErrorRed(
                        "fallo de red hablando con D1 tras "
                        + str(total) + " intentos: "
                        + type(error).__name__
                    ) from error
                self._dormir(self._espera(intento))
                continue

            if respuesta.status == 429 or 500 <= respuesta.status < 600:
                if intento == total:
                    return respuesta
                self._dormir(self._espera(intento))
                continue

            return respuesta

        raise ErrorRed("no se pudo hablar con D1")  # pragma: no cover

    def _peticion(self, recurso: str, datos: Mapping[str, Any]) -> RespuestaD1:
        """Arma el POST, lo envia y interpreta la respuesta de D1."""
        url = self._url(recurso)
        cuerpo = json.dumps(
            datos, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        cabeceras = {
            "Authorization": "Bearer " + self.token,
            "Content-Type": TIPO_CONTENIDO,
        }
        respuesta = self._enviar_con_reintentos(url, cabeceras, cuerpo)
        return self._interpretar(respuesta)

    def _interpretar(self, respuesta: RespuestaR2) -> RespuestaD1:
        """Convierte la respuesta cruda en RespuestaD1 o lanza el error (R10)."""
        datos: Any = None
        try:
            datos = json.loads(respuesta.cuerpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            datos = None

        errores = _errores_de(datos)

        if not (200 <= respuesta.status < 300):
            if respuesta.status in (401, 403):
                raise ErrorHTTP(
                    "HTTP " + str(respuesta.status)
                    + ": token invalido o expirado"
                )
            detalle = "; ".join(errores)
            if not detalle and respuesta.cuerpo:
                detalle = _ascii(respuesta.cuerpo.decode("utf-8", errors="replace")[:200])
            raise ErrorHTTP(
                "HTTP " + str(respuesta.status) + " de D1"
                + (": " + detalle if detalle else "")
            )

        if not isinstance(datos, dict):
            raise ErrorSQL("la respuesta de D1 no es un objeto JSON valido")

        exito = datos.get("success") is True
        if not exito:
            detalle = "; ".join(errores) or "D1 respondio success=false sin mensaje"
            raise ErrorSQL(detalle)

        filas: List[Mapping[str, Any]] = []
        columnas: Tuple[str, ...] = ()
        filas_listas: List[Tuple[Any, ...]] = []
        metas: List[Mapping[str, Any]] = []

        for indice, elemento in enumerate(datos.get("result") or []):
            if not isinstance(elemento, dict):
                continue
            if elemento.get("success") is False:
                detalle = "; ".join(errores) or (
                    "D1 devolvio success=false en el elemento "
                    + str(indice) + " del resultado"
                )
                raise ErrorSQL(detalle)
            meta = elemento.get("meta")
            if isinstance(meta, dict):
                metas.append(meta)
            interior = elemento.get("results")
            if isinstance(interior, dict):
                # /raw: {columns: [...], rows: [[...], ...]}
                cols = interior.get("columns") or []
                filas_raw = interior.get("rows") or []
                if cols and not columnas:
                    columnas = tuple(str(col) for col in cols)
                for fila in filas_raw:
                    if isinstance(fila, (list, tuple)):
                        filas_listas.append(tuple(fila))
            elif isinstance(interior, list):
                # /query: [{columna: valor}, ...]
                for fila in interior:
                    if isinstance(fila, dict):
                        filas.append(fila)

        return RespuestaD1(
            status=respuesta.status,
            exito=True,
            filas=tuple(filas),
            columnas=columnas,
            filas_listas=tuple(filas_listas),
            errores=errores,
            meta=_fusionar_meta(metas),
        )

    # -- Lectura ------------------------------------------------------------

    def leer(
        self,
        sql: str,
        params: Sequence[Any] = (),
    ) -> RespuestaD1:
        """Ejecuta un SELECT y devuelve las filas como diccionarios (R11)."""
        return self._peticion(
            RECURSO_LECTURA, {"sql": sql, "params": list(params)}
        )

    def ejecutar(
        self,
        sql: str,
        params: Sequence[Any] = (),
    ) -> RespuestaD1:
        """Ejecuta una sentencia suelta (idempotente por contrato del llamador).
        Usa /raw (batch) para que DDL como ALTER TABLE funcionen."""
        return self._peticion(
            RECURSO_LOTE, {"batch": [{"sql": sql, "params": list(params)}]}
        )

    # -- Escritura por lotes ------------------------------------------------

    def lote_para(
        self,
        filas: Sequence[Mapping[str, Any]],
        tabla: str,
        columnas: Sequence[str],
        clave_primaria: Sequence[str] = (),
        upsert: bool = True,
    ) -> List[Dict[str, Any]]:
        """Agrupa filas en sentencias sin red, respetando los 100 parametros (R3).

        Funcion pura (salvo la validacion): sirve para probar el troceado.
        Devuelve una lista de sentencias `{"sql": ..., "params": [...]}`.

        Si `upsert` es True y no se pasa `clave_primaria`, se usa la clave
        primaria de la tabla (`CLAVES_PRIMARIAS`): la idempotencia es una
        propiedad de la tabla, no una opcion del llamador (R7). Si `upsert`
        es False, el INSERT es plano.
        """
        lista_columnas = list(columnas)
        _validar_columnas(tabla, lista_columnas)
        lista_clave = list(clave_primaria)
        if upsert:
            if lista_clave and tuple(lista_clave) != CLAVES_PRIMARIAS[tabla]:
                raise ValueError(
                    "la clave primaria no coincide con la del esquema "
                    + tabla + ": "
                    + str(tuple(CLAVES_PRIMARIAS[tabla]))
                )
            if not lista_clave:
                lista_clave = list(CLAVES_PRIMARIAS[tabla])
        for columna in lista_clave:
            if columna not in lista_columnas:
                raise ValueError(
                    "la clave primaria '" + columna
                    + "' no esta entre las columnas del INSERT"
                )
        if not filas:
            return []
        por_sentencia = _filas_por_sentencia(len(lista_columnas))
        sentencias: List[Dict[str, Any]] = []
        for inicio in range(0, len(filas), por_sentencia):
            trozo = filas[inicio:inicio + por_sentencia]
            sentencias.append(_sentencia_insert(
                tabla, lista_columnas, trozo, lista_clave, upsert
            ))
        return sentencias

    def escribir_filas(
        self,
        tabla: str,
        columnas: Sequence[str],
        filas: Sequence[Mapping[str, Any]],
        clave_primaria: Sequence[str] = (),
        upsert: bool = True,
    ) -> int:
        """Escribe filas por lotes de config.D1_BATCH_SIZE (R4, R5, R7).

        Si `upsert` es True y no se pasa `clave_primaria`, se usa la clave
        primaria de la tabla (`CLAVES_PRIMARIAS`), de modo que la escritura
        es idempotente aunque el llamador lo olvide. Devuelve cuantas filas
        se enviaron a escribir; cada peticion a /raw lleva varias sentencias
        que en conjunto no pasan de 200 filas.
        """
        _validar_columnas(tabla, columnas)
        if not filas:
            return 0
        total = 0
        for inicio in range(0, len(filas), config.D1_BATCH_SIZE):
            trozo = list(filas[inicio:inicio + config.D1_BATCH_SIZE])
            sentencias = self.lote_para(
                trozo, tabla, columnas, clave_primaria, upsert
            )
            if not sentencias:
                continue
            self._peticion(RECURSO_LOTE, {"batch": sentencias})
            total += len(trozo)
        return total

    def borrar_por_fecha(
        self,
        fecha: str,
        tablas: Sequence[str],
        columna_fecha: str = "fecha_reporte",
    ) -> int:
        """Borra las filas de una fecha con el valor VINCULADO (R1, R7).

        Es la herramienta que usa el orquestador antes de insertar el dia:
        borrar por fecha + upsert es lo que hace idempotente la corrida.
        Devuelve cuantas filas se borraron segun la meta de D1.
        """
        sentencias: List[Dict[str, Any]] = []
        for tabla in tablas:
            _validar_columnas(tabla, [columna_fecha])
            sentencias.append({
                "sql": "DELETE FROM " + tabla + " WHERE "
                       + columna_fecha + " = ?",
                "params": [fecha],
            })
        if not sentencias:
            return 0
        respuesta = self._peticion(RECURSO_LOTE, {"batch": sentencias})
        valor = respuesta.meta.get("changes")
        if valor is None:
            valor = respuesta.meta.get("rows_written", 0)
        try:
            return int(valor or 0)
        except (TypeError, ValueError):
            return 0

    # -- Esquema ------------------------------------------------------------

    def crear_tablas(self) -> int:
        """Crea las 7 tablas si no existen (idempotente, R12)."""
        sentencias = [{"sql": ddl, "params": []} for ddl in DDL_TABLAS]
        self._peticion(RECURSO_LOTE, {"batch": sentencias})
        return len(DDL_TABLAS)

    def asegurar_columna_id_corrida_base(self) -> bool:
        """Asegura `reporte_diario.id_corrida_base` (D-053, idempotente).

        `CREATE TABLE IF NOT EXISTS` no anade columnas a una tabla que ya
        existe. Se consultan las columnas reales con `pragma_table_info` y se
        lanza el `ALTER TABLE` solo si falta. Si dos corridas llegan a la vez,
        D1 puede devolver "duplicate column name": se tolera porque el estado
        final deseado (la columna existe) ya se cumplio.

        Devuelve True si la columna ya estaba o se pudo anadir; False solo si
        la consulta de columnas no dio informacion (no se lanza un falso
        fallo por una respuesta rara de la API).
        """
        respuesta = self.leer(SQL_COLUMNAS_REPORTE_DIARIO)
        nombres = {
            str(fila.get("name"))
            for fila in respuesta.filas
            if isinstance(fila, Mapping) and fila.get("name") is not None
        }
        if not nombres:
            return False
        if NOMBRE_ID_BASE in nombres:
            return True
        try:
            self.ejecutar(SQL_ALTER_ID_CORRIDA_BASE)
        except (ErrorSQL, ErrorHTTP) as error:
            if "duplicate column name" not in str(error).lower():
                raise
        return True


def cliente_desde_entorno(
    environ: Optional[Mapping[str, str]] = None,
) -> ClienteD1:
    """Construye el ClienteD1 leyendo las tres variables de entorno.

    Si falta alguna, lanza ErrorCredenciales nombrando la variable que falta,
    nunca su valor.
    """
    entorno = os.environ if environ is None else environ
    token = entorno.get(config.ENV_CF_API_TOKEN)
    database_id = entorno.get(config.ENV_CF_D1_DATABASE_ID)
    account_id = entorno.get(config.ENV_CF_ACCOUNT_ID)
    faltantes: List[str] = []
    if not token:
        faltantes.append(config.ENV_CF_API_TOKEN)
    if not database_id:
        faltantes.append(config.ENV_CF_D1_DATABASE_ID)
    if not account_id:
        faltantes.append(config.ENV_CF_ACCOUNT_ID)
    if faltantes:
        raise ErrorCredenciales(
            "faltan variables de entorno para D1: " + ", ".join(faltantes)
        )
    return ClienteD1(token, account_id, database_id)


# ---------------------------------------------------------------------------
# Autoverificacion: python src\almacenamiento\d1.py
# ---------------------------------------------------------------------------

def _respuesta(datos: Any, status: int = 200) -> RespuestaR2:
    """RespuestaR2 de ejemplo con un cuerpo JSON dado."""
    if isinstance(datos, (bytes, bytearray)):
        cuerpo = bytes(datos)
    else:
        cuerpo = json.dumps(datos).encode("utf-8")
    return RespuestaR2(status=status, cabeceras={}, cuerpo=cuerpo)


def _cliente_con(guion: Sequence[Any],
                 token: str, cuenta: str, base: str,
                 dormir: Optional[Callable[[float], None]] = None
                 ) -> Tuple[ClienteD1, List[Dict[str, Any]]]:
    """Cliente con transporte de guion: devuelve (cliente, llamadas)."""
    llamadas: List[Dict[str, Any]] = []
    pendientes = list(guion)

    def transporte(metodo: str, url: str,
                   cabeceras: Mapping[str, str], cuerpo: bytes) -> RespuestaR2:
        llamadas.append({
            "metodo": metodo,
            "url": url,
            "cabeceras": dict(cabeceras),
            "cuerpo": cuerpo,
        })
        if not pendientes:
            raise AssertionError("el guion de respuestas esta vacio")
        elemento = pendientes.pop(0)
        if isinstance(elemento, Exception):
            raise elemento
        return elemento

    cliente = ClienteD1(
        token, cuenta, base,
        transportador=transporte,
        dormir=dormir or (lambda segundos: None),
    )
    return cliente, llamadas


def _autoverificar() -> List[str]:
    """Comprueba URL, cabeceras, troceado, reintentos, errores y DDL."""
    problemas: List[str] = []

    token = "token-de-prueba-123"
    cuenta = "cuenta-de-prueba"
    base = "base-de-prueba"
    url_query = config.D1_API_BASE.format(
        account_id=cuenta, database_id=base) + "/query"
    url_raw = config.D1_API_BASE.format(
        account_id=cuenta, database_id=base) + "/raw"

    # a) La URL se construye bien para los dos recursos.
    cliente, llamadas = _cliente_con(
        [
            _respuesta({"success": True, "result": [{"results": []}]}),
            _respuesta({"success": True, "result": [
                {"results": {"columns": [], "rows": []}}
            ]}),
        ],
        token, cuenta, base,
    )
    cliente.leer("SELECT 1")
    cliente.escribir_filas("corridas", ["id_corrida"],
                           [{"id_corrida": "x"}], clave_primaria=["id_corrida"])
    if not llamadas or llamadas[0]["url"] != url_query:
        problemas.append("la URL de /query no sale de config.D1_API_BASE")
    if len(llamadas) < 2 or llamadas[1]["url"] != url_raw:
        problemas.append("la URL de /raw no sale de config.D1_API_BASE")

    # b) Authorization es Bearer <token> y el token no viaja en el cuerpo.
    if llamadas[0]["cabeceras"].get("Authorization") != "Bearer " + token:
        problemas.append("la cabecera Authorization no es 'Bearer <token>'")
    if b"token-de-prueba" in llamadas[0]["cuerpo"]:
        problemas.append("el token viaja dentro del cuerpo de la peticion")

    # c) Troceado: 19 columnas -> 5 filas por sentencia; 2 columnas -> 50.
    columnas19 = list(ESQUEMA["reporte_diario"])
    if len(columnas19) != 19 or columnas19[-1] != NOMBRE_ID_BASE:
        problemas.append("reporte_diario deberia tener 19 columnas con id_corrida_base")
    filas19 = [dict(zip(columnas19, range(len(columnas19)))) for _ in range(10)]
    sentencias = cliente.lote_para(filas19, "reporte_diario", columnas19)
    if len(sentencias) != 2:
        problemas.append("10 filas de 19 columnas deberian dar 2 sentencias")
    elif len(sentencias[0]["params"]) != 5 * 19:
        problemas.append("con 19 columnas deberian entrar 5 filas por sentencia")
    columnas2 = ["slug", "precio_usd"]
    filas2 = [{"slug": "s" + str(i), "precio_usd": i} for i in range(100)]
    sentencias2 = cliente.lote_para(filas2, "ventas_reales", columnas2)
    if len(sentencias2) != 2:
        problemas.append("100 filas de 2 columnas deberian dar 2 sentencias")
    elif len(sentencias2[0]["params"]) != 50 * 2:
        problemas.append("con 2 columnas deberian entrar 50 filas por sentencia")

    # d) 200 filas caben en UNA peticion con varias sentencias (R4).
    filas200 = [dict(zip(columnas19, range(len(columnas19)))) for _ in range(200)]
    cliente200, llamadas200 = _cliente_con(
        [_respuesta({"success": True, "result": []})], token, cuenta, base
    )
    escritas = cliente200.escribir_filas(
        "reporte_diario", columnas19, filas200
    )
    if escritas != 200:
        problemas.append("escribir_filas no devuelve las 200 filas")
    if len(llamadas200) != 1:
        problemas.append("200 filas deberian ir en UNA sola peticion a /raw")
    elif len(json.loads(llamadas200[0]["cuerpo"])["batch"]) != 40:
        problemas.append("200 filas con 19 columnas deberian ser 40 sentencias")

    # e) Un 429 se reintenta; un 400 no.
    esperas: List[float] = []
    cliente429, llamadas429 = _cliente_con(
        [
            RespuestaR2(429, {}, b""),
            _respuesta({"success": True, "result": [{"results": []}]}),
        ],
        token, cuenta, base, dormir=lambda s: esperas.append(s),
    )
    cliente429.leer("SELECT 1")
    if len(llamadas429) != 2 or len(esperas) != 1:
        problemas.append("un 429 no se reintento exactamente una vez")
    cliente400, llamadas400 = _cliente_con(
        [_respuesta({"success": False,
                     "errors": [{"code": 1, "message": "peticion mal formada"}]},
                    status=400)],
        token, cuenta, base,
    )
    try:
        cliente400.leer("SELECT 1")
    except ErrorHTTP:
        pass
    else:
        problemas.append("un 400 no produjo ErrorHTTP")
    if len(llamadas400) != 1:
        problemas.append("un 400 no debe reintentarse")

    # f) success=false produce ErrorSQL con el mensaje de D1, sin el token.
    cliente_sql, _ = _cliente_con(
        [_respuesta({"success": False,
                     "errors": [{"code": 7500,
                                 "message": "no such table: x"}],
                     "result": []})],
        token, cuenta, base,
    )
    try:
        cliente_sql.leer("SELECT * FROM x")
    except ErrorSQL as error:
        if "no such table" not in str(error):
            problemas.append("ErrorSQL no lleva el mensaje de D1")
        if token in str(error):
            problemas.append("el token aparece en el mensaje de ErrorSQL")
    else:
        problemas.append("un success=false no produjo ErrorSQL")

    # g) El DDL tiene las 7 tablas y sus claves primarias.
    if len(DDL_TABLAS) != 7:
        problemas.append("DDL_TABLAS no tiene 7 sentencias")
    for tabla in ESQUEMA:
        if not any(
            ("CREATE TABLE IF NOT EXISTS " + tabla) in ddl
            for ddl in DDL_TABLAS
        ):
            problemas.append("el DDL no crea la tabla " + tabla)
    for tabla, clave in CLAVES_PRIMARIAS.items():
        if len(clave) == 1:
            esperado = clave[0] + " TEXT PRIMARY KEY"
        else:
            esperado = "PRIMARY KEY (" + ", ".join(clave) + ")"
        if not any(esperado in ddl for ddl in DDL_TABLAS):
            problemas.append("el DDL no declara la clave primaria de " + tabla)

    # h) Migracion idempotente de id_corrida_base (D-053), sin red.
    filas_columnas = [
        {"name": nombre} for nombre in ESQUEMA["reporte_diario"][:-1]
    ]
    migrar, llamadas_migrar = _cliente_con(
        [
            _respuesta({"success": True,
                        "result": [{"results": filas_columnas}]}),
            _respuesta({"success": True, "result": []}),
        ],
        token, cuenta, base,
    )
    if not migrar.asegurar_columna_id_corrida_base():
        problemas.append("la migracion no detecto que falta la columna")
    if len(llamadas_migrar) != 2:
        problemas.append("la migracion deberia consultar y hacer un ALTER")
    elif "ALTER TABLE reporte_diario ADD COLUMN id_corrida_base" not in str(
            llamadas_migrar[1]["cuerpo"]):
        problemas.append("la migracion no lanzo el ALTER TABLE esperado")

    ya, llamadas_ya = _cliente_con(
        [_respuesta({"success": True, "result": [{"results": [
            {"name": nombre} for nombre in ESQUEMA["reporte_diario"]
        ]}]})],
        token, cuenta, base,
    )
    if not ya.asegurar_columna_id_corrida_base():
        problemas.append("la migracion con la columna presente deberia dar True")
    if len(llamadas_ya) != 1:
        problemas.append("la segunda pasada de la migracion no debe hacer ALTER")

    return problemas


def _imprimir() -> int:
    problemas = _autoverificar()
    if problemas:
        print("FALLOS en D1: " + str(len(problemas)))
        for problema in problemas:
            print("  - " + problema)
        return 1
    print("D1 OK: URL, cabeceras, troceado, reintentos, errores y DDL de "
          + str(len(DDL_TABLAS)) + " tablas")
    return 0


if __name__ == "__main__":
    sys.exit(_imprimir())
