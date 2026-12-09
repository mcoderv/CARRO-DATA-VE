# PENDIENTE — CARRO_DATA_VE

> **Empieza por aquí si vienes a trabajar.** Dice qué falta, en qué orden y qué se acepta como
> terminado. Nada de esto está hecho todavía: la Fase 2 acaba de empezar.

---

## Orden de construcción

Cada pieza depende de la anterior. El orden no es caprichoso: es el que permite que cada módulo
se pueda probar solo, sin red y sin credenciales.

| # | Pieza | Depende de | Se acepta cuando |
|---|---|---|---|
| 1 | `src/config.py` | — | `python src\config.py` sale con código 0 ✅ **hecho** |
| 2 | `src/utilidades.py` | 1 | `python src\utilidades.py` sale con código 0 ✅ **hecho** |
| 3 | `src/extracto/cliente_api.py` | 1, 2 | `python src\extracto\cliente_api.py` sale con código 0 ✅ **hecho** |
| 4 | `src/extracto/fuentes.py` | 3 | `python src\extracto\fuentes.py` sale con código 0 ✅ **hecho** |
| 5 | `src/calidad/reglas.py` | 2 | Las 14 reglas son funciones puras `(vehiculo, config) -> resultado`; hay un test por regla con su ejemplo real ✅ **hecho** (`e96a711`) |
| 6 | `src/calidad/evaluador.py` | 5 | Un vehículo con 3 errores cuenta una vez; el veredicto es ok / advertencia / error ✅ **hecho** |
| 7 | `src/metricas/diarias.py` | 6 | Total, `sin_errores`, `con_errores`, `con_advertencias` y las dos medianas ✅ **hecho** |
| 8 | `src/metricas/presencia.py` | 4, 6, 7 | Nuevos, desaparecidos, vendidos vs retirados, desglose de Corolla y 4Runner ✅ **hecho** (D-035) |
| 9 | `src/metricas/cambios_precio.py` | 7 | Bajadas y subidas frente al último precio conocido |
| 10 | `src/almacenamiento/r2.py` | 1 | Sube crudo inmutable con SHA-256; publica los 3 JSON |
| 11 | `src/almacenamiento/d1.py` | 1 | Lee y escribe por REST, con lotes de 200 y reintentos |
| 12 | `src/publicacion/reporte.py` | 7, 8, 9 | Arma los 3 JSON cumpliendo el contrato v1 (56 campos) y sus invariantes |
| 13 | `src/main.py` | 3–12 | Orquestador idempotente: corre dos veces el mismo día y el resultado es el mismo |
| 14 | `tests/` | 3–13 | Todas las pruebas pasan **sin red y sin credenciales** ⏳ **en curso**: 129 tests (5 ficheros) y la suite ya corre dentro del gate |
| 15 | `.github/workflows/reporte-diario.yml` | 13 | Dispara el cron y acepta reejecución manual |
| 16 | Integración en `maryendigital.com` | 12 | La web consume `latest.json` y avisa si el reporte tiene más de 48 h |

---

## Antes de escribir código

| Requisito | Estado |
|---|---|
| Owner (Maryen Digital) | ✅ |
| Repositorio en GitHub | ✅ `mcoderv/CARRO-DATA-VE` (privado, rama `main`) |
| Bucket `conduce-raw` creado | ✅ `conduce-raw` |
| Bucket `conduce-publico` creado | ✅ `conduce-publico`, con CORS |
| Dominio `datosve.maryendigital.com` conectado | ✅ CNAME `datosve` → `conduce-publico` |
| Base D1 creada | ✅ `carro-data-ve` · `c22f52c7-a092-4cb9-b07a-3a4037c854d0` |
| 5 secrets en GitHub | ✅ los 5 cargados el 2026-12-08 |
| Orden "haz código" | ✅ dada para la pieza 7 (`src/metricas/diarias.py`), el 2026-12-08 para el cargador de `.env` (`src/entorno.py`) y el 2026-12-08 para la pieza 8 (`src/metricas/presencia.py`); **pendiente para la pieza 9 y para los lotes D, E y F del plan de correcciones** |

---

## Preguntas abiertas (no bloquean el código)

| # | Pregunta | Impacto si se pospone |
|---|---|---|
| P-001 | Reglas propias para el feed de `/sale-prices` | Las anomalías del feed (Lancer $70, Tucson 1.400.000 km) se filtran a mano |
| P-002 | Mitigación del cron caído en silencio | Riesgo residual aceptado: si el cron no dispara, nadie escribe `health.json` y no hay alerta |
| P-004 | Qué hacer con los días fallidos al reprocesar | Hoy no hay reprocesado; el hueco queda visible |
| P-005 | Validación efectiva de imágenes | Fichas con URL rota no se detectan |
| P-006 | ~~R12 agrupa por la clave sin comprobar que el `id` sea distinto~~ | **Resuelta el 2026-12-08 por D-033**: R12 exige dos o más `id` distintos. Un duplicado de identidad activa R02, no R12. No cambia ninguna cifra actual (R02 = 0 medido) |

---

## Pendientes que NO son de código

| # | Tarea | Quién |
|---|---|---|
| 1 | ~~Provisionar R2 (2 buckets), D1 y el dominio~~ | **Hecho** el 2026-12-08 |
| 2 | ~~Cargar los 5 secrets en GitHub~~ | **Hecho** el 2026-12-08 |
| 3 | Decidir si `Corolla Cross` se vigila como tercer modelo | Owner — **aplazado** el 03-dic-2026; no bloquea |
| 4 | ~~Decidir el techo de R03~~ | **Resuelto** el 03-dic-2026: se queda en +1 (D-028) |
| 5 | ~~Siguiente pieza de la Fase 2 (pieza 8: `src/metricas/presencia.py`)~~ | **Hecho** el 2026-12-08; la siguiente es la pieza 9 (`src/metricas/cambios_precio.py`) |
| 6 | ~~Borrar `.opencode/skills/SKILLpor revisar.md`~~ | **Hecho** el 2026-12-09: era un duplicado exacto de `.opencode/skills/skill-cloudflare.md` (sha256 `1d4edcbdc86ab928…`, 13.439 bytes) y nunca se commiteó. Con la ruta `SKILLpor revisar.md` su ID habría sido `SKILLpor revisar` con etiqueta `skill-cloudflare`: dos skills con la misma descripción. Borrado por el owner |
| 7 | Aplicar y commitear las entregas 1 y 2 del plan de correcciones | Owner — **entrega 2 aplicada y verificada** el 2026-12-09 (11/11 chequeos, 129 tests); falta el commit y el push |

---

---

## Plan de correcciones (auditoría del 2026-12-09)

La auditoría del 2026-12-09 dejó 21 hallazgos nuevos, agrupados en 6 lotes (A a F). **El tablero de
los lotes está en `docs/ESTADO.md`, sección 7** — aquí no se repite (D-037). En resumen: A, B y C
están entregados; D, E y F esperan la orden "haz código".

---

## Regla del proyecto

**No se escribe código sin la orden explícita del owner ("haz código").** Cuando la haya, se
construye la pieza que se pida y se entrega con su comando de validación, un paso a la vez.
