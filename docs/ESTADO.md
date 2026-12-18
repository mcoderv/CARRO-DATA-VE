# ESTADO DEL PROYECTO — CARRO_DATA_VE

**Actualizado:** 2026-12-18  
**Fase actual:** Fase 2 (implementación) — 16 de 16 piezas (D-053 y D-054 aceptadas el 2026-12-16)  
**Estado vigente:** `docs/PENDIENTE.md` (2026-12-18) — este documento resume, no manda (D-041)  
**Fuente de las cifras:** mediciones propias sobre `https://conduceapp.com/api/v1/`

---

## 1 · Qué está hecho

| Entregable | Estado | Validación |
|---|---|---|
| `docs/PLAN.md` | ✅ | 15 encabezados `##` (14 secciones numeradas + 1 ejemplo dentro de un bloque de código), 706 líneas |
| `docs/DECISIONES.md` | ✅ | 64 decisiones (D-001…D-064), versionado |
| `docs/ARQUITECTURA.md` | ✅ | 18 secciones, esquema D1 campo por campo |
| `docs/CONTRATO-DATOS.md` | ✅ | 57 campos del contrato v1 |
| `docs/REGLAS-CALIDAD.md` | ✅ | 14 reglas con línea base medida, catálogo `rules_v2` |
| `docs/TRAMPAS-DE-DATOS.md` | ✅ | 12 trampas medidas por nosotros |
| `docs/ESTADO.md` (este) | ✅ | — |
| `docs/PENDIENTE.md` | ✅ | — |
| `docs/WEB.md` | ✅ | la parte web: repo `mcoderv/CARRO_DATA_WEB_VE`, `datos.maryendigital.com`, Worker `carro-data-web-ve` y CORS aplicado (D-051, D-054) |
| `docs/HANDOVER-IA.md` | ✅ | memoria de traspaso: qué está hecho, qué falta y cómo se entrega el trabajo |
| `README.md` | ✅ | punto de entrada |
| `AGENTS.md` | ✅ | manual de arranque para cualquier IA |
| `.gitignore` | ✅ | excluye `.venv`, `data/`, credenciales |
| `src/config.py` | ✅ | `python src\config.py` → CONFIG OK |
| `src/entorno.py` | ✅ | `python src\entorno.py` → ENTORNO OK |
| `src/utilidades.py` | ✅ | `python src\utilidades.py` → UTILIDADES OK |
| `src/extracto/cliente_api.py` | ✅ | `python src\extracto\cliente_api.py` → CLIENTE API OK |
| `src/extracto/fuentes.py` | ✅ | `python src\extracto\fuentes.py` → FUENTES OK |
| `src/calidad/reglas.py` | ✅ | `python src\calidad\reglas.py` → REGLAS OK: 14 reglas (8 ERROR, 6 ADVERTENCIA) |
| `src/calidad/evaluador.py` | ✅ | `python src\calidad\evaluador.py` → EVALUADOR OK |
| `src/metricas/diarias.py` | ✅ | `python src\metricas\diarias.py` → METRICAS DIARIAS OK |
| `src/metricas/presencia.py` | ✅ | `python src\metricas\presencia.py` → PRESENCIA OK |
| `src/metricas/cambios_precio.py` | ✅ | `python src\metricas\cambios_precio.py` → CAMBIOS PRECIO OK |
| `src/almacenamiento/r2.py` | ✅ | `python src\almacenamiento\r2.py` → R2 OK: claves, SHA-256, serializacion, firma V4 y PUT sin red |
| `src/almacenamiento/d1.py` | ✅ | `python src\almacenamiento\d1.py` → D1 OK: URL, cabeceras, troceado, reintentos, errores y DDL de 7 tablas |
| `src/publicacion/reporte.py` | ✅ | `python src\publicacion\reporte.py` → REPORTE OK: latest, history y health del contrato v1 (57 campos) sin red ni disco |
| `src/main.py` | ✅ | `python src\main.py` → MAIN OK: corrida completa idempotente, 6 tablas, health ok y health fallo sin latest.json |
| `.github/workflows/reporte-diario.yml` | ✅ | `python scripts\verificar_workflow.py` → WORKFLOW OK: cron `30 6 * * *` (02:30 VET), 5 secrets y pipeline real |
| `scripts/verificar_workflow.py` | ✅ | lee el workflow como árbol (YAML, sin PyYAML) y valida cron, disparadores, comando real, raíz del repo, secrets, timeout, permisos y concurrencia |
| `tests/test_reglas.py` | ✅ | `python -m unittest discover -s tests -v` → 26 tests de reglas |
| `tests/test_evaluador.py` | ✅ | `python -m unittest discover -s tests -v` → 19 tests del evaluador |
| `tests/test_metricas_diarias.py` | ✅ | `python -m unittest discover -s tests -v` → 27 tests de metricas diarias |
| `tests/test_entorno.py` | ✅ | `python -m unittest discover -s tests -v` → 23 tests del cargador de `.env` |
| `tests/test_metricas_presencia.py` | ✅ | `python -m unittest discover -s tests -v` → 21 tests de presencia |
| `tests/test_config.py` | ✅ | 10 tests de configuración (incluida la rama que desactiva la caché en CI) |
| `tests/test_extraccion.py` | ✅ | 21 tests de la capa de extracción (cliente HTTP y fuentes, sin red) |
| `tests/test_cambios_precio.py` | ✅ | 21 tests de los cambios de precio (sin red) |
| `tests/test_almacenamiento_r2.py` | ✅ | 26 tests del cliente de R2 (sin red, sin credenciales) |
| `tests/test_almacenamiento_d1.py` | ✅ | 30 tests del cliente de D1 (sin red, sin credenciales) |
| `tests/test_publicacion_reporte.py` | ✅ | 38 tests de los 3 JSON del contrato v1 (sin red, sin credenciales) |
| `tests/test_idempotencia.py` | ✅ | `python -m unittest discover -s tests -v` → 11 tests de idempotencia: dos corridas del mismo día, cambios de precio y borrado por fecha con el cliente D1 real |
| `tests/test_integracion.py` | ✅ | `python -m unittest discover -s tests -v` → 4 tests de integración: los 3 JSON del contrato v1 y las 6 tablas de D1 |
| `tests/test_reproceso.py` | ✅ | 11 tests de D-055: día 1, base 11→12, clave plana, fallos sin escrituras, idempotencia, tablas intactas e history/latest/health |
| `tests/test_workflow.py` | ✅ | `python -m unittest discover -s tests -v` → 18 tests del workflow (14 del fichero y 4 del validador: indentación rota, clave repetida y `working-directory`) |
| **Suite completa** | ✅ | **330 tests en 16 ficheros, sin red y sin credenciales** |
| `scripts/verificar_coherencia.py` | ✅ | 56 comprobaciones, 0 fallos |
| `scripts/verificar_todo.py` | ✅ | corre los **17 chequeos** (los catorce módulos, el validador del workflow, la suite de tests y la coherencia documental), un único código de salida |

**Fase 1 (documentación): CERRADA** y verificada automáticamente.

---

## 2 · Números medidos sobre la fuente real

> **ATENCION: estas cifras son una FOTO de un dia, no un contrato.**
> El catalogo de ConduceApp es un **estado vivo**: los vehiculos se venden, se
> retiran y se publican todos los dias. La linea base de este documento se midio
> el **30-nov-2026** y **cambia a diario**.
>
> Control de deriva medido el **03-dic-2026** (3 dias despues), contra la misma fuente:
>
> | Cifra | 30-nov (documentada) | 03-dic (real) | Delta |
> |---|---|---|---|
> | Vehiculos en el catalogo | 3.963 | 4.071 | +108 |
> | Ventas en el feed | 470 | 479 | +9 |
> | Precio maximo | $370.000 | $265.000 | -$105.000 |
> | Toyota Corolla | 292 | 299 | +7 |
> | Toyota 4Runner | 308 | 297 | -11 |
> | Corolla Cross | 111 | 110 | -1 |
> | R03 ano imposible | 3 | 2 | -1 |
> | R09 version sucia | 2 | 0 | -2 |
> | R10 precio atipico | 61 | 63 | +2 |
> | R12 gemelos | 230 | 241 | +11 |
> | R04 precio <= 0 | 35 | 35 | = |
> | R06 / R14 sin ubicacion | 8 / 8 | 8 / 8 | = |
> | Rate limit | 200 | 200 | = |
>
> **Segunda medición del 03-dic-2026** (por la tarde, al construir el cliente HTTP y las fuentes):
> catálogo **4.078** vehículos (eran 4.077 unas horas antes) y ventas **480** (`models` 169). Por la
> mañana eran 4.071 y 479: la fuente se mueve **dentro del día**, no solo entre días.
>
> **Que significa para el pipeline:** la primera corrida **no** va a reproducir estas
> cifras, y no debe: son el estado de otro dia. Lo que sí debe reproducirse son las
> **invariantes** (total = sin_errores + con_errores; desaparecidos = vendidos +
> retirados) y el **comportamiento** de las reglas, no su numero absoluto.
>
> Por eso el historico se guarda dia por dia: una serie de N dias es la que revela
> la tendencia. Un solo dia es una foto, y las fotos envejecen.
>
> La auditoria que produjo esta tabla esta en el historico del repo: compara los
> documentos contra la fuente real y contra el codigo de Fase 1.

**Catalogo `/landing/catalog` — 3.963 vehiculos, 30-nov-2026:**

| Métrica | Valor |
|---|---|
| Vehículos en el catálogo | 3.963 |
| Toyota | 1.701 |
| Motos (`vehicle_type = motorcycle`) | 185 |
| Distinto `model` | 609 (ninguno vacío) |
| Distinto `brand` | 100 (22 con capitalización anómala) |
| Precio mínimo / máximo | $0 / $370.000 |
| Precios fraccionarios | 0 |
| Fichas con **error** (≈) | **~46 (1,2%)** |
| Fichas con **advertencia** | **~1.100 (27,5%)**, dominadas por versión vacía |
| Grupos de gemelos | 230 (5,8%) |

**Distribución de `model` en Toyota (top 8):** 4Runner 308 · Corolla 292 · Fortuner 197 ·
Land Cruiser 140 · **Corolla Cross 111** · Hilux 104 · Yaris 76 · RAV4 69

**Feed `/landing/sale-prices` — 470 ventas, 167 modelos, 30-nov-2026:**

| Métrica | Valor |
|---|---|
| Ventas en el feed | 470 |
| Modelos distintos | 167 |
| Modelos con "corolla" | Corolla 38 · Corolla Cross 10 |
| Modelos con "runner" | 4Runner 27 |
| `id` en el feed | **no viene** — la llave es `slug` |
| Ventana observada | móvil (2026-06-01 → 2026-11-28) |

**Cabeceras de la API:** `x-ratelimit-limit: 200`, `x-ratelimit-remaining: 199`.

---

## 3 · Cumplimiento de las reglas de calidad (línea base)

| Regla | Afectados | % | Severidad |
|---|---|---|---|
| R01 identidad ausente | 0 | 0.00% | ERROR |
| R02 identidad duplicada | 0 | 0.00% | ERROR |
| R03 año imposible | 3 | 0.08% | ERROR |
| R04 precio ≤ 0 | 35 | 0.88% | ERROR |
| R05 marca o modelo ausente | 0 | 0.00% | ERROR |
| R06 ciudad ausente | 8 | 0.20% | ERROR |
| R07 imagen ausente | 0 | 0.00% | ERROR |
| R08 versión ausente | 1.090 | 27.50% | ADVERTENCIA |
| R09 versión sucia | 2 | 0.05% | ERROR |
| R10 precio atípico | 61 | 1.54% | ADVERTENCIA |
| R11 año del slug ≠ `year` | 8 | 0.20% | ADVERTENCIA |
| R12 gemelos | 230 grupos | 5.80% | ADVERTENCIA |
| R13 tipo desconocido | 0 | 0.00% | ADVERTENCIA |
| R14 país ≠ Venezuela | 8 | 0.20% | ADVERTENCIA |

*Sin solapamiento entre R03, R04, R06 y R14 en la medición base.*

---

## 4 · Decisiones vigentes (las que condicionan el código)

| ID | Decisión | Efecto en el código |
|---|---|---|
| D-001 | Dos buckets R2 | `conduce-raw` privado / `conduce-publico` público |
| D-004 | Separar guardar de publicar | La web nunca se redespliega |
| D-007 | Cron `30 6 * * *` (UTC) | 06:30 UTC = 02:30 VET |
| D-012 | ERROR / ADVERTENCIA | El binario "con errores" no se altera |
| D-015 | R10 en [$1.000 – $500.000] | `PRECIO_MIN` / `PRECIO_MAX` en config |
| D-019 | Tabla de presencia | `vehiculos_vistos` en vez de detalle diario |
| D-024 | Idempotencia por fecha | `fecha_reporte` VET es la clave |
| D-025 | Web sin backend | `fetch()` a los JSON públicos |
| D-026 | Caché solo local | `cache_habilitada()` desactiva en CI |
| D-027 | Coincidencia por igualdad | `coincide_modelo()` nunca usa subcadena |
| D-028 | R03 se queda en +1 (techo 2027) | `ANIO_MAX_OFFSET = 1`; el Corolla 2029 cuenta como ERROR |
| D-032 | El techo se ancla a la fecha del snapshot | `config_con_fecha(fecha)`; reprocesar un crudo da los mismos veredictos |
| D-033 | R12 exige ids distintos | un duplicado de identidad activa R02, no R12 |
| D-034 | El `.env` local se carga al importar `config.py` | `src/entorno.py`; el entorno real siempre manda sobre el archivo |
| D-035 | La identidad de presencia es el `id`; el cruce de ventas es por `slug` | `src/metricas/presencia.py` |
| D-036 | R12 se queda sin `country_id` | la clave de gemelo es marca, modelo, año, precio y ciudad; `rules_v2` congelado |
| D-037 | `docs/ESTADO.md` era la fuente de verdad del estado | sustituida por D-041 |
| D-038 | `base_mediana` entra en el bloque `mercado` del contrato v1 | `src/metricas/diarias.py`; el JSON declara el tamaño de la muestra |
| D-039 | `ORIGENES_CORS` refleja el CORS real del bucket | medido el 2026-12-09: `maryendigital.com` y `www.maryendigital.com`, solo GET y HEAD |
| D-040 | El gate único incluye las reglas, el evaluador y la suite completa | `scripts/verificar_todo.py` corre 17 chequeos (catorce módulos, validador del workflow, suite y coherencia) |
| D-041 | El estado del proyecto vive solo en `docs/PENDIENTE.md` | los demás documentos remiten con fecha |
| D-042 | Las tildes del código Python solo donde están declaradas | 3 ficheros declarados y un check que falla si entra un cuarto |
| D-043 | El bloque `cambios_precio` cuenta comparando precios | `total` = `bajadas` + `subidas` por construcción |
| D-044 | El precio anterior se busca por id en texto y por el id del catálogo | un mapa indexado por id numérico no devuelve cero eventos en silencio |
| D-045 | R2 se habla con `urllib` y firma AWS v4 propia, sin `boto3` | la suite corre sin instalar nada y la firma se prueba contra el vector oficial de AWS |
| D-046 | El bucket se deduce del prefijo de la clave y el público solo admite los 3 JSON | el crudo no puede acabar en el bucket público por un despiste |
| D-047 | D1 se habla con `urllib` de la librería estándar: sin `requests` ni dependencias | la suite corre sin instalar nada y el DDL de las 7 tablas vive en `src/almacenamiento/d1.py` |
| D-048 | La publicación se parte en dos: el módulo arma los dicts y el orquestador los sube | `src/publicacion/reporte.py` es puro: sin red, sin disco, sin R2 ni D1 |
| D-049 | El orquestador borra cada tabla diaria con su propia columna de fecha, y el precio de referencia es el de antes de la corrida | la idempotencia se sostiene también en la reejecución del mismo día |
| D-050 | El cron del workflow va en UTC (`30 6 * * *`) y el paso del pipeline no lleva `continue-on-error` | la corrida sale a las 02:30 VET y el job queda rojo si el pipeline falla |
| D-052 | El crudo del bucket privado lleva una clave por corrida | `raw/<origen>/<fecha>/<corrida>.json`; dos corridas del mismo día no se pisan |
| D-053 | La base de comparación es el crudo del último reporte publicado (report-to-report) | `reporte_diario.id_corrida_base` (19 columnas); invariante `total_ayer + nuevos - desaparecidos = total_hoy` antes de publicar |

---

## 5 · Lo que NO está hecho

La Fase 2 tiene 16 de 16 piezas hechas; D-053 y D-054 están aceptadas y D-055 implementada desde el
2026-12-16, y la web está activa en `https://datos.maryendigital.com/` (detalle en `docs/WEB.md`).
P-004 queda resuelta y cerrada por D-055 (reproceso ejecutado y aceptado);
P-002 es riesgo aceptado y P-001/P-005 quedan aparcadas. Las piezas 14 (`tests/`)
y 15 (el workflow) ya están hechas: 330 tests sin red ni credenciales y un workflow configurado
para disparar la corrida cada día. Ver `docs/PENDIENTE.md` (fuente de verdad del estado) para el
desglose con el orden exacto de construcción y el criterio de aceptación de cada pieza.

--- Nota D-056/D-057/D-058/D-059/D-060 (Fase 1 C1, etiquetas visibles, identidad visual y sin imagen social, 2026-12-17) ---
D-057 fija que las etiquetas visibles de la web ("Retirados", "vendidos", "sin venta", "Modelos seleccionados") pueden cambiar sin renombrar los campos del contrato v1 ni las claves internas; cualquier renombre interno exige contrato v2 o decisión explícita.
D-056 amplió los modelos vigilados de 2 a 15 y D-058 revisa la lista a 9 modelos seleccionados: Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer y Chevrolet Optra (lista exacta en `src/config.py`). Criterio: fichas activas exactas marca+modelo en el catálogo público del 2026-12-17 (4.397 fichas; suma 1.410), igualdad normalizada sin alias ni subcadenas; Optra queda 9º por decisión del dueño. Contrato v1 y etiquetas visibles (D-057) intactos. La próxima corrida diaria o `workflow_dispatch` publica 9 modelos; la serie antigua conserva 2 por día hasta reproceso opcional. Web Fase 1 con `MAX_MODELOS_VISIBLES = 9`: muestra las 9 tarjetas en 3x3 sin botón "Ver todos".
D-059: nueva identidad visual de la web (cambios locales sin commit): encabezado blanco, logo morado `public/logo.png` y H1 «REPORTE DIARIO DEL MERCADO AUTOMOTRIZ VENEZOLANO (versión beta)»; paleta morada derivada del logo (`#9440dd` acento) en index, metodo y favicon, con semánticos verde/ámbar/rojo intactos; sin tocar lógica JS, contrato ni etiquetas D-057; el pendiente de `public/og.png` quedó resuelto con D-060.
D-060: retirado el `public/og.png` no aprobado (azul, nombre viejo) y las meta de imagen social (`og:image`, `og:image:width/height/alt`, `twitter:image`, `twitter:card`) en index y metodo; se conservan `og:title`, `og:description`, `og:url`, `og:site_name`, `twitter:title` y `twitter:description`; sin imagen social hasta nueva aprobación del dueño.

--- Nota D-061 a D-064 (Ajuste web para concesionarios, 2026-12-18) ---
D-061 a D-064 aprobadas el 2026-12-18 por el dueño (opciones 1a, 2a, 3a y 4a): portada pública gratuita orientada a concesionarios, sin bloques técnicos ni la palabra "margen"; nuevo = año actual o posterior o km 0, usado = años anteriores; excluir de medianas autos <$3.000 y >$200.000; muestra n≥20 mediana + P25/P75, n 10-19 con sello "muestra preliminar", n<10 oculta; `metodo.html` sale de la navegación y queda accesible; backfill de `listing/{slug}` condicionado a autorización escrita de Conduce, mientras tanto E1 y E3 solo con el feed actual; contrato v1 aditivo. E1 y E3 pendientes de la orden "haz código"; E2 bloqueada por autorización.

--- Nota Fase 0 (2026-12-17) ---
Verificación de calidad de reglas y precio de cierre completada el 2026-12-17.
Evidencia completa en carpeta `C:/Users/MD/OpenBot/Shared/carro-data-ve/`
(fase0-auditoria.md, fase0-bloque8-investigador.md, fase0-veredicto.md).
No se modificaron cifras ni decisiones del repo; solo se registró el veredicto.
Sin verificar: mecanismo interno de validación del precio y comparación del mismo slug
antes/después (requiere D1/R2). Sin decisión nueva: correcciones de textos de la web
estan pendientes del dueño.

**D-053 quedó implementada y aceptada el 2026-12-16.** Gate en `RESUMEN: 17 chequeos | 17
correctos | 0 fallos` y suite con 330 tests OK. La primera corrida real con D-053 fue
en local el **2026-12-16**: `CORRIDA OK: 2026-12-16 | 4368 vehiculos | 515 ventas | 2 peticiones`.
`health.json` responde `{"estado":"ok","fecha_ultimo_reporte":"2026-12-16","version_pipeline":"1.0.0"}`.
`latest.json` tiene `meta.fecha_comparacion = "2026-12-15"`, `contrato_version` 1,
`version_reglas` `rules_v2`, total **4.368 vehículos**, movimiento 50 nuevos / 56 desaparecidos
(1 vendido, 55 retirados) y cambios de precio 32 (26 bajadas, 6 subidas). El invariante cuadra:
4.374 (base del 15-dic) + 50 - 56 = 4.368. La migración 18 -> 19 columnas de `reporte_diario`
(`id_corrida_base`) se aplicó en D1.

La serie (`history.json`) tiene **6 días** (2026-12-11 al 2026-12-16):

| Día | Vehículos | Nuevos / desaparecidos | Bajadas / subidas |
|---|---|---|---|
| 2026-12-11 | 4.295 | 0 / 0 | 0 / 0 (día 1) |
| 2026-12-12 | 4.293 | 35 / 37 | 4 / 2 |
| 2026-12-13 | 4.330 | 55 / 18 | 18 / 1 |
| 2026-12-14 | 4.348 | 146 / 128 | 33 / 5 |
| 2026-12-15 | 4.374 | 90 / 64 | 31 / 3 |
| 2026-12-16 | 4.368 | 50 / 56 | 26 / 6 |

Los días 11 a 15 quedaron recalculados con D-053 al ejecutar el reproceso de D-055 el 2026-12-16
(`python -m src.reproceso 2026-12-11 2026-12-12` y, con el mismo módulo, `13 14 15` porque 13 y 15
no cumplían el invariante con las cifras viejas). La serie de 6 días ya no tiene cifras viejas y
`latest.json` y `health.json` no cambiaron.

**Sobre la automatización diaria:** el cron `30 6 * * *` está configurado, pero su disparo a la
hora (06:30 UTC = 02:30 VET) **aún no está observado**: la corrida automática del 2026-12-11
arrancó a las 23:48 UTC (no a las 06:30 UTC) y la del 2026-12-12 **no disparó**. Hasta ver un
disparo a su hora, no se puede afirmar que la automatización diaria esté verificada.

El gate de `scripts/verificar_todo.py` corre 17 chequeos (los catorce módulos con
autoverificación, el validador del workflow, la suite completa de tests y la coherencia de los
documentos) y sale en verde: eso dice que el código está sano, **no** que el cron haya disparado
a su hora. La pieza 16 (la web) ya está activa en `https://datos.maryendigital.com/` y consume los
JSON en producción.

---

## 6 · Infraestructura provisionada (2026-12-08)

Todo lo de Cloudflare está **creado y verificado con comandos**:

| Recurso | Identificador |
|---|---|
| Cuenta de Cloudflare | `6fd99b0d3e543957292d87d199d7453f` (la que tiene R2 y la zona) |
| Bucket privado (crudo) | `conduce-raw` |
| Bucket público (JSON) | `conduce-publico`, con CORS para `https://maryendigital.com`, `https://www.maryendigital.com` y `https://datos.maryendigital.com` (solo `GET`/`HEAD`; tercer origen añadido el 2026-12-16) |
| Base D1 | `carro-data-ve` · `database_id` `c22f52c7-a092-4cb9-b07a-3a4037c854d0` |
| Dominio de datos | `https://datosve.maryendigital.com/publico/` (CNAME `datosve` → `conduce-publico`) |
| Secrets en GitHub | `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_D1_DATABASE_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` |

El endpoint S3 es `https://6fd99b0d3e543957292d87d199d7453f.r2.cloudflarestorage.com`, **sin**
la ruta del bucket: `bucket_name` va en su propio parámetro. La URL pública de desarrollo
(`r2.dev`) está desactivada y `conduce-raw` no tiene dominio público.

---

## 7 · Cambios del 2026-12-09 (auditoría del repo)

El repo estaba en verde, pero el control previo a cada commit **no gateaba** lo que decía
gatear: no corría las autoverificaciones de calidad ni la suite de tests, y ningún test tocaba
la capa de extracción. Una regresión en las reglas o en el cliente HTTP pasaba el control y
llegaba a producción. Además, el estado del proyecto estaba repetido en seis documentos con
seis cifras distintas, y ninguno mandaba.

Qué cambió:

| Cambio | Dónde |
|---|---|
| El gate único pasó a **13 chequeos**: los once módulos, **la suite completa** y la coherencia documental | `scripts/verificar_todo.py` (D-040) |
| La caché guarda el crudo **byte a byte** (base64) y **restaura el límite de tasa** al servirla | `src/extracto/cliente_api.py` |
| `base_mediana` (el tamaño de la muestra de la mediana) entra en el bloque `mercado` | `src/metricas/diarias.py`, `docs/CONTRATO-DATOS.md` (D-038) |
| El estado del proyecto vive **solo** en `docs/PENDIENTE.md`; los demás documentos remiten con fecha | todos los documentos de estado (D-041) |
| El mapa de módulos y el plan de pruebas nombran los ficheros de test **reales** y los que faltan de verdad | `docs/ARQUITECTURA.md` |
| El paso 4 del workflow dice `python -m src.main` (no `python src/main.py`, que nunca funcionó) | `docs/ARQUITECTURA.md` §12 |
| La suite toca por fin la capa de extracción: **168 tests** en 8 ficheros | `tests/` |
| El CORS real de `conduce-publico` quedó medido y `ORIGENES_CORS` lo refleja (P-007 cerrada) | `src/config.py` (D-039) |
| Las tildes del código Python quedan **declaradas y vigiladas**: 3 ficheros, 17 líneas, y un check que falla si entra un cuarto | `scripts/verificar_coherencia.py` (D-042) |
| El commit actual no se escribe en ningún documento (envejece solo): se lee con `git log --oneline -1` | `docs/HANDOVER-IA.md` §10 |
| La numeración de las decisiones se corrige: el gate pasa a **D-040** y `docs/PENDIENTE.md` a **D-041**, para que ningún número ya publicado cambie de significado | `docs/DECISIONES.md` (D-036 y D-037 restauradas) |
| R12 se queda **sin `country_id`**: la clave de gemelo es marca, modelo, año, precio y ciudad | `docs/REGLAS-CALIDAD.md` (D-036); **cierra P-008** |
| Los tests de extracción se consolidan en **un solo fichero** (`tests/test_extraccion.py`, 21 tests) y la suite queda en **168 tests** | `tests/` |
| Recuperados los saltos de línea finales en `src/metricas/diarias.py` y `tests/test_metricas_diarias.py` | — |
| **Pieza 9 cerrada**: `src/metricas/cambios_precio.py` calcula las bajadas y subidas frente al último precio conocido y publica el bloque `cambios_precio` del contrato | `src/metricas/cambios_precio.py`, `tests/test_cambios_precio.py` (D-020, D-043, D-044) |

---

## 8 · Cambios del 2026-12-10 (piezas 10 y 11)

| Cambio | Dónde |
|---|---|
| **Pieza 10 cerrada**: cliente de R2 con «urllib» y firma AWS v4 propia, sin «boto3»; el bucket se deduce del prefijo de la clave | «src/almacenamiento/r2.py» (D-045, D-046) |
| **Pieza 11 cerrada**: cliente de D1 por REST con «urllib», sin «requests»; el DDL de las 7 tablas vive en el módulo y se creó con «CREATE TABLE IF NOT EXISTS» | «src/almacenamiento/d1.py» (D-047) |
| La revisión del código detectó dos fallos reales y el dev los corrigió: «escribir_filas» sin clave primaria generaba un INSERT plano (rompía la idempotencia) y un elemento del batch con «success=false» se ignoraba en silencio | «src/almacenamiento/d1.py» |
| El gate pasa a **14 chequeos** y la suite a **224 tests en 10 ficheros** | «scripts/verificar_todo.py», «tests/» |

---

## 9 · Cambios del 2026-12-10 (pieza 12)

| Cambio | Dónde |
|---|---|
| **Pieza 12 cerrada**: `src/publicacion/reporte.py` arma los 3 JSON del contrato v1 (57 campos) y comprueba sus 6 invariantes. El módulo es **puro**: no toca red, disco, R2 ni D1 | `src/publicacion/reporte.py` (D-048) |
| La revisión del código detectó cinco fallos y el dev los corrigió: el orden de `modelos` en la serie, un `generado_utc` vacío, los formatos de fecha e instante sin validar, el nivel y el código de la calidad sin validar y un número con coma malinterpretado | `src/publicacion/reporte.py` |
| El gate pasa a **15 chequeos** y la suite a **262 tests en 11 ficheros** | `scripts/verificar_todo.py`, `tests/` |
---

## 10 · Cambios del 2026-12-10 (pieza 13)

| Cambio | Dónde |
|---|---|
| **Pieza 13 cerrada**: `src/main.py` orquesta la corrida completa (14 pasos): sube los crudos verbatim a R2 con su SHA-256, borra y reescribe las 4 tablas del día en D1, actualiza las 2 acumulativas y publica los 3 JSON del contrato v1. `health.json` se escribe siempre, también en las corridas fallidas | `src/main.py` (D-049) |
| La revisión del código detectó tres fallos y el dev los corrigió: el borrado por fecha pedía `fecha_reporte` en `cambios_precio` (que usa `fecha`), lo que hacía fallar la corrida real en el paso 5 antes de publicar nada; la idempotencia de los cambios de precio se rompía en la segunda corrida del mismo día; y la base y el JSON publicado se contradecían | `src/main.py` |
| Antes de publicar, el orquestador relee `cambios_precio` y comprueba que el bloque del JSON, las dos columnas de `reporte_diario` y las filas de D1 digan lo mismo: si no, la corrida falla | `src/main.py` |
| El D1 falso de las pruebas ahora valida las columnas como el real, para que ese tipo de fallo se vea en la suite y no en producción | `src/main.py` |
| El gate pasa a **16 chequeos** y la suite a **277 tests en 13 ficheros** | `scripts/verificar_todo.py`, `tests/` |
---

## 11 · Cambios del 2026-12-10 (pieza 15)

| Cambio | Dónde |
|---|---|
| **Pieza 15 cerrada**: `.github/workflows/reporte-diario.yml` dispara el pipeline cada día a las 02:30 VET (`cron: "30 6 * * *"`, que son las 06:30 UTC) y acepta la reejecución manual (`workflow_dispatch`). El paso corre `python -m src.main` desde la raíz, con las 5 credenciales desde secrets y **sin** `continue-on-error`: si el pipeline falla, el job queda rojo y GitHub avisa por email | `.github/workflows/reporte-diario.yml` (D-050) |
| El gate valida el workflow con `scripts/verificar_workflow.py` (sin PyYAML y sin red) y la suite lo cubre con `tests/test_workflow.py` (14 tests) | `scripts/verificar_workflow.py`, `tests/test_workflow.py` |
| Se corrigió el cron en los documentos: `ARQUITECTURA.md` §12 y los resúmenes de `README.md`, `ESTADO.md` y `HANDOVER-IA.md` decían `30 2 * * *`, que en GitHub Actions (cron en UTC) disparaba a las 22:30 VET del día anterior. D-007 ya decía `30 6 * * *` | `docs/` |
| `ARQUITECTURA.md` §18 (orden de construcción) tenía su propia numeración, que no coincidía con la de `PENDIENTE.md`: ahora lleva una columna con el número de pieza de `PENDIENTE.md` | `docs/ARQUITECTURA.md` |
| El gate pasa a **17 chequeos** y la suite a **295 tests en 14 ficheros** | `scripts/verificar_todo.py`, `tests/` |
| Retoque antes de publicar: el validador ahora lee el workflow como **árbol** (con un lector de YAML propio) en vez de por texto, así una indentación rota o una clave repetida se ven en el gate y no en GitHub; además comprueba que el paso corre desde la raíz del repo (`working-directory: .`) | `scripts/verificar_workflow.py`, `tests/test_workflow.py` |

## 12 · Cambios del 2026-12-12 (D-051)

| Cambio | Dónde |
|---|---|
| **Pieza 16 documentada**: se crea `docs/WEB.md` con la decisión de la web (repo nuevo `mcoderv/CARRO-DATA-WEB`, subdominio `datos.maryendigital.com`, Worker `maryendigital` sin tocar y CORS pendiente) | `docs/WEB.md` (D-051) |
| La decisión se registra como **D-051** en el índice, el cuerpo y el control de versiones | `docs/DECISIONES.md` |
| Los documentos que decían que la web iba en `maryendigital.com` remiten ahora a `docs/WEB.md`: PLAN, ARQUITECTURA, README, AGENTS, HANDOVER, PENDIENTE, ESTADO y la skill | `docs/`, `README.md`, `AGENTS.md`, `.opencode/skills/carro-data-ve.md` |
| `docs/CONTRATO-DATOS.md` solo cambia la línea que ubicaba la web: `La web (ver docs/WEB.md)`; los 57 campos y las invariantes no se tocan | `docs/CONTRATO-DATOS.md` |
| El CORS del bucket `conduce-publico` y `ORIGENES_CORS` quedan como cambio pendiente, documentado y sin ejecutar; el gate sigue en 17 chequeos y 295 tests | `docs/WEB.md`, `docs/PENDIENTE.md` |


