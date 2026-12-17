# CARRO_DATA_VE 🚗📊

Pipeline de ingeniería de datos para el monitoreo diario del mercado automotriz venezolano, extrayendo datos de ConduceApp.com.

## Visión
Generar un histórico confiable de precios, disponibilidad y calidad de fichas de vehículos en Venezuela, permitiendo análisis de tendencias, detección de anomalías y generación de contenido de mercado.

## Stack Tecnológico (Capa Gratuita)
- **Extracción:** Python 3.12 + GitHub Actions (cron diario a las 06:30 UTC / 02:30 VET)
- **Almacenamiento Crudo (Bronze):** Cloudflare R2 (snapshots crudos inmutables diarios en bucket privado `conduce-raw`)
- **Base de Datos Analítica (Silver/Gold):** Cloudflare D1 (métricas diarias, presencia de vehículos y ventas reales)
- **Publicación:** JSON estáticos (`latest.json`, `history.json`, `health.json`) servidos vía Cloudflare R2 (bucket público `conduce-publico` conectado a `datosve.maryendigital.com`)
- **Monitoreo:** UptimeRobot (alertas por keyword "fallo" en health.json cada 5 minutos)
- **Web:** Cloudflare Worker `carro-data-web-ve` (Workers Assets/Builds) en `datos.maryendigital.com` (repo nuevo y dedicado `mcoderv/CARRO_DATA_WEB_VE`, ver `docs/WEB.md`) consumiendo los JSON públicos

## Estructura del Proyecto
```text
CARRO_DATA_VE/
├── README.md                 # Este archivo: punto de entrada del proyecto
├── .gitignore                # Archivos excluidos de Git (.venv, data/, secrets)
├── docs/                     # Memoria técnica y decisiones de arquitectura
│   ├── PLAN.md               # Visión, objetivos, alcance y metodología
│   ├── DECISIONES.md         # Log fechado de decisiones técnicas con justificación
│   ├── ARQUITECTURA.md       # Diagrama del pipeline y flujo de datos
│   ├── CONTRATO-DATOS.md     # Especificación v1 de latest/history/health.json
│   └── REGLAS-CALIDAD.md     # Catálogo R01-R14 versión v1 con ejemplos reales
├── src/                      # Código fuente del pipeline modular
│   ├── __init__.py
│   ├── config.py             # Constantes: endpoints, umbrales, modelos vigilados
│   ├── entorno.py            # Carga el .env local al importar config.py (D-034)
│   ├── utilidades.py         # Funciones puras compartidas (texto, números, modelos)
│   ├── extracto/             # Cliente API con rate-limit + fuentes (catalog, sale-prices)
│   ├── calidad/              # Reglas R01-R14 como funciones puras + evaluador
│   ├── metricas/             # Agregados diarios, índice de presencia y cambios de precio
│   ├── almacenamiento/       # Adapters para R2 (S3 API) y D1 (REST API)
│   ├── publicacion/          # Generador de latest.json / history.json / health.json
│   └── main.py               # Orquestador idempotente (pieza 13)
├── tests/                    # Suite completa: 16 ficheros, 330 tests, sin red y sin credenciales
├── data/                     # Snapshots crudos locales para desarrollo y pruebas
├── scripts/                  # Scripts auxiliares (uno por tarea, no código de producción)
│   └── verificar_coherencia.py  # Comprueba que los documentos de docs/ sean coherentes
└── .github/workflows/        # Workflow de GitHub Actions
    └── reporte-diario.yml    # Cron 02:30 VET + workflow_dispatch (pieza 15)
```

> Lo marcado como **(pendiente)** todavía NO existe en el repositorio. El estado real, pieza a
> pieza, está en `docs/PENDIENTE.md` (fuente de verdad, D-041).

## Contrato de Datos (v1)
La web consume tres archivos JSON desde `https://datosve.maryendigital.com/publico/`:

| Archivo | Propósito | Actualización |
|---------|-----------|---------------|
| `latest.json` | Reporte completo del último día exitoso | Cada corrida exitosa |
| `history.json` | Serie histórica diaria compacta | Cada corrida exitosa |
| `health.json` | Estado del pipeline para monitoreo | Cada corrida (ok o fallo) |

**Regla de evolución:** aditiva. Se pueden añadir campos nuevos; nunca renombrar ni eliminar dentro de v1. La web ignora campos desconocidos.

## Métricas Diarias
- Total de vehículos activos
- Vehículos sin errores / con errores / con advertencias
- Mediana de precio pedido (solo precios en [$1.000–$500.000])
- Mediana de precio de cierre real (testigo externo)
- Nuevos vs. desaparecidos (vendidos confirmados vs. retirados sin confirmar)
- Cambios de precio (bajadas / subidas)
- Desglose por modelo vigilado: 9 modelos seleccionados (Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer y Chevrolet Optra en `src/config.py`, D-058)

## Reglas de Calidad (`rules_v2`)
14 reglas versionadas (R01–R14) con dos niveles: ERROR (dato imposible/corrupto) y ADVERTENCIA (dato faltante/sospechoso). Un vehículo con ≥1 ERROR cuenta una vez en "con errores". Las reglas se documentan en `docs/REGLAS-CALIDAD.md` y cada reporte guarda la `version_reglas` usada, permitiendo reprocesar el histórico desde los crudos en R2 si las reglas cambian.

El catálogo vigente es `rules_v2`: el techo de R03 se ancla a la fecha del snapshot (D-032, para que reprocesar un crudo dé los mismos veredictos) y R12 exige ids distintos (D-033).

## Cómo Usar (Desarrollo Local)
1. Clona el repositorio.
2. Activa el entorno virtual: `.venv\Scripts\activate`
3. Instala dependencias: `pip install tzdata` (el proyecto **no tiene dependencias externas**: ni `boto3` (D-045) ni `requests` (D-047))
   (`tzdata` es necesario en Windows para que `zoneinfo` resuelva `America/Caracas`; sin él el pipeline usa un offset fijo UTC-4, que también es correcto. `python-dotenv` es opcional: el cargador de `.env` trae un parser propio de respaldo y funciona igual sin él.)
4. Crea el archivo `.env` en la raíz del repositorio con las credenciales locales: `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_D1_DATABASE_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` y, para la CLI de `wrangler`, también `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID`. Está fuera de git y `src/config.py` lo carga solo al importarse.
5. Ejecuta las verificaciones: `python scripts\verificar_todo.py`
   (el pipeline completo ya existe: `src/main.py` es la pieza 13 y se ejecuta como
   `python -m src.main` desde la raíz del repositorio; el workflow que lo dispara es la pieza 15).
6. Los snapshots crudos de prueba se guardan en `data/`.

### Comandos de verificación
```cmd
python scripts\verificar_todo.py
```
Corre los **17 chequeos** del proyecto (los catorce módulos con autoverificación —incluido el orquestador—, el validador del workflow, **la suite completa de tests** y la coherencia de documentos), imprime un resumen y devuelve código de salida `1` si alguno falla, mostrando la salida del que falló. No requiere red ni credenciales.

Desde D-040 el gate incluye las reglas, el evaluador y la suite: antes, una regresión en esas piezas pasaba el control previo al commit y llegaba a producción.

Cada chequeo por separado:

```cmd
python src\config.py
```
Imprime la configuración efectiva y la autoverifica (código de salida 1 si algo no cuadra). También dice de dónde salió cada variable de entorno: el archivo `.env` local o el entorno real.

```cmd
python src\entorno.py
```
Muestra el estado de la carga del `.env` local (ruta, si existe, backend de lectura) y autoverifica el parser y el cargador **sin tocar el entorno real**.

```cmd
python src\metricas\presencia.py
```
Autoverifica la pieza 8 sin red: nuevos, desaparecidos, vendidos frente a retirados y el desglose por modelo vigilado (Corolla y 4Runner).

```cmd
python src\utilidades.py
```
Ejecuta las funciones puras contra casos conocidos, incluido el que motiva la regla de coincidencia de modelos.

```cmd
python src\extracto\cliente_api.py
```
Autoverifica el cliente HTTP sin red y sin esperas reales: reintentos, `Retry-After`, backoff con jitter, pausa por rate-limit, cache local y verificación de esquema. Con `--vivo` hace una petición real a cada endpoint.

```cmd
python src\extracto\fuentes.py
```
Autoverifica `catalogo()` y `ventas()` sin red: que devuelven la respuesta **verbatim** (sin copias ni limpiezas), que las ventas se leen de `data.sales` y no de `data.models`, y que un esquema roto falla con `ErrorEsquema` en vez de devolver ceros.

```cmd
python src\calidad\reglas.py
```
Autoverifica las 14 reglas de calidad, cada una contra su ejemplo real del feed, y la coherencia entre el registro (`REGISTRY`) y las funciones.

```cmd
python src\calidad\evaluador.py
```
Autoverifica el veredicto por vehículo: ok / advertencia / error, y que un vehículo con tres errores cuente **una** vez.

```cmd
python src\metricas\diarias.py
```
Autoverifica los conteos binarios, las dos medianas, `base_mediana` y el desglose por regla, sin red.

```cmd
python -m unittest discover -s tests -v
```
Corre la suite completa (16 ficheros, 330 tests), sin red y sin credenciales.

```cmd
python scripts\verificar_coherencia.py
```
Comprueba que los 5 documentos de `docs/` sean coherentes entre sí: referencias cruzadas, IDs de decisión y de regla, versiones, constantes críticas y campos del contrato contra el esquema D1. Devuelve código de salida 1 si hay discrepancias.

## Producción (GitHub Actions)
La automatización diaria está **configurada** (no verificada a su hora): el workflow
`.github/workflows/reporte-diario.yml` (pieza 15) está pensado para disparar el orquestador
`src/main.py` (pieza 13) todos los días y también a mano:

- El job corre `python -m src.main` **desde la raíz del repositorio** (nunca `python src/main.py`: los módulos se importan como `from src import config`).
- Cron `30 6 * * *` en UTC (06:30 UTC = 02:30 VET; el cron de GitHub Actions se evalúa en UTC, D-007), más `workflow_dispatch` para la reejecución manual.
- Requiere los 5 secrets ya cargados en GitHub: `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_D1_DATABASE_ID`.
- El paso del pipeline **no** lleva `continue-on-error`: si la corrida falla, el job queda rojo y GitHub avisa por email (D-050).
- El gate lo valida antes de cada commit: `python scripts\verificar_workflow.py` (sin PyYAML ni red).

El diseño completo está en `docs/ARQUITECTURA.md` §12. El pipeline **ya corrió en producción** y
la serie publicada en `history.json` tiene **6 días** (del 2026-12-11 al 2026-12-16). La primera
corrida real con D-053 fue el **2026-12-16** (en local): `CORRIDA OK: 2026-12-16 | 4368 vehiculos
| 515 ventas | 2 peticiones`. El último reporte es del **2026-12-16**: **4.368 vehículos**,
`meta.fecha_comparacion = "2026-12-15"`, movimiento 50 nuevos / 56 desaparecidos (1 vendido,
55 retirados), cambios de precio 32 (26 bajadas, 6 subidas). El invariante cuadra:
4.374 (base del 15-dic) + 50 - 56 = 4.368. `health.json` responde `estado: "ok"` con
`fecha_ultimo_reporte: "2026-12-16"`.

La serie de 6 días está recalculada con D-053 tras el reproceso de D-055 (ejecutado el
2026-12-16 con `python -m src.reproceso 2026-12-11 2026-12-12` y ampliado con el mismo módulo a
13, 14 y 15 porque 13 y 15 no cumplían el invariante con las cifras viejas): 11-dic 4.295
(0/0; 0/0), 12-dic 4.293 (35/37; 4/2), 13-dic 4.330 (55/18; 18/1), 14-dic 4.348 (146/128; 33/5),
15-dic 4.374 (90/64; 31/3) y 16-dic 4.368 (50/56; 26/6). `latest.json` y `health.json` no
cambiaron. Ya no hay cifras viejas en la serie.

## Auditoría y Trazabilidad
- Cada snapshot crudo en R2 es inmutable y tiene su SHA-256 registrado en la tabla `corridas` de D1.
- Los días fallidos no generan reporte; el hueco en `history.json` es visible y honesto.
- Si ayer falló, el reporte compara contra el último día exitoso y lo declara en `fecha_comparacion`.
- El manifiesto de cada corrida incluye versión de reglas, versión de pipeline, conteo de peticiones y duración.

## Repositorio
https://github.com/mcoderv/CARRO-DATA-VE — privado, rama `main`.

## Estado del Proyecto
El estado **vive en `docs/PENDIENTE.md`** (fuente de verdad, D-041): la lista pieza a pieza con
su criterio de aceptación. Este README no lo repite para que no se quede viejo.

- **16 de 16 piezas hechas** (consultado el 2026-12-16; D-053 y D-054 aceptadas el 2026-12-16): configuración y entorno, utilidades, cliente HTTP, fuentes, las 14 reglas de calidad, el evaluador, las métricas diarias, la presencia, los cambios de precio, el cliente de R2, el cliente de D1, el módulo de publicación, el orquestador, el workflow de GitHub Actions y la web. D-053 es una decisión, no una pieza.
- **La web está activa** en `https://datos.maryendigital.com/` (repo `mcoderv/CARRO_DATA_WEB_VE`, Cloudflare Worker `carro-data-web-ve`, detalle en `docs/WEB.md`), que consume `latest.json`. P-004 queda resuelta y cerrada por D-055 (reproceso ejecutado y aceptado); P-002 es riesgo aceptado y P-001/P-005 quedan aparcadas.
- **Contrato de datos:** v1 ✅ aprobado (57 campos)
- **Reglas de calidad:** `rules_v2` ✅ aprobadas
- **Esquema D1:** ✅ implementado (7 tablas; el DDL vive en `src/almacenamiento/d1.py`)
- **Fase 1 (documentación):** ✅ cerrada y verificada
- **Fase 2 (código):** ✅ 16 de 16 piezas — 330 tests en verde, gate con 17 chequeos

---
*Proyecto desarrollado bajo principios de Ingeniería de Datos: Idempotencia, Trazabilidad, Evolución Aditiva y Separación Bronze/Silver/Gold.*
*Última actualización de este README: 2026-12-16*
