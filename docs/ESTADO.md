# ESTADO DEL PROYECTO — CARRO_DATA_VE

**Actualizado:** 2026-12-09  
**Fase actual:** Fase 2 (implementación) — **8 de 16 piezas**  
**Fuente de las cifras:** mediciones propias sobre `https://conduceapp.com/api/v1/`  
**Fuente de verdad del estado:** este documento. Los demás (AGENTS, README, PLAN, HANDOVER-IA y las skills) lo referencian en vez de repetir cifras, para que no se desincronicen.

---

## 1 · Qué está hecho

| Entregable | Estado | Validación |
|---|---|---|
| `docs/PLAN.md` | ✅ | 14 secciones |
| `docs/DECISIONES.md` | ✅ | 36 decisiones (D-001…D-036), versionado |
| `docs/ARQUITECTURA.md` | ✅ | 18 secciones, esquema D1 campo por campo |
| `docs/CONTRATO-DATOS.md` | ✅ | 56 campos del contrato v1 |
| `docs/REGLAS-CALIDAD.md` | ✅ | 14 reglas con línea base medida, catálogo `rules_v2` |
| `docs/TRAMPAS-DE-DATOS.md` | ✅ | 12 trampas medidas por nosotros (+ la sección "lo que NO sabemos") |
| `docs/ESTADO.md` (este) | ✅ | — |
| `docs/PENDIENTE.md` | ✅ | — |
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
| `tests/test_reglas.py` | ✅ | `python -m unittest discover -s tests -v` → 25 tests de reglas |
| `tests/test_evaluador.py` | ✅ | `python -m unittest discover -s tests -v` → 19 tests del evaluador |
| `tests/test_metricas_diarias.py` | ✅ | `python -m unittest discover -s tests -v` → 25 tests de metricas diarias |
| `tests/test_entorno.py` | ✅ | `python -m unittest discover -s tests -v` → 23 tests del cargador de `.env` (129 en total) |
| `tests/test_metricas_presencia.py` | ✅ | `python -m unittest discover -s tests -v` → 21 tests de presencia (129 en total) |
| `tests/test_extraccion.py` | ✅ | `python -m unittest discover -s tests -v` → 16 tests de la capa de extracción (129 en total) |
| `scripts/verificar_coherencia.py` | ✅ | 54 comprobaciones, 0 fallos |
| `scripts/verificar_todo.py` | ✅ | corre los 11 chequeos (incluye la suite entera), un único código de salida |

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
| D-007 | Cron `30 2 * * *` `America/Caracas` | 02:30 VET = 06:30 UTC |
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

---

## 5 · Lo que NO está hecho

La Fase 2 va por la pieza 8 de 16. Ver `docs/PENDIENTE.md` para el desglose con el orden exacto
de construcción y el criterio de aceptación de cada pieza.

**El pipeline todavía no corre de extremo a extremo.** Ya existen el cliente HTTP y las dos
fuentes (que devuelven el crudo verbatim), las 14 reglas de calidad, el evaluador que da el
veredicto por vehículo y las metricas diarias (conteos, las dos medianas y el desglose por
regla). Pero **no hay `src/main.py`**: nadie orquesta la corrida, no se escribe
en R2 ni en D1, y no se publica ningún JSON. Nada de esto está desplegado ni lo está.

---

## 6 · Infraestructura provisionada (2026-12-08)

Todo lo de Cloudflare está **creado y verificado con comandos**:

| Recurso | Identificador |
|---|---|
| Cuenta de Cloudflare | `6fd99b0d3e543957292d87d199d7453f` (la que tiene R2 y la zona) |
| Bucket privado (crudo) | `conduce-raw` |
| Bucket público (JSON) | `conduce-publico`, con CORS para `https://maryendigital.com` y `https://www.maryendigital.com` |
| Base D1 | `carro-data-ve` · `database_id` `c22f52c7-a092-4cb9-b07a-3a4037c854d0` |
| Dominio de datos | `https://datosve.maryendigital.com/publico/` (CNAME `datosve` → `conduce-publico`) |
| Secrets en GitHub | `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_D1_DATABASE_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` |

El endpoint S3 es `https://6fd99b0d3e543957292d87d199d7453f.r2.cloudflarestorage.com`, **sin**
la ruta del bucket: `bucket_name` va en su propio parámetro. La URL pública de desarrollo
(`r2.dev`) está desactivada y `conduce-raw` no tiene dominio público.

---

## 7 · Plan de correcciones (auditoría del 2026-12-09)

La auditoría del 2026-12-09 dejó 21 hallazgos nuevos. Las correcciones van en 6 lotes. Este
documento es el tablero, así que el estado de cada lote vive aquí y no en otro sitio.

| Lote | Qué corrige | Estado |
|---|---|---|
| A | Producción y documentación: `python -m src.main`, CORS con los 2 orígenes reales, newline final | ✅ entregado (entrega 1), pendiente de commit |
| B | Gate único: 11 chequeos, con la suite de pruebas dentro | ✅ entregado (entrega 1), pendiente de commit |
| C | Una sola fuente de verdad del estado (este documento) | ✅ entregado (entrega 2), pendiente de commit |
| D | Código: caché en base64, cabeceras de rate-limit, `_texto` duplicado, ASCII puro, `precio_de_pedido` con config | ⏳ pendiente de la orden "haz código" |
| E | Cobertura de ramas: `tests/test_branches.py`, test de R02 y `casos_extra()` | ⏳ pendiente de la orden "haz código" |
| F | `base_mediana` en el bloque `mercado` (campo 57) y nota de R12 | ⏳ pendiente de la orden "haz código" |

**La pieza 9 (`src/metricas/cambios_precio.py`) está en pausa por orden del owner.** El orden de
las piezas no cambia: sigue siendo la siguiente en cuanto el owner la libere.
