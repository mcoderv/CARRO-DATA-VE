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
- **Web:** Cloudflare Pages (maryendigital.com) consumiendo los JSON públicos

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
│   ├── REGLAS-CALIDAD.md     # Catálogo R01-R14 (rules_v2) con ejemplos reales
│   ├── TRAMPAS-DE-DATOS.md   # Trampas medidas de esta fuente
│   ├── ESTADO.md             # Fuente de verdad del estado (D-037)
│   ├── PENDIENTE.md          # Qué falta, en qué orden y quién lo hace
│   └── HANDOVER-IA.md        # Manual de traspaso para otra IA
├── src/                      # Código fuente del pipeline modular
│   ├── __init__.py
│   ├── config.py             # Constantes: endpoints, umbrales, modelos vigilados
│   ├── entorno.py            # Carga el .env local al importar config.py (D-034)
│   ├── utilidades.py         # Funciones puras compartidas (texto, números, modelos)
│   ├── extracto/             # Cliente API con rate-limit + fuentes (catalog, sale-prices)
│   ├── calidad/              # Reglas R01-R14 como funciones puras + evaluador
│   ├── metricas/             # Agregados diarios + índice de presencia
│   ├── almacenamiento/       # [PENDIENTE] Adapters para R2 (S3 API) y D1 (REST API)
│   ├── publicacion/          # [PENDIENTE] Generador de latest.json / history.json / health.json
│   └── main.py               # [PENDIENTE] Orquestador idempotente
├── tests/                    # Pruebas unitarias (sin red ni credenciales)
├── data/                     # Snapshots crudos locales para desarrollo y pruebas
├── scripts/                  # Scripts auxiliares (uno por tarea, no código de producción)
│   ├── verificar_coherencia.py  # Comprueba que los documentos de docs/ sean coherentes
│   └── verificar_todo.py        # Corredor: los 11 chequeos en un solo comando
└── .github/workflows/
    └── reporte-diario.yml    # [PENDIENTE] Workflow: schedule 02:30 VET + workflow_dispatch
```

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
- Desglose por modelo vigilado: Toyota Corolla y Toyota 4Runner

## Reglas de Calidad (catálogo `rules_v2`)
14 reglas versionadas (R01–R14) con dos niveles: ERROR (dato imposible/corrupto) y ADVERTENCIA (dato faltante/sospechoso). Un vehículo con ≥1 ERROR cuenta una vez en "con errores". Las reglas se documentan en `docs/REGLAS-CALIDAD.md` y cada reporte guarda la `version_reglas` usada, permitiendo reprocesar el histórico desde los crudos en R2 si las reglas cambian.

## Cómo Usar (Desarrollo Local)
1. Clona el repositorio.
2. Activa el entorno virtual: `.venv\Scripts\activate`
3. Instala dependencias: `pip install boto3 requests tzdata python-dotenv`
   (`tzdata` es necesario en Windows para que `zoneinfo` resuelva `America/Caracas`; sin él el pipeline usa un offset fijo UTC-4, que también es correcto. `python-dotenv` es opcional: el cargador de `.env` trae un parser propio de respaldo y funciona igual sin él.)
4. Crea el archivo `.env` en la raíz del repositorio con las credenciales locales: `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_D1_DATABASE_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` y, para la CLI de `wrangler`, también `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID`. Está fuera de git y `src/config.py` lo carga solo al importarse.
5. Ejecuta el pipeline: `python -m src.main`
6. Los snapshots crudos de prueba se guardan en `data/`.

### Comandos de verificación
```cmd
python scripts\verificar_todo.py
```
Corre los once chequeos del proyecto (configuración, entorno, utilidades, cliente HTTP, fuentes, reglas, evaluador, métricas, presencia, suite de pruebas y coherencia de documentos), imprime un resumen y devuelve código de salida `1` si alguno falla, mostrando la salida del que falló. No requiere red ni credenciales.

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
python src\calidad\reglas.py
```
Autoverifica el catálogo: las 14 reglas, sus niveles (8 ERROR, 6 ADVERTENCIA) y la versión vigente (`rules_v2`).

```cmd
python src\calidad\evaluador.py
```
Autoverifica el veredicto por vehículo: que 3 errores en un mismo vehículo cuenten **una** vez y que R02 y R12 se apliquen por lote.

```cmd
python src\metricas\diarias.py
```
Autoverifica los conteos binarios, las dos medianas y el desglose por regla, sin red.

```cmd
python -m unittest discover -s tests -v
```
Corre las 129 pruebas unitarias. No necesitan red ni credenciales, y es uno de los 11 chequeos del gate.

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
python scripts\verificar_coherencia.py
```
Comprueba que los 5 documentos de la Fase 1 en `docs/` y `AGENTS.md` sean coherentes entre sí: referencias cruzadas, IDs de decisión y de regla, versiones, constantes críticas y campos del contrato contra el esquema D1. Devuelve código de salida 1 si hay discrepancias.

## Producción (GitHub Actions)
El workflow `reporte-diario.yml` se ejecuta automáticamente a las 02:30 VET (06:30 UTC) diariamente. También puede dispararse manualmente desde la pestaña Actions del repositorio. Requiere 5 secrets configurados en GitHub: `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_D1_DATABASE_ID`.

## Auditoría y Trazabilidad
- Cada snapshot crudo en R2 es inmutable y tiene su SHA-256 registrado en la tabla `corridas` de D1.
- Los días fallidos no generan reporte; el hueco en `history.json` es visible y honesto.
- Si ayer falló, el reporte compara contra el último día exitoso y lo declara en `fecha_comparacion`.
- El manifiesto de cada corrida incluye versión de reglas, versión de pipeline, conteo de peticiones y duración.

## Repositorio
https://github.com/mcoderv/CARRO-DATA-VE — privado, rama `main`.

## Estado del Proyecto
- **Contrato de datos:** v1 ✅ aprobado
- **Reglas de calidad:** catálogo `rules_v2` ✅ congelado
- **Esquema D1:** ✅ diseñado (6 tablas + 1 opcional)
- **Workflow:** ✅ diseñado
- **Fase 1 (documentación):** ✅ cerrada y verificada
- **Fase 2 (código):** 🚧 en curso

**El estado vive en `docs/ESTADO.md`** (D-037): cuántas piezas hay hechas, qué falta y qué se ha
medido sobre la fuente real. Este README lo referencia en vez de repetir las cifras.

---
*Proyecto desarrollado bajo principios de Ingeniería de Datos: Idempotencia, Trazabilidad, Evolución Aditiva y Separación Bronze/Silver/Gold.*
*Última actualización de este README: 2026-12-09*
