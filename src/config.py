"""
config.py -- CARRO_DATA_VE

Parametros y constantes del pipeline.

Este modulo NO contiene logica de negocio: solo declara valores y expone
funciones puras derivedas de ellos. Cualquier cosa que alguien quiera cambiar
sin tocar logica vive aqui.

Reglas:
- Las credenciales NO estan en este archivo. Solo se declaran aqui los
  NOMBRES de las variables de entorno; los valores se leen del entorno y
  viajan como Secrets de GitHub.
- Al importarse, este modulo carga el archivo .env local (D-034) para que
  en el PC del dueno baste con tener el archivo. El entorno real siempre
  manda sobre el archivo: un secret de GitHub nunca se pisa.
- Los valores por defecto de este archivo son los aprobados en
  docs/PLAN.md, docs/DECISIONES.md y docs/ARQUITECTURA.md. Si cambias uno,
  actualiza esos documentos y corre `python scripts\\verificar_coherencia.py`.

Ref: docs/ARQUITECTURA.md seccion 9 (CONFIGURACION).
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any, Final

try:  # Ejecucion normal: python -m src.main
    from src import entorno
except ImportError:  # Ejecucion directa: python src\config.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src import entorno

# ---------------------------------------------------------------------------
# Identidad del pipeline
# ---------------------------------------------------------------------------

VERSION_PIPELINE: Final[str] = "1.0.0"
"""Version del codigo. Se graba en cada corrida (tabla `corridas`, health.json)."""

VERSION_REGLAS: Final[str] = "rules_v2"
"""Version del catalogo de reglas de calidad que se graba en cada reporte.

`rules_v2` (2026-12-08, D-032): el techo de R03 se ancla a la FECHA DEL
SNAPSHOT (el dia al que pertenecen los datos) y no a la fecha de ejecucion.
Reprocesar un crudo antiguo reproduce asi los mismos veredictos que dio la
primera vez, y la serie historica no se mueve sola.
"""

CONTRATO_VERSION: Final[int] = 1
"""Version del contrato de datos publicado (docs/CONTRATO-DATOS.md)."""

NOMBRE_PROYECTO: Final[str] = "CARRO_DATA_VE"

# ---------------------------------------------------------------------------
# API de ConduceApp
# ---------------------------------------------------------------------------

API_BASE_URL: Final[str] = "https://conduceapp.com/api/v1"
ENDPOINT_CATALOG: Final[str] = "/landing/catalog"
ENDPOINT_SALE_PRICES: Final[str] = "/landing/sale-prices"

BASE_SITIO: Final[str] = "https://conduceapp.com"
URL_PLANTILLA_FICHA: Final[str] = BASE_SITIO + "/listing/{slug}"
"""La web la usa para enlazar los slugs de ejemplo del bloque `calidad`."""

HTTP_USER_AGENT: Final[str] = (
    f"{NOMBRE_PROYECTO}/{VERSION_PIPELINE} (+{BASE_SITIO})"
)
"""Identificacion educada hacia la API."""

# Campos que la fuente debe traer para que el crudo sea utilizable.
CAMPOS_ESPERADOS_CATALOGO: Final[tuple[str, ...]] = (
    "slug",
    "price",
    "year",
    "brand",
    "model",
    "vehicle_type",
)
CAMPOS_ESPERADOS_VENTAS: Final[tuple[str, ...]] = (
    "slug",
    "price",
    "sold_date",
)

# ---------------------------------------------------------------------------
# Red: timeouts, reintentos y rate limit
# ---------------------------------------------------------------------------

HTTP_TIMEOUT_S: Final[int] = 30
"""Timeout por peticion, en segundos."""

HTTP_REINTENTOS: Final[int] = 3
"""Intentos ADICIONALES tras el primero. 1 peticion + 3 reintentos = 4 intentos."""

HTTP_BACKOFF_BASE_S: Final[float] = 2.0
"""Base del backoff exponencial: 2s, 4s, 8s ..."""

HTTP_BACKOFF_MAX_S: Final[float] = 60.0
"""Tope de la espera entre reintentos."""

HTTP_UMBRAL_RATE_LIMIT: Final[int] = 20
"""Si `x-ratelimit-remaining` baja de este valor, se pausa antes de la
siguiente peticion. Protege el limite de la API en las ventanas de carga."""

# ---------------------------------------------------------------------------
# Tiempo y zona horaria
# ---------------------------------------------------------------------------

TIMEZONE: Final[str] = "America/Caracas"
"""Zona IANA de las fechas de reporte (VET, UTC-4)."""

HORA_CORTE: Final[str] = "02:30"
"""Hora local de la corrida diaria. Equivale a 06:30 UTC."""

OFFSET_VET: Final[timedelta] = timedelta(hours=-4)
"""Fallback si la base de datos de zonas horarias no esta disponible."""


def zona_horaria() -> tzinfo:
    """Devuelve la zona horaria VET.

    En Windows, `zoneinfo` necesita el paquete `tzdata` (no viene con el
    sistema). Si no esta instalado, se cae a un offset fijo de UTC-4, que es
    el valor vigente de Venezuela. Instala con `pip install tzdata` para usar
    la zona IANA completa.
    """
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(TIMEZONE)
    except Exception:
        return timezone(OFFSET_VET, "VET")


def hoy_utc() -> date:
    """Fecha de hoy en hora VET. La fecha de reporte se calcula con esta."""
    return datetime.now(zona_horaria()).date()


# ---------------------------------------------------------------------------
# Reglas de calidad (docs/REGLAS-CALIDAD.md)
# ---------------------------------------------------------------------------

ANIO_MIN: Final[int] = 1900
"""Piso del rango de anos validos (regla R03)."""

ANIO_MAX_OFFSET: Final[int] = 1
"""Margen sobre el ano actual para el techo de anos validos (regla R03).

El techo es DINAMICO: se calcula en cada ejecucion para que el catalogo de
normas no quede obsoleto con el paso de los años.
"""


def anio_max(fecha: date | None = None) -> int:
    """Techo del rango de anos validos: ano actual + ANIO_MAX_OFFSET."""
    base = fecha if fecha is not None else hoy_utc()
    return base.year + ANIO_MAX_OFFSET


class ConfigFechada:
    """Configuracion con el techo de anos anclado a una fecha concreta.

    D-032: el techo de R03 sale de la FECHA DEL SNAPSHOT (el dia al que
    pertenecen los datos), no de la fecha de ejecucion. Asi, reprocesar un
    crudo de hace un mes da exactamente los mismos veredictos que dio la
    primera vez.

    Es un proxy de solo lectura sobre este modulo: todo se reenvia tal cual
    (umbrales de precio, tipos de vehiculo, pais, version de reglas) EXCEPTO
    `anio_max()`, que usa la fecha fijada. Las reglas siguen leyendo los
    umbrales del `cfg` que reciben, asi que D-032 no obligo a tocar ninguna
    regla: solo a pasarle otra vista de la configuracion.
    """

    __slots__ = ("fecha",)

    def __init__(self, fecha: date) -> None:
        self.fecha = fecha

    def anio_max(self, _fecha: date | None = None) -> int:
        """Techo de anos validos anclado a la fecha del snapshot."""
        return self.fecha.year + ANIO_MAX_OFFSET

    def __getattr__(self, nombre: str) -> Any:
        """Todo lo demas se reenvia al modulo de configuracion."""
        try:
            return globals()[nombre]
        except KeyError:
            raise AttributeError(nombre) from None


def config_con_fecha(fecha: date) -> ConfigFechada:
    """Configuracion con el techo de anos anclado a la fecha del snapshot.

    Es la forma de aplicar D-032: el pipeline evalua cada snapshot con su
    propia fecha, no con la del dia en que se ejecuta el reprocesado.
    """
    return ConfigFechada(fecha)


PRECIO_MIN: Final[int] = 1000
"""Piso de precio valido (regla R10). No es $100 porque ConduceApp incluye
alquileres de vehiculos a ~$100, que contaminarian la mediana."""

PRECIO_MAX: Final[int] = 500000
"""Techo de precio valido (regla R10)."""

MODOS_VEHICULO: Final[frozenset[str]] = frozenset({"CAR", "MOTORCYCLE"})
"""Tipos conocidos (regla R13), YA EN FORMA NORMALIZADA (mayusculas).

Se guardan normalizados a proposito. La comparacion siempre es
`normalizar_texto(vehiculo["vehicle_type"]) in MODOS_VEHICULO`: si el
conjunto estuviera en crudo ("car"), la comparacion NUNCA casaria y R13
dispararia sobre TODO el catalogo en vez de avisar de un tipo raro.

`src/utilidades.py` lo comprueba en su autoverificacion, de modo que el
error no puede volver colarse en silencio. Si la fuente anade un tipo, se
anade aqui en mayusculas.
"""

COUNTRY_ID_VENEZUELA: Final[int] = 5
"""Identificador de pais esperado (regla R14)."""

PATRON_ANIO_SLUG: Final[re.Pattern[str]] = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
"""Extrae el ano del slug para compararlo con el campo `year` (regla R11)."""

CARACTERES_HASHTAG: Final[str] = "#"
"""Marcador de version sucia (regla R09, patron P1)."""

LIMITE_EJEMPLOS_POR_REGLA: Final[int] = 3
"""Cuantos slugs de ejemplo se guardan por regla en el reporte."""

# ---------------------------------------------------------------------------
# Modelos vigilados
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ModeloVigilado:
    """Un modelo con desglose propio en el reporte.

    La coincidencia con la fuente es por IGUALDAD normalizada, nunca por
    subcadena (ver `src/utilidades.py`, funcion `coincide_modelo`).

    Revision 2026-12-17 sobre el catalogo publico real (4.397 fichas): la
    lista queda en 9 modelos, los 6 primeros por fichas activas mas
    Chevrolet Aveo, Ford Explorer y Chevrolet Optra (D-058, revision de
    D-056). La
    igualdad normalizada separa los modelos cercanos: "Corolla" tiene 314
    fichas y "Corolla Cross" 114, y son modelos distintos (Corolla Cross
    queda fuera del conteo de Corolla). Lo mismo aplica a Land Cruiser
    Prado/200/70 Series, Explorer Sport/platinum/Sport Trac, Yaris
    Cross/Sedan/iA, Grand Cherokee L, Silverado LTD y GR Corolla. Optra
    aparece como model exacto "Optra" (27 fichas): no necesita alias.

    Los alias permiten admitir formas alternativas declaradas de forma
    explicita, sin habilitar subcadenas; hoy ningun modelo seleccionado los
    usa.
    """

    marca: str
    modelo: str
    alias: tuple[str, ...] = ()

    @property
    def formas(self) -> tuple[str, ...]:
        """Formas aceptadas para este modelo, incluyendo los alias."""
        return (self.modelo,) + self.alias


MODELOS_VIGILADOS: Final[tuple[ModeloVigilado, ...]] = (
    ModeloVigilado("Toyota", "Corolla"),
    ModeloVigilado("Toyota", "4Runner"),
    ModeloVigilado("Toyota", "Fortuner"),
    ModeloVigilado("Toyota", "Land Cruiser"),
    ModeloVigilado("Toyota", "Corolla Cross"),
    ModeloVigilado("Toyota", "Hilux"),
    ModeloVigilado("Chevrolet", "Aveo"),
    ModeloVigilado("Ford", "Explorer"),
    ModeloVigilado("Chevrolet", "Optra"),
)
"""Modelos seleccionados con desglose propio en el reporte (revision
2026-12-17: 9 modelos en orden descendente por fichas activas medidas
sobre 4.397 fichas del catalogo publico: Corolla 314, 4Runner 298,
Fortuner 213, Land Cruiser 160, Corolla Cross 114, Hilux 107, Aveo 93,
Explorer 84, Optra 27; suma 1.410). Anadir uno aqui es cambiar una
constante: la tabla `metricas_modelo` ya es generica.

La coincidencia es por igualdad normalizada, sin alias ni subcadenas: los
modelos cercanos quedan fuera (Corolla Cross no suma en Corolla; tampoco
Land Cruiser Prado/200/70 Series en Land Cruiser, Explorer
Sport/platinum/Sport Trac en Explorer ni GR Corolla en Corolla)."""

# ---------------------------------------------------------------------------
# Almacenamiento: Cloudflare R2
# ---------------------------------------------------------------------------

R2_BUCKET_RAW: Final[str] = "conduce-raw"
"""Bucket PRIVADO: snapshots crudos inmutables."""

R2_BUCKET_PUBLICO: Final[str] = "conduce-publico"
"""Bucket PUBLICO: solo los tres JSON. Conectado al dominio propio."""

R2_PREFIJO_CRUDO: Final[str] = "raw/"
R2_PREFIJO_PUBLICO: Final[str] = "publico/"

R2_ENDPOINT_TEMPLATE: Final[str] = "https://{account_id}.r2.cloudflarestorage.com"
"""Plantilla del endpoint S3. El account_id viene del entorno."""

# ---------------------------------------------------------------------------
# Almacenamiento: Cloudflare D1
# ---------------------------------------------------------------------------

D1_API_BASE: Final[str] = (
    "https://api.cloudflare.com/client/v4/accounts/{account_id}"
    "/d1/database/{database_id}"
)

D1_BATCH_SIZE: Final[int] = 200
"""Filas por lote al escribir. 3.700 filas en 19 peticiones, no 3.700."""

# ---------------------------------------------------------------------------
# Publicacion
# ---------------------------------------------------------------------------

DOMINIO_PUBLICO: Final[str] = "https://datosve.maryendigital.com/publico/"
ORIGENES_CORS: Final[tuple[str, ...]] = (
    "https://maryendigital.com",
    "https://www.maryendigital.com",
    "https://datos.maryendigital.com",
)
"""Origenes CORS que puede usar la web para leer los JSON publicos.

Incluye los dos origenes medidos el 2026-12-09 en el bucket
`conduce-publico` (D-039, cierra P-007) y el origen de la web nueva
`https://datos.maryendigital.com` (D-051, D-054). El bucket se amplia a
mano con `wrangler`; hasta que el owner lo aplique, la web fallara el
fetch por CORS aunque la constante ya lo declare.

Es una constante DECLARATIVA: ningun codigo la consume, porque ningun paso
del pipeline configura el bucket (eso se hace a mano con wrangler). Si el
CORS del bucket cambia, hay que cambiarlo aqui en la misma pasada."""

NOMBRE_ARCHIVO_LATEST: Final[str] = "latest.json"
NOMBRE_ARCHIVO_HISTORY: Final[str] = "history.json"
NOMBRE_ARCHIVO_HEALTH: Final[str] = "health.json"

NOMBRE_ARCHIVOS: Final[dict[str, str]] = {
    "latest": NOMBRE_ARCHIVO_LATEST,
    "history": NOMBRE_ARCHIVO_HISTORY,
    "health": NOMBRE_ARCHIVO_HEALTH,
}

HORAS_AVISO_DESACTUALIZADO: Final[int] = 48
"""Si `fecha_reporte` supera estas horas, la web avisa en vez de fingir
frescura. Regla de honestidad visual."""

# ---------------------------------------------------------------------------
# Caché de extraccion (SOLO local)
# ---------------------------------------------------------------------------

DIR_CACHE: Final[str] = "data/cache"
"""Carpeta de cache. Solo se usa en desarrollo local."""

HORAS_CACHE_LISTADOS: Final[int] = 6
"""TTL de la cache para catálogos y listados."""

HORAS_CACHE_FICHAS: Final[int] = 24
"""TTL de la cache para fichas individuales."""

CACHE_HABILITADA_POR_DEFECTO: Final[bool] = True
"""Valor por defecto de la cache en desarrollo local."""


def en_github_actions() -> bool:
    """True si el proceso corre dentro de GitHub Actions."""
    return os.environ.get("GITHUB_ACTIONS", "").lower() == "true"


def cache_habilitada() -> bool:
    """Decide si la cache de extraccion esta activa.

    Decision tomada por el usuario (DECISIONES.md, D-026): la cache existe
    SOLO en desarrollo local para poder depurar y reanudar una corrida
    interrumpida. En GitHub Actions se desactiva porque en el cron diario
    solo interesa el dato fresco, y un archivo de cache en el runner anade
    estado que confunde el diagnostico de fallos.

    Se puede forzar con la variable de entorno CACHE_HABILITADA=1|0.
    """
    forcible = os.environ.get("CACHE_HABILITADA")
    if forcible is not None:
        return forcible.strip().lower() in {"1", "true", "yes", "si"}
    if en_github_actions():
        return False
    return CACHE_HABILITADA_POR_DEFECTO


# ---------------------------------------------------------------------------
# Nombres de variables de entorno (NO son secretos: solo los nombres)
# ---------------------------------------------------------------------------

ENV_R2_ACCESS_KEY_ID: Final[str] = "R2_ACCESS_KEY_ID"
ENV_R2_SECRET_ACCESS_KEY: Final[str] = "R2_SECRET_ACCESS_KEY"
ENV_CF_ACCOUNT_ID: Final[str] = "CF_ACCOUNT_ID"
ENV_CF_API_TOKEN: Final[str] = "CF_API_TOKEN"
ENV_CF_D1_DATABASE_ID: Final[str] = "CF_D1_DATABASE_ID"

VARIABLES_ENTORNO: Final[tuple[str, ...]] = (
    ENV_R2_ACCESS_KEY_ID,
    ENV_R2_SECRET_ACCESS_KEY,
    ENV_CF_ACCOUNT_ID,
    ENV_CF_API_TOKEN,
    ENV_CF_D1_DATABASE_ID,
)
"""Las 5 variables que el pipeline necesita en produccion."""


CARGA_ENTORNO: entorno.ResultadoCarga = entorno.cargar_env()
"""Estado de la carga del .env local al importar este modulo (D-034).

Se ejecuta al importar: por eso, en el PC del dueno basta con dejar el
archivo .env en la raiz del repositorio para que las 5 variables existan en
os.environ. En GitHub Actions no hay archivo y esto no hace nada.
"""


# ---------------------------------------------------------------------------
# Auto-verificacion: `python src\\config.py`
# ---------------------------------------------------------------------------

def _autoverificar() -> list[str]:
    """Comprueba que la configuracion sea coherente consigo misma.

    Devuelve la lista de problemas encontrados (vacia si todo esta bien).
    """
    problemas: list[str] = []

    if PRECIO_MIN >= PRECIO_MAX:
        problemas.append(
            f"PRECIO_MIN ({PRECIO_MIN}) debe ser menor que PRECIO_MAX ({PRECIO_MAX})"
        )
    if ANIO_MIN >= anio_max():
        problemas.append(
            f"ANIO_MIN ({ANIO_MIN}) debe ser menor que anio_max() ({anio_max()})"
        )
    if not MODELOS_VIGILADOS:
        problemas.append("MODELOS_VIGILADOS esta vacio")
    else:
        vistos: set[tuple[str, str]] = set()
        for vigilado in MODELOS_VIGILADOS:
            if not vigilado.marca.strip() or not vigilado.modelo.strip():
                problemas.append("Hay un modelo vigilado con marca o modelo vacio")
            clave = (vigilado.marca.upper(), vigilado.modelo.upper())
            if clave in vistos:
                problemas.append(f"Modelo vigilado duplicado: {vigilado.marca} {vigilado.modelo}")
            vistos.add(clave)
            if not vigilado.alias:
                continue
            for alias in vigilado.alias:
                if alias.upper() == vigilado.modelo.upper():
                    problemas.append(
                        f"El alias '{alias}' de {vigilado.modelo} esta de mas: "
                        "ya es el nombre principal"
                    )
    if HTTP_REINTENTOS < 0:
        problemas.append("HTTP_REINTENTOS no puede ser negativo")
    if D1_BATCH_SIZE < 1:
        problemas.append("D1_BATCH_SIZE debe ser al menos 1")
    if LIMITE_EJEMPLOS_POR_REGLA < 1:
        problemas.append("LIMITE_EJEMPLOS_POR_REGLA debe ser al menos 1")
    if not R2_BUCKET_RAW or not R2_BUCKET_PUBLICO:
        problemas.append("Falta el nombre de algun bucket de R2")
    if R2_BUCKET_RAW == R2_BUCKET_PUBLICO:
        problemas.append(
            "Los buckets de R2 deben ser distintos: el crudo es privado "
            "(DECISIONES.md, D-001)"
        )
    if not ORIGENES_CORS:
        problemas.append("ORIGENES_CORS esta vacio")
    if not CONTRATO_VERSION or CONTRATO_VERSION < 1:
        problemas.append("CONTRATO_VERSION debe ser un entero >= 1")
    if not VERSION_REGLAS:
        problemas.append("VERSION_REGLAS esta vacio")

    # D-032: el techo anclado a la fecha del snapshot.
    techo_fijado = config_con_fecha(date(2026, 6, 15)).anio_max()
    if techo_fijado != 2026 + ANIO_MAX_OFFSET:
        problemas.append(
            f"el techo anclado deberia ser {2026 + ANIO_MAX_OFFSET}, "
            f"es {techo_fijado}"
        )
    if config_con_fecha(date(2020, 6, 15)).anio_max() != 2020 + ANIO_MAX_OFFSET:
        problemas.append("el techo anclado no usa la fecha fijada")
    vista = ConfigFechada(date(2026, 6, 15))
    for nombre in ("ANIO_MIN", "PRECIO_MIN", "PRECIO_MAX", "MODOS_VEHICULO",
                   "COUNTRY_ID_VENEZUELA", "VERSION_REGLAS"):
        if getattr(vista, nombre) != globals()[nombre]:
            problemas.append(f"ConfigFechada no reenvia {nombre} al modulo")

    return problemas


def _imprimir() -> int:
    """Muestra la configuracion efectiva y devuelve el codigo de salida."""
    print("=" * 66)
    print(f" {NOMBRE_PROYECTO} -- configuracion efectiva")
    print("=" * 66)

    grupos = [
        ("Identidad", [
            ("VERSION_PIPELINE", VERSION_PIPELINE),
            ("VERSION_REGLAS", VERSION_REGLAS),
            ("CONTRATO_VERSION", CONTRATO_VERSION),
        ]),
        ("API", [
            ("API_BASE_URL", API_BASE_URL),
            ("ENDPOINT_CATALOG", ENDPOINT_CATALOG),
            ("ENDPOINT_SALE_PRICES", ENDPOINT_SALE_PRICES),
        ]),
        ("Tiempo", [
            ("TIMEZONE", TIMEZONE),
            ("HORA_CORTE", f"{HORA_CORTE} VET (06:30 UTC)"),
            ("Fecha de hoy en VET", str(hoy_utc())),
            ("anio_max()", str(anio_max())),
        ]),
        ("Reglas", [
            ("ANIO_MIN", ANIO_MIN),
            ("PRECIO_MIN", PRECIO_MIN),
            ("PRECIO_MAX", PRECIO_MAX),
            ("MODOS_VEHICULO", ", ".join(sorted(MODOS_VEHICULO))),
            ("COUNTRY_ID_VENEZUELA", COUNTRY_ID_VENEZUELA),
        ]),
        ("Modelos vigilados", [
            (f"{v.marca} {v.modelo}", ", ".join(v.alias) if v.alias else "")
            for v in MODELOS_VIGILADOS
        ]),
        ("Almacenamiento", [
            ("R2_BUCKET_RAW (privado)", R2_BUCKET_RAW),
            ("R2_BUCKET_PUBLICO", R2_BUCKET_PUBLICO),
            ("D1_BATCH_SIZE", D1_BATCH_SIZE),
        ]),
        ("Publicacion", [
            ("DOMINIO_PUBLICO", DOMINIO_PUBLICO),
            ("CORS", ", ".join(ORIGENES_CORS)),
            ("Archivos", ", ".join(NOMBRE_ARCHIVOS.values())),
        ]),
        ("Red", [
            ("HTTP_TIMEOUT_S", HTTP_TIMEOUT_S),
            ("HTTP_REINTENTOS", HTTP_REINTENTOS),
            ("HTTP_UMBRAL_RATE_LIMIT", HTTP_UMBRAL_RATE_LIMIT),
        ]),
        ("Cache", [
            ("Habilitada", str(cache_habilitada())),
            ("Motivo", "GitHub Actions" if en_github_actions() else "desarrollo local"),
            ("DIR_CACHE", DIR_CACHE),
            ("TTL listados (h)", HORAS_CACHE_LISTADOS),
            ("TTL fichas (h)", HORAS_CACHE_FICHAS),
        ]),
    ]

    for titulo, filas in grupos:
        print("")
        print(f"-- {titulo} --")
        for clave, valor in filas:
            if valor == "":
                print(f"   {clave}")
            else:
                print(f"   {clave:<28} {valor}")

    print("")
    print("-- Entorno --")
    print(f"   {'GitHub Actions':<28} {en_github_actions()}")
    print(f"   {'Archivo .env':<28} {CARGA_ENTORNO.ruta}")
    print(f"   {'Estado del archivo':<28} "
          f"{'existe' if CARGA_ENTORNO.existe else 'no existe'}")
    print(f"   {'Backend de lectura':<28} {CARGA_ENTORNO.backend}")
    faltantes: list[str] = []
    for variable in VARIABLES_ENTORNO:
        if not os.environ.get(variable):
            faltantes.append(variable)
            continue
        origen = CARGA_ENTORNO.origen_de(variable) or entorno.ORIGEN_ENTORNO
        print(f"   {variable:<28} presente ({origen})")
    if faltantes:
        print(f"   {'Secrets faltantes':<28} {', '.join(faltantes)}")
    else:
        print(f"   {'Secrets faltantes':<28} (ninguno)")

    problemas = _autoverificar()
    print("")
    print("=" * 66)
    if problemas:
        print(f" CONFIG INVALIDA -- {len(problemas)} problema(s):")
        for p in problemas:
            print(f"   - {p}")
        print("=" * 66)
        return 1
    print(" CONFIG OK -- la configuracion es coherente consigo misma")
    print("=" * 66)
    return 0


if __name__ == "__main__":
    raise SystemExit(_imprimir())
