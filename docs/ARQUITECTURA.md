# ARQUITECTURA DEL PIPELINE — CARRO_DATA_VE 🏗️

**Versión:** 1.0  
**Fecha:** 2026-12-01  
**Estado:** En ejecución - Fase 1 (Documentación)  
**Propietario:** Maryen Digital  
**Ingeniero/Auditor:** Qwen3.8  
**Documentos relacionados:** `docs/PLAN.md`, `docs/DECISIONES.md`, `docs/CONTRATO-DATOS.md`, `docs/REGLAS-CALIDAD.md`

---

## 1. PROPÓSITO Y AUDIENCIA

Este documento es la **referencia técnica de construcción**: describe cómo está partido el sistema, qué hace cada módulo, en qué orden se ejecuta una corrida, qué se escribe en cada almacén y qué pasa cuando algo falla.

**Audiencia:**
- La IA o el desarrollador que escriba el código (implementación sin ambigüedad).
- El usuario administrador, para entender el flujo y auditar el resultado.
- El auditor, para verificar que el código cumple lo aprobado.

**Contrato de datos implementado:** `v1` (evolución aditiva, ver `docs/CONTRATO-DATOS.md`).

**Relación con los demás documentos:**

| Documento | Responde a | Relación con este |
|---|---|---|
| `PLAN.md` | Qué y por qué (visión, alcance, objetivos) | Define el marco; aquí está el "cómo" |
| `DECISIONES.md` | Por qué cada opción | Justifica cada pieza descrita aquí |
| `CONTRATO-DATOS.md` | Qué campos exactos ve la web | Este define el schema de D1; el contrato define el JSON |
| `REGLAS-CALIDAD.md` | Qué detecta R01-R14 | Aquí se dice dónde se ejecutan y cómo se reportan |

---

## 2. PRINCIPIOS ARQUITECTÓNICOS

Cuatro reglas gobiernan todo el diseño. Si una implementación las contradice, está mal.

1. **Idempotencia por fecha.** La fecha de reporte (hora venezolana) es la clave. Reejecutar el mismo día reemplaza; nunca duplica.
2. **Inmutabilidad del crudo.** Lo que devuelve la API se guarda tal cual, con su SHA-256. Nada se edita jamás. Si una regla cambia, se reprocesa desde el crudo.
3. **Honestidad del histórico.** Un día fallido no genera reporte. El hueco en la serie es visible y no se rellena con ceros falsos.
4. **Additive evolution.** El contrato de datos v1 solo añade campos. Nunca se renombra ni se elimina nada dentro de una versión mayor.

**Corolario operativo:** si la extracción falla, **no se toca** ni la presencia ni el reporte. Un fallo parcial no puede contaminar el histórico.

---

## 3. VISTA GENERAL DEL SISTEMA

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  GITHUB ACTIONS  ·  reporte-diario.yml                                     │
│  cron "30 6 * * *"  (06:30 UTC = 02:30 VET)  ·  timeout 15 min            │
│  disparadores: schedule + workflow_dispatch (idempotente)                  │
└────────────────────────────────────────────────────────────────────────────┘
                                      │                                       
                                      ▼                                       
┌────────────────────────────────────────────────────────────────────────────┐
│  src/main.py  ·  ORQUESTADOR IDEMPOTENTE                                   │
│                                                                            │
│   1. iniciar corrida         → D1.corridas (estado=iniciando)              │
│   2. extraer 2 endpoints      → ConduceApp API (GET, 2 peticiones)         │
│   3. archivar crudo inmutable → R2 conduce-raw + SHA-256                   │
│   4. evaluar R01-R14          → rules_v2 · veredicto por vehículo          │
│   5. calcular métricas        → diario + presencia + cambios de precio     │
│   6. escribir en D1           → 7 tablas, escrituras por lotes             │
│   7. publicar 3 JSON          → R2 conduce-publico (dominio propio)        │
│   8. cerrar corrida           → estado=ok | fallo + health.json            │
└────────────────────────────────────────────────────────────────────────────┘
                                      │                                       
                                      ▼                                       
┌────────────────────────────┐  ┌────────────────────┐  ┌────────────────────┐
│  BRONZE · R2 privado       │  │  SILVER/GOLD · D1  │  │  PUBLICACIÓN · R2  │
│  conduce-raw               │  │  7 tablas SQL      │  │  conduce-publico   │
│  raw/catalogo/<fecha>/<id>  │  │  presencia + ventas│  │  publico/*.json    │
│  raw/ventas/<fecha>/<id>    │  │  reglas + calidad  │  │  (3 archivos)      │
│  (inmutable, diario)       │  │  (agregados/día)   │  │  (dominio web)     │
└────────────────────────────┘  └────────────────────┘  └────────────────────┘
                                      │                                       
                                      ▼                                       
┌────────────────────────────────────────────────────────────────────────────┐
│  CONSUMIDORES                                                              │
│  · datos.maryendigital.com  (Cloudflare Pages, repo nuevo)                 │
│  · datosve.maryendigital.com  (dominio público de R2)                      │
│  · UptimeRobot  (monitor keyword cada 5 min)                               │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. STACK TECNOLÓGICO

| Capa | Tecnología | Propósito | Límite gratuito | Uso estimado |
|------|-----------|-----------|-----------------|--------------|
| Orquestación | GitHub Actions (repo privado) | Cron diario + reejecución manual | 2.000 min/mes | ~60 min/mes |
| Ejecución | Python 3.12 | Pipeline completo | N/A | ~2 min/corrida |
| HTTP | `urllib` (stdlib) | Cliente con rate-limit (D-029) | N/A | 2 GET/día |
| Almacenamiento crudo | Cloudflare R2 (`conduce-raw`) | Snapshots inmutables | 10 GB | <1 GB/año |
| Base analítica | Cloudflare D1 | Métricas, presencia, ventas | 500 MB/DB, 100k writes/día | ~3.700 writes/día |
| Publicación | Cloudflare R2 (`conduce-publico`) | 3 JSON para la web | 10 GB, egress gratis | <1 MB |
| Web | Cloudflare Worker `carro-data-web-ve` | `datos.maryendigital.com` (repo `mcoderv/CARRO_DATA_WEB_VE`, ver `docs/WEB.md`) | Ilimitado | N/A |
| Monitoreo | UptimeRobot | Alertas de fallo | 50 monitores, 5 min | 1 monitor |
| Dominios | Cloudflare DNS | `datosve.maryendigital.com` | Gratuito | N/A |

**Dependencias de Python (ninguna):** el proyecto usa **solo la librería estándar**. El cliente
HTTP usa `urllib` (D-029); el cliente de R2 firma AWS Signature V4 con `hmac` + `hashlib`, sin
`boto3` (D-045). `requests` tampoco hace falta para el cliente de D1 (D-047): los tres
clientes hablan con la API por REST usando `urllib`.

---

## 5. MAPA DE MÓDULOS

```
CARRO_DATA_VE/
├── src/
│   ├── __init__.py
│   ├── config.py                  Constantes y parámetros del pipeline
│   ├── entorno.py                 Carga el `.env` local (el entorno real manda)
│   ├── utilidades.py              Funciones puras compartidas (texto, números, modelos)
│   ├── main.py                    Orquestador idempotente
│   ├── reproceso.py               Reproceso puntual desde crudos de R2 (D-055)
│   ├── extracto/
│   │   ├── __init__.py
│   │   ├── cliente_api.py         Cliente HTTP: rate-limit, reintentos, timeout
│   │   └── fuentes.py             catalogo() y ventas() → verbatim, sin transformar
│   ├── calidad/
│   │   ├── __init__.py
│   │   ├── reglas.py              R01-R14 como funciones puras + REGISTRY
│   │   └── evaluador.py           Veredicto por vehículo (ok/advertencia/error)
│   ├── metricas/
│   │   ├── __init__.py
│   │   ├── diarias.py             Total, mediana, binario sin/con errores, base_mediana
│   │   ├── presencia.py            Nuevos, desaparecidos, cruce con ventas
│   │   └── cambios_precio.py       Bajadas y subidas frente a la última vista
│   ├── almacenamiento/
│   │   ├── __init__.py
│   │   ├── r2.py                  (HECHO) Sube crudos, publica JSON (API S3, sin boto3)
│   │   └── d1.py                  (HECHO) Lee/escribe D1 por REST, con lotes (sin requests)
│   └── publicacion/               (HECHO)
│       ├── __init__.py
│       └── reporte.py             (HECHO) Arma latest.json / history.json / health.json (puro)
├── tests/
│   ├── test_reglas.py             Un caso por regla, con ejemplos reales
│   ├── test_evaluador.py          Veredicto por vehículo y reglas de lote
│   ├── test_metricas_diarias.py   Conteos, medianas, base_mediana y desglose por regla
│   ├── test_metricas_presencia.py Nuevos, desaparecidos y desglose por modelo
│   ├── test_entorno.py            Carga del .env local
│   ├── test_config.py             Configuración, incluida la caché apagada en CI
│   ├── test_extraccion.py           Cliente HTTP y fuentes, sin red
│   ├── test_cambios_precio.py     Bajadas y subidas frente a la última vista
│   ├── test_almacenamiento_r2.py  Cliente de R2: claves, SHA-256, firma V4 y PUT, sin red
│   ├── test_almacenamiento_d1.py  Cliente de D1: lotes, reintentos y DDL, sin red
│   └── test_publicacion_reporte.py Los 3 JSON del contrato v1 y sus invariantes, sin red
├── data/                          Snapshots crudos locales (pruebas, no se versiona)
├── scripts/                       Utilidades (verificación del proyecto)
└── .github/workflows/             (HECHO)
    └── reporte-diario.yml         (HECHO) Cron `30 6 * * *` (02:30 VET) + workflow_dispatch
```

> **Corrección (2026-12-03):** la línea de `fuentes.py` en este mapa tenía una palabra
> equivocada (decía que sus dos funciones devolvían los datos *normalizados*). Era una línea mal
> redactada y contradecía lo que el propio documento establece más abajo:
> `fuentes.py` devuelve la respuesta de la API **verbatim, sin transformar**. La regla viene de
> `PLAN.md` ("archivar verbatim en capa Bronze, filtrar en análisis"), de `DECISIONES.md` **D-022**
> y **D-004**, de la tabla de responsabilidades de esta misma sección y de `AGENTS.md` regla 3.
> La normalización ocurre más adelante, en la capa Silver, nunca en la extracción.

### Responsabilidad por módulo

| Módulo | Entrada | Salida | Responsabilidad | No debe hacer |
|---|---|---|---|---|
| `config.py` | — | Constantes | Endpoints, zona horaria, umbrales, modelos vigilados, versiones, nombres de bucket | Ninguna lógica de negocio |
| `entorno.py` | Archivo `.env` | Variables en `os.environ` | Cargar el `.env` local; el entorno real manda sobre el archivo | No leer ni escribir secretos; no llama a la red |
| `utilidades.py` | — | Texto normalizado, número, mediana, coincidencia de modelo, año del slug | Funciones puras compartidas por `calidad` y `metricas` | No sabe de reglas ni de mercado: solo compara |
| `extracto/cliente_api.py` | URL | `Response` | GET con timeout, reintentos, backoff, lectura de `x-ratelimit-remaining`, caché en disco | Interpretar datos |
| `extracto/fuentes.py` | — | `list[dict]` | `catalogo()` y `ventas()`; devolver **verbatim** lo que da la API | Limpiar ni transformar datos |
| `calidad/reglas.py` | Vehículo | Lista de códigos | Cada regla es una **función pura**: `(vehiculo, config) -> bool o lista de hallazgos` | Escribir en disco o red |
| `calidad/evaluador.py` | Vehículo | Veredicto | Aplica el registro de reglas y clasifica: ok / advertencia / error | Contar ni agregar |
| `metricas/diarias.py` | Veredictos | Agregados | Total, `sin_errores`, `con_errores`, `con_advertencias`, medianas | Conocer el esquema de D1 |
| `metricas/presencia.py` | Catálogo de hoy + catálogo de ayer + ventas | Presencia | Nuevos, desaparecidos, vendidos/retirados, por modelo vigilado | Escribir en D1 o leer de D1 (`src/almacenamiento/d1.py`) |
| `metricas/cambios_precio.py` | Catálogo + D1 | Eventos | Cambios frente al último precio conocido | — |
| `almacenamiento/r2.py` | Bytes / dicts | Confirmación | Subir crudo inmutable, publicar JSON, calcular SHA-256 | Transformar contenido, decidir el bucket |
| `almacenamiento/d1.py` | Filas / SQL | Filas / confirmación | Lecturas y escrituras por lotes vía REST, con reintentos | Conocer reglas de negocio |
| `publicacion/reporte.py` | Métricas + config | 3 dicts | Armar `latest.json`, `history.json`, `health.json` respetando el contrato v1 | Escribir en D1 ni en R2 |
| `main.py` | Config | Ejecución | Orquestar, garantizar idempotencia, cerrar la corrida | Implementar reglas de negocio |
| `reproceso.py` | Fechas + clientes D1/R2 | `history.json` actualizado | Recalcular días pasados desde los crudos de R2 con la lógica D-053, validar en memoria antes de escribir y reescribir solo las 4 tablas derivadas (D-055) | Tocar crudos, `corridas`, `vehiculos_vistos` o `ventas_reales`; publicar `latest.json` o `health.json` |

**Regla de dependencia:** las capas se hablan hacia abajo y hacia atrás. `calidad` no sabe nada de `almacenamiento`; `metricas` no sabe nada de R2; `publicacion` solo produce estructuras. `utilidades` es la capa base: solo funciones puras, sin estado y sin E/S. Esto es lo que permite reprocesar el histórico con otro módulo de salida sin tocar el resto.

**Regla de coincidencia de modelo (D-027):** la comparación con la fuente es por **igualdad sobre texto normalizado**, nunca por subcadena. Medido sobre el catálogo real (3.963 vehículos):

| Modelo vigilado | Por igualdad | Por subcadena | Inflado |
|---|---|---|---|
| Toyota Corolla | 292 | 403 | **+111 (38%)** |
| Toyota 4Runner | 308 | 308 | 0 |

Los 111 de diferencia son `Corolla Cross`, un crossover distinto del sedán: cuenta como otro modelo. Los alias de `ModeloVigilado` permiten admitir una variante **de forma explícita** (`alias=("Corolla 1.8",)`) sin habilitar subcadenas.

---

## 6. SECUENCIA DE UNA CORRIDA

Cada paso indica qué se escribe y en qué almacén. La corrida **nunca** publica JSON parciales: o sale el día completo, o no sale nada.

| # | Módulo | Acción | Artefacto producido | Escritura |
|---|---|---|---|---|
| 1 | `main` | Calcula `fecha_reporte` en hora VET, crea/migra el esquema (`id_corrida_base`, D-053) y abre la corrida | `id_corrida` | `D1.corridas` (estado=iniciando) |
| 2 | `main` | Resuelve la base report-to-report (D-053): en reejecución reutiliza el `id_corrida_base` guardado en la fila de hoy; si no, busca el último `reporte_diario` con `fecha_reporte < hoy` | `id_corrida_base`, `fecha_comparacion`, catálogo y precios base | — |
| 3 | `almacenamiento/r2` | Lee el crudo base con GET firmado del bucket privado usando la cadena `reporte_diario.id_corrida` → `corridas.clave_r2_catalogo` (acepta clave por corrida y clave plana heredada, D-052) | `list[dict]` base y precios base | `R2 conduce-raw` (lectura) |
| 4 | `main` | Extrae catálogo | `list[dict]` en memoria | — |
| 5 | `main` | Extrae precios de cierre | `list[dict]` en memoria | — |
| 6 | `almacenamiento/r2` | Sube ambos crudos **verbatim** con su clave de corrida (D-052) | `raw/catalogo/AAAA-MM-DD/<id_corrida>.json`, `raw/ventas/AAAA-MM-DD/<id_corrida>.json` | `R2 conduce-raw` |
| 7 | `almacenamiento/r2` | Calcula y guarda SHA-256 de cada crudo | 2 hashes | `D1.corridas` |
| 8 | `calidad/evaluador` | Evalúa cada vehículo contra `rules_v2` | Veredicto por vehículo | — |
| 9 | `metricas/diarias` | Agrega total, binario y medianas | Agregados del día | — |
| 10 | `metricas/presencia` | Recibe el catálogo base y calcula nuevos / desaparecidos (deja de leer `vehiculos_vistos` para comparar) | Conteos de movimiento | — |
| 11 | `metricas/presencia` | Cruza con `/sale-prices` para separar vendidos de retirados | `desaparecidos_vendidos` / `_retirados` | — |
| 12 | `metricas/cambios_precio` | Recibe los precios base del crudo del reporte anterior y compara | Eventos de cambio | — |
| 13 | `main` | Verifica el invariante aditivo antes de publicar: `total_ayer + nuevos - desaparecidos = total_hoy`; si no cuadra, falla la corrida | — | — |
| 14 | `main` | Escribe en D1 por lotes, **eliminando antes** la fila de la fecha si existe; guarda `id_corrida_base` en la fila del día | 7 tablas | `D1` (batch) |
| 15 | `publicacion/reporte` | Arma los 3 JSON con el contrato v1 | 3 dicts | — |
| 16 | `almacenamiento/r2` | Publica los 3 JSON | `publico/*.json` | `R2 conduce-publico` |
| 17 | `main` | Cierra la corrida | estado=ok, duracion, conteos | `D1.corridas` |

### Base report-to-report (D-053)

La comparación de presencia y de precios se hace contra el **último reporte publicado**, no contra la unión de corridas del día. La base se lee del crudo del catálogo en `conduce-raw` por la cadena `reporte_diario.id_corrida` → `corridas.clave_r2_catalogo`.

- **Reejecución del mismo día:** si la fila de `reporte_diario` de hoy ya tiene `id_corrida_base`, se reutiliza esa base (misma `fecha_comparacion`, mismo crudo). La base nunca es la corrida de hoy. Si la base guardada apunta a una corrida inexistente o su crudo no se puede leer, la corrida **falla** (`health.json` = `fallo`, sin `latest.json`), sin caer a otra base ni a día 1.
- **Sin fila de hoy, o fila anterior a D-053:** se usa el `reporte_diario` más reciente con `fecha_reporte < hoy` y se guarda su `id_corrida` como `id_corrida_base`. Si no hay ninguno: día 1, `id_corrida_base` NULL, `movimiento` null y cambios 0, sin fallo.
- **Migración del esquema:** `reporte_diario` pasa de 18 a 19 columnas con `id_corrida_base TEXT NULL`. El pipeline consulta `SELECT name FROM pragma_table_info('reporte_diario')` y solo lanza `ALTER TABLE` si falta; tolera `duplicate column name` en un ALTER concurrente. La columna queda también en el DDL de `CREATE TABLE IF NOT EXISTS`.
- **Módulos puros:** `presencia.py` y `cambios_precio.py` reciben el catálogo y los precios base como entrada; `vehiculos_vistos` se conserva como historia, pero ya no alimenta la comparación. El mecanismo `SQL_PRECIOS_PREVIOS_HOY` de D-049 queda retirado.
- **Invariante:** antes de publicar se comprueba `total_ayer + nuevos - desaparecidos = total_hoy` sobre los vehículos con id; si no cuadra, la corrida falla y no publica cifras inventadas.

### Punto de control de idempotencia

El paso 11 es el único punto donde una reejecución podría duplicar datos, y por eso es el único que borra antes de escribir:

```text
ANTES de escribir el día D:
    DELETE FROM reporte_diario    WHERE fecha_reporte = D
    DELETE FROM metricas_modelo   WHERE fecha_reporte = D
    DELETE FROM reglas_diarias    WHERE fecha_reporte = D
    DELETE FROM cambios_precio    WHERE fecha_reporte = D
    (vehiculos_vistos y ventas_reales se actualizan con UPSERT: son acumulativos)

DESPUÉS:
    INSERT ... lote de métricas del día D
```

`vehiculos_vistos` y `ventas_reales` son **acumulativos**: nunca se borran, se actualizan. Por eso no se listingan en el borrado diario.

### Reproceso puntual (D-055)

`src/reproceso.py` recalcula uno o varios días ya publicados usando los crudos existentes de R2
(clave por corrida o clave plana heredada) y la misma lógica de D-053. Comando:

```cmd
python -m src.reproceso 2026-12-11 2026-12-12
```

- Procesa las fechas en orden ascendente. Día sin reporte anterior: día 1 (`movimiento` null y
  cambios 0). Cada día posterior compara contra el crudo del reporte del día anterior y guarda
  `id_corrida_base`; el `id_corrida` de `reporte_diario` se conserva.
- Antes de escribir, lee y valida todos los crudos, calcula todo en memoria y comprueba el
  invariante aditivo. Si falta un crudo, es inválido, falta la corrida o el invariante no cuadra,
  sale con error claro (código distinto de 0) sin escribir ni publicar.
- Si todo es válido, borra por fecha y reescribe solo `reporte_diario`, `metricas_modelo`,
  `reglas_diarias` y `cambios_precio` de las fechas pedidas. No toca `vehiculos_vistos`,
  `ventas_reales`, `corridas` ni los crudos de R2.
- Publica solo `history.json`; `latest.json` del último reporte y `health.json` no cambian. El
  contrato v1 (57 campos) no cambia.
- **Ejecución real (2026-12-16):** D-055 se ejecutó primero sobre `2026-12-11 2026-12-12`; como 13
  y 15 no cumplían el invariante con las cifras viejas, el owner pasó el mismo módulo a `2026-12-13
  2026-12-14 2026-12-15`. La serie de 6 días quedó cuadrada y sin cifras viejas.

---

## 7. MÁQUINA DE ESTADOS DE UNA CORRIDA

```text
┌──────────────────┐
│   (no existe)    │
└──────────────────┘
         │ main abre la corrida
         ▼
┌────────────────────────────────────────────┐
│  INICIANDO                                 │
│  → D1.corridas (estado=iniciando)          │
└────────────────────────────────────────────┘
         │ extracción + validación
    ┌────┴─────┐
    │          │
    ▼          ▼
┌───────┐ ┌─────────┐
│  OK   │ │  FALLO  │
└───┬───┘ └────┬────┘
    │          │
    │          │ escribe health.json con estado="fallo"
    │          │ y mensaje_error
    ▼          ▼
 ✓ reporte ok   ✗ no escribe reporte_diario
 ✓ presencia ok ✗ no toca presencia
 ✓ history.json ✗ el histórico queda limpio
```

**Reglas de la máquina:**

| Estado anterior | Resultado | Efecto en D1 | Efecto en JSON público |
|---|---|---|---|
| — | `iniciando` | Fila de corrida creada | Ninguno |
| `iniciando` | `ok` | Métricas del día escritas + corrida cerrada | Se escriben los 3 JSON |
| `iniciando` | `fallo` | Corrida cerrada con `error`; **no** se escribe `reporte_diario` | Solo se escribe `health.json` |

**Ningún JSON parcial se publica.** Si falla el paso 11, no existe `latest.json` de ese día: la web sigue mostrando el último día exitoso, y `history.json` mantiene su serie sin huecos falsos.

---

## 8. ALMACENAMIENTO

### 8.1 Cloudflare R2 — bucket privado `conduce-raw`

| Clave | Contenido | Inmutable |
|---|---|---|
| `raw/catalogo/AAAA-MM-DD/<id_corrida>.json` | Respuesta verbatim de `/landing/catalog` | Sí |
| `raw/ventas/AAAA-MM-DD/<id_corrida>.json` | Respuesta verbatim de `/landing/sale-prices` | Sí |

**Convenciones:**
- La fecha de la clave es la **fecha de reporte en VET**, no la fecha de descarga.
- La clave es **una por corrida** (D-052): `<id_corrida>` es el identificador de la corrida, de modo que el crudo es realmente inmutable. Una reejecución del mismo día **no sobrescribe** nada: escribe una clave nueva con su propio SHA-256, y ambos crudos conviven en `corridas`.
- El crudo de un día se localiza por el puntero `reporte_diario.id_corrida` → `corridas.clave_r2_catalogo`; no se deduce de la fecha.
- Los crudos anteriores a D-052 (clave plana `raw/<origen>/<fecha>.json`) se conservan tal cual, sin borrar ni migrar.
- El manifiesto de auditoría que tu extractor original escribía en `_MANIFEST.json` se materializa aquí en las columnas `sha256_catalogo` y `sha256_ventas` de la tabla `corridas`, con la fecha de captura.

### 8.2 Cloudflare R2 — bucket público `conduce-publico`

| Clave | Contenido | Quién lo lee |
|---|---|---|
| `publico/latest.json` | Reporte completo del último día exitoso | La web |
| `publico/history.json` | Serie histórica compacta | La web (gráficas futuras) |
| `publico/health.json` | Estado del pipeline | UptimeRobot |

Conectado al dominio **datosve.maryendigital.com** (no `r2.dev`), con CORS limitado a `maryendigital.com`, `www.maryendigital.com` y `https://datos.maryendigital.com` (solo `GET` y `HEAD`; tercer origen aplicado el 2026-12-16, D-039 y D-054). Ver `docs/WEB.md`.

**Este bucket solo contiene estos tres archivos.** Si aparece algo más, es un error de configuración.

### 8.3 Cloudflare D1 — 7 tablas

#### `corridas` — auditoría e idempotencia (1 fila por ejecución)

| Campo | Tipo | Descripción |
|---|---|---|
| `id_corrida` | TEXT PK | UUID de la ejecución |
| `fecha_reporte` | TEXT | Fecha VET del reporte (única entre corridas **ok**) |
| `inicio_utc` | TEXT | Instante ISO-8601 con `Z` |
| `fin_utc` | TEXT | Instante ISO-8601 con `Z` |
| `estado` | TEXT | `iniciando` / `ok` / `fallo` |
| `error` | TEXT NULL | Mensaje de error si falló |
| `n_catalogo` | INTEGER | Vehículos extraídos |
| `n_ventas` | INTEGER | Ventas extraídas |
| `peticiones` | INTEGER | Peticiones HTTP totales (incluye reintentos) |
| `duracion_s` | REAL | Duración en segundos |
| `clave_r2_catalogo` | TEXT | Clave del crudo en R2 |
| `clave_r2_ventas` | TEXT | Clave del crudo en R2 |
| `sha256_catalogo` | TEXT | Hash de integridad del crudo |
| `sha256_ventas` | TEXT | Hash de integridad del crudo |
| `version_reglas` | TEXT | Ej. `rules_v2` |
| `version_pipeline` | TEXT | Ej. `1.0.0` |

#### `reporte_diario` — 1 fila por día exitoso (alimenta la web)

| Campo | Tipo | Descripción |
|---|---|---|
| `fecha_reporte` | TEXT PK | Día VET del reporte |
| `total_vehiculos` | INTEGER | Vehículos activos en el catálogo |
| `sin_errores` | INTEGER | Sin ningún ERROR (incluye los que solo tienen advertencias) |
| `con_errores` | INTEGER | Con al menos un ERROR (cuenta una sola vez) |
| `con_advertencias` | INTEGER | Con al menos una ADVERTENCIA (subconjunto de `sin_errores`) |
| `mediana_pedido_usd` | REAL NULL | Mediana de precio pedido dentro del rango |
| `mediana_cierre_usd` | REAL NULL | Mediana de precio de cierre real |
| `base_mediana` | INTEGER | Vehículos usados para calcular la mediana |
| `nuevos` | INTEGER | Primera vez vistos |
| `desaparecidos` | INTEGER | `vendidos + retirados` |
| `desaparecidos_vendidos` | INTEGER | Desaparecidos con venta confirmada |
| `desaparecidos_retirados` | INTEGER | Desaparecidos sin venta confirmada |
| `cambios_bajadas` | INTEGER | Vehículos que bajaron de precio |
| `cambios_subidas` | INTEGER | Vehículos que subieron de precio |
| `fecha_comparacion` | TEXT NULL | El "ayer" real usado (último día exitoso publicado) |
| `version_reglas` | TEXT | Reglas aplicadas ese día |
| `id_corrida` | TEXT | Corrida que generó la fila |
| `generado_utc` | TEXT | Instante de generación |
| `id_corrida_base` | TEXT NULL | Corrida del reporte base contra el que se comparó (NULL en día 1); añadida por D-053 |

`id_corrida_base` se añadió con migración idempotente (18 → 19 columnas): el pipeline consulta `pragma_table_info('reporte_diario')` y lanza `ALTER TABLE ... ADD COLUMN id_corrida_base TEXT NULL` solo si falta, tolerando `duplicate column name`. La migración corre al arrancar cada corrida.

#### `metricas_modelo` — 1 fila por modelo vigilado por día

PK compuesta: (`fecha_reporte`, `marca`, `modelo`)

| Campo | Tipo | Descripción |
|---|---|---|
| `fecha_reporte` | TEXT | Día VET |
| `marca` | TEXT | Marca vigilada |
| `modelo` | TEXT | Modelo vigilado |
| `activos` | INTEGER | Vehículos del modelo hoy |
| `nuevos` | INTEGER | Nuevos del día |
| `desaparecidos` | INTEGER | Desaparecidos del día |
| `desaparecidos_vendidos` | INTEGER | Con venta confirmada |
| `desaparecidos_retirados` | INTEGER | Sin venta confirmada |
| `mediana_pedido_usd` | REAL NULL | Mediana de precio pedido del modelo |

Los modelos vigilados **no** están en el esquema: viven en `config.py`. Añadir uno mañana es cambiar una constante, sin migración.

#### `reglas_diarias` — 1 fila por regla activada por día

PK compuesta: (`fecha_reporte`, `codigo_regla`)

| Campo | Tipo | Descripción |
|---|---|---|
| `fecha_reporte` | TEXT | Día VET |
| `codigo_regla` | TEXT | Ej. `R03`. En el JSON se publica como `codigo` |
| `nivel` | TEXT | `error` / `advertencia` |
| `vehiculos_afectados` | INTEGER | Cuántos vehículos activaron la regla |
| `ejemplos` | TEXT | JSON con hasta 3 slugs de ejemplo |
| `version_reglas` | TEXT | Versión del catálogo de reglas |

~14 filas por día como máximo (solo las reglas con al menos un afectado).

#### `vehiculos_vistos` — índice de presencia (1 fila por vehículo visto alguna vez)

| Campo | Tipo | Descripción |
|---|---|---|
| `id_vehiculo` | TEXT PK | Identificador del vehículo |
| `slug` | TEXT | Slug (usado para cruzar con ventas) |
| `marca` | TEXT | Último valor conocido |
| `modelo` | TEXT | Último valor conocido |
| `version` | TEXT | Último valor conocido |
| `tipo` | TEXT | `car` / `motorcycle` |
| `ciudad` | TEXT | Último valor conocido |
| `primera_vista` | TEXT | Primera vez visto (VET) |
| `ultima_vista` | TEXT | Última vez visto (VET) |
| `dias_visto` | INTEGER | Días distintos en los que se ha visto |
| `ultimo_precio_usd` | REAL NULL | Último precio pedido |
| `ultimo_estado` | TEXT | `activo` / `desaparecido` / `vendido` |
| `venta_confirmada_fecha` | TEXT NULL | Fecha de venta si se confirmó |

**Es la tabla que habilita "días en mercado" más adelante**, sin necesidad de un rediseño.

#### `ventas_reales` — archivo acumulativo de precios de cierre

| Campo | Tipo | Descripción |
|---|---|---|
| `slug` | TEXT PK | Llave del feed de ventas (no trae `id`) |
| `precio_usd` | REAL | Precio de cierre |
| `fecha_venta` | TEXT | Fecha de la venta |
| `km` | INTEGER | Kilometraje |
| `marca` | TEXT | Marca |
| `modelo` | TEXT | Modelo |
| `version` | TEXT | Versión |
| `anio` | INTEGER | Año |
| `tipo` | TEXT | Tipo de vehículo |
| `primera_observacion` | TEXT | Cuándo lo vimos por primera vez en el feed |

Crece ~1.000 filas/año. Se archiva **verbatim**, sin aplicar reglas de calidad: sus anomalías se filtran al analizar, no al capturar.

#### `cambios_precio` — eventos de cambio de precio

PK compuesta: (`id_vehiculo`, `fecha`)

| Campo | Tipo | Descripción |
|---|---|---|
| `id_vehiculo` | TEXT | Vehículo que cambió |
| `fecha` | TEXT | Día VET del cambio |
| `precio_anterior` | REAL | Precio anterior |
| `precio_nuevo` | REAL | Precio nuevo |
| `delta_pct` | REAL | Variación porcentual |

Solo escribe cuando hay cambio real. Permite el contenido "bajadas de precio de la semana".

**El DDL de estas 7 tablas vive en `src/almacenamiento/d1.py`** (pieza 11): es el único sitio
del repo donde está definido, con `CREATE TABLE IF NOT EXISTS`. Se comprobó campo por campo
contra esta sección (columnas, orden, tipos y claves primarias) y coinciden.

### 8.4 Resumen de volúmenes

| Tabla | Filas por día | Acumulado en 1 año | Tamaño estimado |
|---|---|---|---|
| `corridas` | 1 | 365 | despreciable |
| `reporte_diario` | 1 | 365 | despreciable |
| `metricas_modelo` | 2 | 730 | despreciable |
| `reglas_diarias` | ≤14 | ~5.100 | despreciable |
| `vehiculos_vistos` | 0 (upsert) | ~3.650 | bajo |
| `ventas_reales` | 0 (upsert) | ~1.000 | bajo |
| `cambios_precio` | variable | ~50.000 | bajo |

**Total estimado: <50 MB/año**, muy por debajo del límite de 500 MB por base de datos D1.

---

## 9. CONFIGURACIÓN (`src/config.py`)

Un único archivo de constantes. Todo lo que alguien quiera cambiar sin tocar lógica vive aquí.

| Constante | Valor inicial | Tipo |
|---|---|---|
| `API_BASE_URL` | `https://conduceapp.com/api/v1` | str |
| `ENDPOINT_CATALOG` | `/landing/catalog` | str |
| `ENDPOINT_SALE_PRICES` | `/landing/sale-prices` | str |
| `TIMEZONE` | `America/Caracas` | str |
| `ANIO_MIN` | `1900` | int |
| `ANIO_MAX_OFFSET` | `1` | int |
| `config_con_fecha(fecha)` | `ConfigFechada(fecha)` | función |
| `PRECIO_MIN` | `1000` | int |
| `PRECIO_MAX` | `500000` | int |
| `MODELOS_VIGILADOS` | 9 modelos seleccionados: `ModeloVigilado` de Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer y Chevrolet Optra (definidos en `config.py`, D-058) | tuple |
| `VERSION_REGLAS` | `rules_v2` | str |
| `VERSION_PIPELINE` | `1.0.0` | str |
| `R2_BUCKET_RAW` | `conduce-raw` | str |
| `R2_BUCKET_PUBLICO` | `conduce-publico` | str |
| `R2_PREFIJO_CRUDO` | `raw/` | str |
| `R2_PREFIJO_PUBLICO` | `publico/` | str |
| `DOMINIO_PUBLICO` | `https://datosve.maryendigital.com/publico/` | str |
| `ORIGENES_CORS` | `https://maryendigital.com`, `https://www.maryendigital.com` | tuple |
| `HTTP_TIMEOUT_S` | `30` | int |
| `HTTP_REINTENTOS` | `3` | int |
| `D1_BATCH_SIZE` | `200` | int |
| `HORAS_CACHE_LISTADOS` | `6` | int |
| `HORAS_CACHE_FICHAS` | `24` | int |
| `DIR_CACHE` | `data/cache` | str |
| `CACHE_HABILITADA_POR_DEFECTO` | `True` | bool |

**Constantes adicionales que no cabían en la tabla anterior y que sí existen en `src/config.py`:** `CONTRATO_VERSION` (1), `HORA_CORTE` ("02:30"), `BASE_SITIO`, `URL_PLANTILLA_FICHA`, `HTTP_USER_AGENT`, `HTTP_BACKOFF_BASE_S` (2.0), `HTTP_BACKOFF_MAX_S` (60.0), `HTTP_UMBRAL_RATE_LIMIT` (20), `CAMPOS_ESPERADOS_CATALOGO`, `CAMPOS_ESPERADOS_VENTAS`, `MODOS_VEHICULO`, `COUNTRY_ID_VENEZUELA`, `PATRON_ANIO_SLUG`, `CARACTERES_HASHTAG`, `LIMITE_EJEMPLOS_POR_REGLA` (3), `R2_ENDPOINT_TEMPLATE`, `D1_API_BASE`, `NOMBRE_ARCHIVO_LATEST/HISTORY/HEALTH`, `NOMBRE_ARCHIVOS`, `HORAS_AVISO_DESACTUALIZADO` (48), `OFFSET_VET`, `NOMBRE_PROYECTO`, y los nombres de las 5 variables de entorno (`ENV_R2_ACCESS_KEY_ID`, etc.).

**Ejecución:** el pipeline se ejecuta como paquete desde la raíz del proyecto: `python -m src.main`. Los módulos se importan como `from src import config` y `from src.utilidades import ...`. `src/config.py` y `src/utilidades.py` se pueden ejecutar solos (`python src\config.py`, `python src\utilidades.py`) para imprimir su estado y autoverificarse.

**El archivo `src/config.py` es la fuente de verdad de estos valores.** Se ejecuta solo (`python src\config.py`) para imprimir la configuración efectiva y verificar que sea coherente consigo misma; devuelve código de salida `1` si algo no cuadra.

**Detección de CI:** `cache_habilitada()` devuelve `False` cuando detecta `GITHUB_ACTIONS=true`, y se puede forzar con `CACHE_HABILITADA=1|0`.

**Nota:** los nombres de bucket y el dominio público **no son secretos**: viven aquí. Las credenciales sí, y solo como Secrets de GitHub.

**Carga del `.env` local (D-034):** en el PC del dueño las credenciales se leen de un archivo `.env` en la raíz del repositorio, que está fuera de git (`.gitignore`). `src/entorno.py` lo carga **al importar `src/config.py`**, así que en local basta con que el archivo exista. El entorno real siempre manda: si una variable ya está definida, el archivo no la pisa (en GitHub Actions los secrets llegan como variables de entorno, y el archivo —que no existe— no puede cambiar nada). Se usa `python-dotenv` si está instalado; si no, un parser propio con la librería estándar. El módulo nunca imprime valores, solo nombres de variables. `python src\entorno.py` imprime el estado de la carga y se autoverifica.

---

## 10. EXTRACCIÓN: RATE LIMIT, CACHÉ Y REINTENTOS

El extractor original del usuario ya resolvió esto bien; el pipeline conserva esa lógica.

| Mecanismo | Comportamiento |
|---|---|
| **Límite de tasa** | Lee la cabecera `x-ratelimit-remaining` de cada respuesta. Si baja de un umbral, espera de forma proporcional antes de la siguiente petición. |
| **Respuesta 429** | Respeta `Retry-After` si viene; si no, backoff exponencial con jitter (2s, 4s, 8s…) hasta `HTTP_REINTENTOS`. |
| **Timeout** | 30 s por petición. Un timeout no es un fallo del pipeline si ocurre en un endpoint no crítico; en el MVP ambos endpoints son críticos. |
| **Caché en disco** | Listados: TTL 6 h. Fichas: TTL 24 h. Permite reanudar una corrida interrumpida sin gastar peticiones. **Solo en desarrollo local**: en GitHub Actions se desactiva (ver `DECISIONES.md`, D-026), porque en el cron diario solo interesa el dato fresco y un archivo de caché en el runner añade estado que confunde el diagnóstico de fallos. |
| **Verificación de esquema** | Antes de evaluar, se comprueba que la respuesta trae las claves esperadas (`slug`, `price`, `year`…). Si no, la corrida falla limpiamente en vez de producir ceros. |

**Presupuesto de peticiones del MVP:** 2 por día (catálogo + ventas). Con 3 reintentos máximos, el peor caso es 8 peticiones diarias. Muy por debajo de cualquier límite razonable.

---

## 11. MANEJO DE ERRORES

| Punto de fallo | Detección | Respuesta | Efecto en el histórico |
|---|---|---|---|
| API no responde / 5xx | Cliente HTTP | Reintento con backoff; si agota, excepción | Corrida = `fallo`. Sin reporte |
| API 429 | Cabecera / código | Espera y reintento | Igual que arriba |
| Respuesta con esquema distinto | Verificación de claves | Excepción inmediata, mensaje claro | Igual que arriba |
| Fichero subido a R2 corrupto | SHA-256 al descargar | Excepción | Igual que arriba |
| Error al escribir en D1 | REST D1 | Reintento por lote; si falla, excepción | La escritura se hace por lotes, no fila por fila |
| Error al publicar JSON | R2 | Excepción | `health.json` refleja el fallo |
| Pipeline completo fallido | `main` captura la excepción | Escribe `health.json` con `estado="fallo"` y `mensaje_error` | UptimeRobot alerta por keyword |

**Principio:** una excepción nunca se traga en silencio. Cualquier fallo que impida completar el día termina en `health.json` con el mensaje real, que es lo que UptimeRobot vigila.

---

## 12. WORKFLOW DE GITHUB ACTIONS

**Archivo:** `.github/workflows/reporte-diario.yml`

| Propiedad | Valor |
|---|---|
| Nombre | `reporte-diario` |
| Jobs | Uno solo, en `ubuntu-latest` |
| Timeout | 15 minutos (el trabajo real dura ~2) |
| Concurrencia | Grupo único, **sin** `cancel-in-progress` (nunca dos corridas escribiendo a la vez) |
| Permisos | Solo lectura del repositorio |

**Disparadores:**
1. `schedule` con `cron: "30 6 * * *"`: el cron de GitHub Actions se evalúa en **UTC**, y 06:30 UTC son las **02:30 VET** (UTC−4, sin horario de verano). El minuto `:30` evita el pico de carga de GitHub al inicio de hora. Con `cron: "30 2 * * *"` la corrida saldría a las 22:30 VET del día anterior, con la fecha equivocada.
2. `workflow_dispatch` → reejecución manual, segura porque el pipeline es idempotente por fecha.

**Pasos del job:**
1. Checkout del repositorio privado.
2. Instalar Python 3.12.
3. No hay nada que instalar: el proyecto no tiene dependencias externas (`boto3` no hace
   falta: D-045; `requests` tampoco: D-047).
4. Ejecutar `python -m src.main` **desde la raíz del repositorio** (`working-directory`), con las
   credenciales de Secrets como variables de entorno. **Nunca `python src/main.py`**: los módulos se
   importan como `from src import config`, que exige la raíz en el `sys.path` —y `python src/main.py`
   ejecutaría la autoverificación sin red, que siempre sale bien: el job quedaría verde sin publicar
   nada. El paso **no** lleva `continue-on-error`: si el pipeline falla (código 1), el job queda rojo
   y GitHub avisa por email.
5. El pipeline escribe `health.json` (ok o fallo) y, si falló, termina con error → el job queda rojo → GitHub envía email de notificación.

**Secrets requeridos:**

| Secret | Contenido |
|---|---|
| `R2_ACCESS_KEY_ID` | Credencial S3 de R2 (escritura en ambos buckets) |
| `R2_SECRET_ACCESS_KEY` | Credencial S3 de R2 |
| `CF_ACCOUNT_ID` | Identificador de la cuenta de Cloudflare |
| `CF_API_TOKEN` | Token con permiso mínimo de edición sobre D1 |
| `CF_D1_DATABASE_ID` | Identificador de la base de datos D1 |

**Lo que el workflow NO hace:** no commitea datos al repositorio (viven en R2 y D1), no redespliega la web (la página lee los JSON en vivo), no toca la base de datos por consola.

---

## 13. MONITOREO

| Pieza | Qué vigila | Frecuencia | Acción ante fallo |
|---|---|---|---|
| UptimeRobot (monitor *keyword*) | Busca la palabra `"fallo"` en `health.json` | 5 minutos | Alerta al email del usuario |
| GitHub Actions | Estado del job | Por corrida | Email automático (notificación de fallos activada) |
| `health.json` | Estado del pipeline | Por corrida | — |

**Campos de `health.json`:** `estado` (`ok` / `fallo`), `fecha_ultimo_reporte`, `ultimo_exito_utc`, `ultimo_intento_utc`, `mensaje_error` (null si ok), `version_pipeline`.

**Riesgo residual aceptado:** si el cron de GitHub no llegara a dispararse, nadie escribe `health.json` y UptimeRobot no detectaría nada. Está documentado en el PLAN (mitigación futura: heartbeat externo).

---

## 14. SEGURIDAD

| Regla | Detalle |
|---|---|
| Los secretos nunca se escriben en el chat, ni en el repositorio, ni en la web | Solo como Secrets de GitHub, leídos como variables de entorno |
| Permiso mínimo del token | El token de D1 solo puede editar esa base de datos. La credencial de R2 solo escribe en los dos buckets del proyecto |
| El crudo no se publica nunca | `conduce-raw` no tiene dominio público; el bucket público contiene solo los 3 JSON |
| CORS restringido | Solo `https://maryendigital.com` y `https://www.maryendigital.com` pueden leer los JSON desde el navegador. CORS real del bucket `conduce-publico`, medido el 2026-12-09: esos dos orígenes y solo `GET` y `HEAD` (D-039). `ORIGENES_CORS` en `src/config.py` lo refleja, pero sigue siendo una constante **declarativa**: ningún código la consume todavía |
| `.gitignore` | Excluye `.venv/`, `data/`, `*.db`, `*.sqlite`, `*.json` de credenciales, `.env`, claves y cachés |
| Los JSON publicados no contienen datos personales | Solo métricas agregadas y slugs públicos |

---

## 15. ESTRATEGIA DE PRUEBAS

| Nivel | Qué cubre | Dónde |
|---|---|---|
| Unitarias | Una prueba por regla R01-R14, con los **ejemplos reales** del catálogo (Silverado 1415, Hilux con hashtags, Baleno "2025!", RAV4 gemelos) | `tests/test_reglas.py` |
| Unitarias | Veredicto por vehículo, precedencia error/advertencia, reglas de lote (R02, R12) | `tests/test_evaluador.py` |
| Unitarias | Conteos binarios, las dos medianas, `base_mediana` y desglose por regla | `tests/test_metricas_diarias.py` |
| Unitarias | Nuevos, desaparecidos, vendidos vs retirados y desglose por modelo vigilado | `tests/test_metricas_presencia.py` |
| Unitarias | Carga del `.env` local, respeto por el entorno real y ausencia de archivo | `tests/test_entorno.py` |
| Unitarias | Configuración, incluida la rama que desactiva la caché en CI (D-026) | `tests/test_config.py` |
| Unitarias | Cliente HTTP y fuentes: reintentos, `Retry-After`, rate limit, caché byte a byte | `tests/test_extraccion.py` |
| Unitarias | Contrato de los 3 JSON (57 campos), sus invariantes y los 9 casos límite | `tests/test_publicacion_reporte.py` |
| Unitarias | Dos corridas con la misma fecha producen exactamente el mismo resultado, incluido el cambio de precio | `tests/test_idempotencia.py` |
| Unitarias | Corrida completa sobre un fixture local: los 3 JSON del contrato v1 y las 6 tablas de D1 | `tests/test_integracion.py` |
| Unitarias | El workflow dispara el pipeline de verdad, a la hora correcta y con las credenciales de secrets | `tests/test_workflow.py` |
| Manual | Reejecución del mismo día vía `workflow_dispatch` y verificación de que no duplica filas | La reejecución manual ya se ejecutó el 2026-12-11; queda verificar en D1 que no duplicó filas |

**Regla:** ninguna prueba puede llamar a la API real. Los fixtures son crudos previamente descargados en `data/`. Las pruebas deben correr sin credenciales.

**Estado (2026-12-10):** 295 tests en 14 ficheros, todos en verde y todos dentro del gate
(`scripts/verificar_todo.py`, D-040). La idempotencia y el contrato de los 3 JSON ya tienen
prueba (`tests/test_idempotencia.py` y `tests/test_integracion.py`). Además, la corrida completa
se probó contra un D1 emulado en SQLite —el cliente real `d1.py` con el DDL de las 7 tablas—,
sin red: así se detectan los fallos que solo aparecen en producción, como pedir una columna que
la tabla no tiene.

---

## 16. EXTENSIBILIDAD

| Quiero… | Toco… | Y el sistema sigue siendo válido |
|---|---|---|
| Añadir un endpoint (`/referrals/cars`) | `extracto/fuentes.py` + `config.py` + una tabla en D1 | Sí: el crudo se archiva igual y las métricas existentes no cambian |
| Añadir una regla de calidad | `calidad/reglas.py` + `REGLAS-CALIDAD.md` + `VERSION_REGLAS` a `rules_v2` | Sí: se reprocesa el histórico desde R2 y las series siguen comparables |
| Añadir un modelo vigilado | `config.py` | Sí: `metricas_modelo` ya es genérica |
| Añadir una métrica | `metricas/` + `publicacion/reporte.py` + contrato v2 (aditivo) | Sí: la web ignora campos desconocidos |
| Cambiar el umbral de un precio | `config.py` + `rules_v2` + reprocesado | Sí: la mediana guarda su rango en el JSON |
| Cambiar la web | `datos.maryendigital.com` (repo nuevo; ver `docs/WEB.md`) | Sí: la web nunca se redespliega por datos |

**Principio de los cambios:** cada modificación del contrato o de las reglas incrementa la versión y se registra en `DECISIONES.md`. El histórico se recalcula desde los crudos, nunca se reescribe a mano.

---

## 17. PRESUPUESTO DE LÍMITES GRATUITOS

| Recurso | Consumo diario | Consumo anual | Límite gratis | Margen |
|---|---|---|---|---|
| D1 escrituras | ~3.700 | ~1,35 M | 100.000/día | ~27× |
| D1 almacenamiento | — | <50 MB | 500 MB/DB | ~10× |
| D1 lecturas | ~5 | ~1.800 | 5 M/día | ~1.000× |
| R2 almacenamiento | ~1,5–2 MB | <1 GB | 10 GB | ~10× |
| R2 escrituras | ~5 | ~1.800 | 1 M/mes | amplio |
| R2 lecturas (web) | ~3 | ~1.100 | 10 M/mes | amplio |
| Egress | ~0 | ~0 | Gratis | — |
| GitHub Actions | ~2 min | ~60 min | 2.000 min/mes | ~33× |
| UptimeRobot | 1 monitor | 1 monitor | 50 monitores | amplio |

**Todo el sistema cabe en la capa gratuita con margen amplio**, incluso duplicando el volumen de tráfico de la web.

---

## 18. ORDEN DE CONSTRUCCIÓN

| Orden | Pieza | Depende de | Nº en `docs/PENDIENTE.md` |
|---|---|---|---|
| 1 | `src/config.py` | — | 1 |
| 2 | `src/extracto/cliente_api.py` + `fuentes.py` | 1 | 3 y 4 |
| 3 | `src/calidad/reglas.py` + `evaluador.py` | 1 | 5 y 6 |
| 4 | `src/metricas/diarias.py` | 3 | 7 |
| 5 | `src/metricas/presencia.py` + `src/metricas/cambios_precio.py` | 4 | 8 y 9 |
| 6 | `src/almacenamiento/r2.py` + `src/almacenamiento/d1.py` | 1 | 10 y 11 |
| 7 | `src/publicacion/reporte.py` | 4, 5 | 12 |
| 8 | `src/main.py` (orquestador) | 2–7 | 13 |
| 9 | `tests/` | 2–8 | 14 |
| 10 | `.github/workflows/reporte-diario.yml` | 8 | 15 |
| 11 | Integración web en `datos.maryendigital.com` (ver `docs/WEB.md`) | 10 | 16 |

**Los dos números no son lo mismo:** la columna *Orden* es el orden de construcción de este documento
(el 1 es `config.py` y el 11 es la web), y la última columna es el número de pieza de
`docs/PENDIENTE.md`, que es la **fuente de verdad** (D-041). El "14" de `PENDIENTE.md` es
`tests/`; su criterio de aceptación es que todas las pruebas pasen sin red y sin credenciales, y
se cumple desde la pieza 13.

---

**Fin del documento ARQUITECTURA.md**  
**Próximo paso:** las 16 piezas están cerradas y la web está activa en `https://datos.maryendigital.com/` (pieza 16, 2026-12-16); D-055 (reproceso de 2026-12-11 a 2026-12-15) está ejecutada y aceptada y la serie de 6 días no tiene cifras viejas; P-002 es riesgo aceptado y P-001/P-005 quedan aparcadas. El detalle está en `docs/WEB.md` y el estado completo en `docs/PENDIENTE.md`.
