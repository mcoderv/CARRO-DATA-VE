# PENDIENTE — CARRO_DATA_VE

> **Empieza por aquí si vienes a trabajar.** Dice qué falta, en qué orden y qué se acepta como
> terminado.
>
> **Este archivo es la FUENTE DE VERDAD del estado del proyecto** (decisión D-041). Los demás
> documentos —`README.md`, `AGENTS.md`, `docs/PLAN.md`, `docs/ESTADO.md`,
> `docs/HANDOVER-IA.md` y `.opencode/skills/carro-data-ve.md` — **remiten aquí** en lugar de
> repetir cifras. Si dos documentos dan dos números distintos, **gana esta tabla**.
>
> Última actualización: **2026-12-18** (D-061 a D-064 aprobadas: ajuste web para concesionarios en planificación).

---

## 1 · Estado de las piezas

El número de piezas no cambia: son 16, con el mismo orden de siempre. Cambia cuáles están hechas.

| # | Pieza | Depende de | Se acepta cuando | Estado |
|---|---|---|---|---|
| 1 | `src/config.py` (+ `src/entorno.py`) | — | `python src\config.py` sale con código 0 | ✅ HECHO |
| 2 | `src/utilidades.py` | 1 | `python src\utilidades.py` sale con código 0 | ✅ HECHO |
| 3 | `src/extracto/cliente_api.py` | 1, 2 | `python src\extracto\cliente_api.py` sale con código 0 | ✅ HECHO |
| 4 | `src/extracto/fuentes.py` | 3 | `python src\extracto\fuentes.py` sale con código 0 | ✅ HECHO |
| 5 | `src/calidad/reglas.py` | 2 | Las 14 reglas son funciones puras `(vehiculo, config) -> resultado`; hay un test por regla con su ejemplo real | ✅ HECHO |
| 6 | `src/calidad/evaluador.py` | 5 | Un vehículo con 3 errores cuenta una vez; el veredicto es ok / advertencia / error | ✅ HECHO |
| 7 | `src/metricas/diarias.py` | 6 | Total, `sin_errores`, `con_errores`, `con_advertencias`, las dos medianas y `base_mediana` | ✅ HECHO |
| 8 | `src/metricas/presencia.py` | 4, 6, 7 | Nuevos, desaparecidos, vendidos vs retirados, desglose de Corolla y 4Runner | ✅ HECHO |
| 9 | `src/metricas/cambios_precio.py` | 7 | Bajadas y subidas frente al último precio conocido | ✅ HECHO |
| 10 | `src/almacenamiento/r2.py` | 1 | Sube crudo inmutable con SHA-256 y clave por corrida `raw/<origen>/<fecha>/<id_corrida>.json` (`id_corrida` obligatorio, D-052); publica los 3 JSON; lee el crudo base con GET firmado (D-053) | ✅ HECHO — primera corrida real con D-052 y D-053 el 2026-12-16 |
| 11 | `src/almacenamiento/d1.py` | 1 | Lee y escribe por REST, con lotes de 200 y reintentos | ✅ HECHO |
| 12 | `src/publicacion/reporte.py` | 7, 8, 9 | Arma los 3 JSON cumpliendo el contrato v1 (57 campos) y sus invariantes | ✅ HECHO |
| 13 | `src/main.py` | 3–12 | Orquestador idempotente: corre dos veces el mismo día y el resultado es el mismo | ✅ HECHO — base report-to-report desde el crudo del último reporte publicado, `id_corrida_base` guardado, invariante antes de publicar (D-053), `health.json` siempre y los 3 JSON sin parcial (D-049); crudos con clave por corrida (D-052) |
| 14 | `tests/` | 3–13 | Todas las pruebas pasan **sin red y sin credenciales** | ✅ HECHO — 330 tests en 16 ficheros (incluye `tests/test_reproceso.py` de D-055), sin red ni credenciales, dentro del gate |
| 15 | `.github/workflows/reporte-diario.yml` | 13 | Dispara el cron y acepta reejecución manual | ✅ HECHO — cron `30 6 * * *` (06:30 UTC = 02:30 VET), `workflow_dispatch`, sin `continue-on-error`; el gate lo valida (D-050) |
| 16 | Integración web en `datos.maryendigital.com` (repo nuevo `mcoderv/CARRO_DATA_WEB_VE`; detalle en `docs/WEB.md`) | 12 | La web consume `latest.json` y avisa si el reporte tiene más de 48 h | ✅ HECHO 2026-12-16 — web activa en `https://datos.maryendigital.com/` (HTTP 200), Worker `carro-data-web-ve` conectado a `mcoderv/CARRO_DATA_WEB_VE` (D-054), CORS aplicado con los 3 orígenes y GET/HEAD; consume los bloques del contrato con datos del 2026-12-16 |

**Resumen:** 16 de 16 piezas hechas; D-053, D-054 y D-055 aceptadas el 2026-12-16 (ver §1.1, §1.2 y §1.3). No queda ninguna pieza de código: P-004 queda resuelta y cerrada por D-055 (serie de 6 días sin cifras viejas), P-002 es riesgo aceptado y P-001/P-005 quedan aparcadas.

### 1.1 · D-053 aceptada: base de comparación report-to-report

Decidida el 2026-12-15 (cuerpo en `docs/DECISIONES.md` §5); **implementada y aceptada el
2026-12-16**. Gate en `RESUMEN: 17 chequeos | 17 correctos | 0 fallos`; suite con 330 tests OK.

- Base = el catálogo crudo del reporte publicado del día de referencia, leído de R2 con GET
  firmado por la cadena `reporte_diario.id_corrida` -> `corridas.clave_r2_catalogo` (D-052).
- Si el crudo base no se puede leer, la corrida falla: `health.json` = "fallo" y no se publica
  `latest.json`. Día 1 sin previo: `movimiento` null y cambios 0, sin fallo.
- Migración idempotente: `id_corrida_base TEXT NULL` en `reporte_diario` (18 -> 19 columnas),
  detectada con `pragma_table_info` y `ALTER TABLE` solo si falta. **Aplicada en D1** en la primera
  corrida real.
- `presencia.py` y `cambios_precio.py` siguen puros; `vehiculos_vistos` se conserva como historia;
  el mecanismo de D-049 queda retirado.
- Invariante aditivo: `total_ayer + nuevos - desaparecidos = total_hoy`.
- **Primera corrida real con D-053 (2026-12-16, en local):** `CORRIDA OK: 2026-12-16 | 4368
  vehiculos | 515 ventas | 2 peticiones`. `health.json`: `estado: "ok"`,
  `fecha_ultimo_reporte: "2026-12-16"`. `latest.json`:
  `meta.fecha_comparacion = "2026-12-15"`, movimiento 50 nuevos / 56 desaparecidos (1 vendido,
  55 retirados), cambios de precio 32 (26 bajadas, 6 subidas) y total 4.368. Invariante:
  4.374 (base del 15-dic) + 50 - 56 = 4.368.
- La serie publicada en `history.json` tiene **6 días** (2026-12-11 al 2026-12-16). Los días
  11 a 15 quedaron recalculados con D-053 al ejecutar el reproceso de D-055 (§1.3); ya no hay
  cifras viejas en la serie.
- Segunda pasada de cifras hecha en `README.md`, `docs/ESTADO.md` y `docs/WEB.md`.

### 1.2 · D-054 aceptada: hosting de la web con Cloudflare Worker

Decidida, implementada y aceptada el 2026-12-16 (cuerpo en `docs/DECISIONES.md` §5). Sustituye
solo el hosting de D-051 (Cloudflare Pages). La web estática vive en `mcoderv/CARRO_DATA_WEB_VE`
(rama `main`, commit `84dae77`) y se sirve con el Cloudflare Worker `carro-data-web-ve` (Workers
Assets/Builds conectado a Git), build command vacío, deploy `npx wrangler deploy`, assets en
`./public`, dominio `https://datos.maryendigital.com`. Sin pagos; no se toca el Worker
`maryendigital`, ni `maryendigital_page`, ni `r2.dev`.

- La web está **activa** en `https://datos.maryendigital.com/`: HTTP 200, título «CARRO_DATA_VE —
  Mercado automotriz venezolano», comprobada contra DNS público (`172.64.80.1`) y desde móvil.
- Contenido cargado en el navegador: reporte 2026-12-16 comparado con 2026-12-15, `rules_v2`,
  pipeline 1.0.0; mercado 4.368 / sin errores 4.304 / con errores 64 / advertencias 1.644 /
  mediana pedido $26.180 / mediana cierre $15.900 / ventas 515 / base mediana 4.300; movimiento
  50/56 (1 vendido, 55 retirados); cambios 32 (26 bajadas, 6 subidas); Corolla 314 activos y
  4Runner 294 activos; bloque `calidad` con R03..R14 y ejemplos enlazados; serie de 6 días;
  `health` ok. Sin error de CORS.
- CORS del bucket `conduce-publico` aplicado por el owner el 2026-12-16: orígenes permitidos
  `https://maryendigital.com`, `https://www.maryendigital.com` y
  `https://datos.maryendigital.com`; métodos `GET` y `HEAD`. Verificado en vivo:
  `Access-Control-Allow-Origin: https://datos.maryendigital.com` en 6 de 6 peticiones a
  `latest.json`.
- `ORIGENES_CORS` en `src/config.py` incluye `https://datos.maryendigital.com` (D-054).

### 1.3 · D-055 ejecutada y aceptada: reproceso de los días 2026-12-11 a 2026-12-15

Decidida, implementada, ejecutada y aceptada el 2026-12-16 (cuerpo en `docs/DECISIONES.md` §5).
**P-004 queda resuelta y cerrada**: la serie de 6 días ya está recalculada con D-053 y sin cifras
viejas.

- Módulo `src/reproceso.py` (comando `python -m src.reproceso 2026-12-11 2026-12-12`) y tests
  nuevos en `tests/test_reproceso.py` (sin red). Reutiliza los módulos puros y los helpers de
  `src/main.py`; no cambia la corrida diaria ni `VERSION_REGLAS`.
- Lee y calcula todo en memoria antes de escribir: si falta un crudo, es inválido, falta la
  corrida o el invariante no cuadra, sale con error claro y no escribe ni publica nada.
- El owner ejecutó primero `python -m src.reproceso 2026-12-11 2026-12-12` (salida 0): día 11
  total 4.295, día 1 (`movimiento` null y cambios 0); día 12 total 4.293, 35 nuevos / 37
  desaparecidos, 4 bajadas / 2 subidas, base `deabc27a-62cf-454f-aa0a-57284fac1512`.
- Al revisar la serie, los días 13 y 15 no cumplían el invariante con las cifras viejas
  (`4293 + 54 - 37 != 4330` y `4348 + 90 - 75 != 4374`). El owner pasó el mismo módulo, sin código
  nuevo, a 2026-12-13, 2026-12-14 y 2026-12-15 (salida 0): 13-dic total 4.330 (55/18; 18/1), 14-dic
  total 4.348 (146/128; 33/5), 15-dic total 4.374 (90/64; 31/3).
- La serie final de 6 días en `history.json` cuadra: 11-dic 4.295 (0/0; 0/0; día 1), 12-dic
  4.293 (35/37; 4/2), 13-dic 4.330 (55/18; 18/1), 14-dic 4.348 (146/128; 33/5), 15-dic 4.374
  (90/64; 31/3), 16-dic 4.368 (50/56; 26/6).
- Reescribe de forma idempotente solo `reporte_diario`, `metricas_modelo`, `reglas_diarias` y
  `cambios_precio` de las fechas pedidas; no toca `vehiculos_vistos`, `ventas_reales`, `corridas`
  ni los crudos. Publica solo `history.json`: `latest.json` del 2026-12-16 y `health.json` no
  cambiaron (generado 2026-12-16T21:03:24Z y último éxito 2026-12-16T21:04:01Z).

### Cómo se comprueba lo que está hecho

Un solo comando, sin red y sin credenciales:

```cmd
python scripts\verificar_todo.py
```

Corre **17 chequeos**: los catorce módulos con autoverificación (config, entorno, utilidades,
cliente HTTP, fuentes, reglas, evaluador, métricas diarias, presencia, cambios de precio, R2, D1,
publicación y orquestador), **el validador del workflow**, **la suite completa de `tests/`** y la
coherencia de los documentos. El resultado esperado es
`RESUMEN: 17 chequeos | 17 correctos | 0 fallos`.

---

## 2 · Antes de escribir código

| Requisito | Estado |
|---|---|
| Owner (Maryen Digital) | ✅ |
| Repositorio en GitHub | ✅ `mcoderv/CARRO-DATA-VE` (privado, rama `main`) |
| Bucket `conduce-raw` creado | ✅ `conduce-raw` |
| Bucket `conduce-publico` creado | ✅ `conduce-publico`, con CORS real aplicado el 2026-12-16: `https://maryendigital.com`, `https://www.maryendigital.com` y `https://datos.maryendigital.com`, solo `GET` y `HEAD` |
| Dominio `datosve.maryendigital.com` conectado | ✅ CNAME `datosve` → `conduce-publico` |
| Base D1 creada | ✅ `carro-data-ve` · `c22f52c7-a092-4cb9-b07a-3a4037c854d0` |
| 5 secrets en GitHub | ✅ los 5 cargados el 2026-12-08 |
| Orden "haz código" | ✅ dada para las piezas 7, 8, 9, 10, 11, 12 y 13 y para el cargador de `.env` (`src/entorno.py`); el 2026-12-15 para implementar D-053 y cerrar su documentación; el 2026-12-16 para D-054 y la pieza 16 (web) y para D-055 (reproceso) |

---

## 3 · Preguntas abiertas (no bloquean el código)

| # | Pregunta | Impacto si se pospone |
|---|---|---|
| P-001 | Reglas propias para el feed de `/sale-prices` | **Aparcada el 2026-12-16 por decisión del owner:** sin plan activo; se retoma si se monetiza el feed |
| P-002 | Mitigación del cron caído en silencio | **Riesgo aceptado explícitamente por el owner el 2026-12-16:** sin mitigación por ahora; se revisa si el cron vuelve a fallar |
| P-004 | ~~Qué hacer con los días fallidos al reprocesar~~ | **Resuelta y cerrada el 2026-12-16 por D-055:** reproceso puntual ejecutado y aceptado sobre 11 a 15; la serie de 6 días ya no tiene cifras viejas |
| P-005 | Validación efectiva de imágenes | **Aparcada el 2026-12-16 por decisión del owner:** sin plan activo; se retoma si se añaden imágenes |
| P-007 | ~~El CORS realmente aplicado en `conduce-publico`~~ | **Resuelta el 2026-12-09 por D-039**: el bucket tiene `https://maryendigital.com` y `https://www.maryendigital.com`, solo `GET` y `HEAD`. `ORIGENES_CORS` ya lo refleja. **Actualizada el 2026-12-16 (D-054):** se añadió el tercer origen `https://datos.maryendigital.com` y siguen solo `GET` y `HEAD` |
| P-008 | ~~¿La clave de gemelo (R12) debe incluir `country_id`?~~ | **Resuelta el 2026-12-09 por D-036**: la clave NO incluye el país y `rules_v2` se queda congelado; incluirlo obligaría a `rules_v3` + reprocesado del histórico sin ningún caso medido que lo justifique |
| P-006 | ~~R12 agrupa por la clave sin comprobar que el `id` sea distinto~~ | **Resuelta el 2026-12-08 por D-033**: R12 exige dos o más `id` distintos. Un duplicado de identidad activa R02, no R12. No cambia ninguna cifra actual (R02 = 0 medido) |

---

## 4 · Pendientes que NO son de código

| # | Tarea | Quién |
|---|---|---|
| 1 | ~~Provisionar R2 (2 buckets), D1 y el dominio~~ | **Hecho** el 2026-12-08 |
| 2 | ~~Cargar los 5 secrets en GitHub~~ | **Hecho** el 2026-12-08 |
| 3 | Decidir si `Corolla Cross` se vigila como tercer modelo | Resuelto el 2026-12-17 por D-056 y revisado por D-058: Corolla Cross queda incluido en la lista de 9 modelos seleccionados (Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer y Chevrolet Optra) |
| 4 | ~~Decidir el techo de R03~~ | **Resuelto** el 03-dic-2026: se queda en +1 (D-028) |
| 5 | ~~Siguiente pieza de la Fase 2~~ | **Hecho** el 2026-12-16: las 16 piezas están cerradas, incluida la pieza 16 (la web en `datos.maryendigital.com`, detalle en `docs/WEB.md`) |
| 6 | ~~Leer el CORS real del bucket y alinear `ORIGENES_CORS`~~ | **Hecho** el 2026-12-09 (D-039): medido con `wrangler`; el bucket ya era correcto y `src/config.py` se alineó con él |
| 7 | ~~Crear el repositorio nuevo de la web~~ | **Hecho** el 2026-12-16: `mcoderv/CARRO_DATA_WEB_VE` (público), Worker `carro-data-web-ve` conectado a Git (D-054) |
| 8 | ~~Apuntar `datos.maryendigital.com` al Worker `carro-data-web-ve` (ya no Pages)~~ | **Hecho** el 2026-12-16: `https://datos.maryendigital.com/` responde HTTP 200 |
| 9 | ~~Ampliar el CORS del bucket `conduce-publico` con `https://datos.maryendigital.com`~~ | **Hecho** el 2026-12-16 por el owner: 3 orígenes y solo `GET`/`HEAD`; verificado en vivo |

---

**Ajuste web para concesionarios:** el expediente único es `docs/AJUSTE-WEB-VENDEDORES.md`. El dueño aprobó el plan y las cuatro recomendaciones el 2026-12-18: D-061 a D-064 están aprobadas en `docs/DECISIONES.md`.

| # | Decisión aprobada | Opción elegida |
|---|---|---|
| 1 | Regla nuevo/usado | 1a: nuevo = año actual o posterior, o km = 0; usado = años anteriores |
| 2 | Excluir de las medianas autos < $3.000 y > $200.000 | 2a: excluir ambos extremos |
| 3 | `metodo.html` | 3a: sale de la navegación y queda accesible por enlace directo |
| 4 | Autorización a Conduce para el backfill | 4a: solicitar autorización escrita; mientras tanto solo E1 y E3 con el feed actual |

- **E2 (backfill) bloqueada** hasta recibir autorización escrita de Conduce o un export/bulk oficial; la solicitud es acción pendiente del dueño/PM (el borrador puede prepararse). Sin autorización no se ejecuta el backfill ni se escribe código de scraping o de enriquecimiento diario.
- **E1 y E3** están pendientes de la orden «haz código» del dueño y se harán solo con el feed actual.

## 5 · Regla del proyecto

**No se escribe código sin la orden explícita del owner ("haz código").** Las 16 piezas están
cerradas: D-053 (ver §1.1), D-054 y la pieza 16 (ver §1.2, web activa en
`https://datos.maryendigital.com`) y D-055 (ver §1.3, reproceso ejecutado y aceptado). No queda
ninguna pieza de código pendiente. P-004 queda resuelta y cerrada, P-002 es riesgo aceptado y
P-001/P-005 quedan aparcadas.

**GitHub es de SOLO LECTURA para el agente.** El owner hace el commit y el push; el agente le
entrega los archivos con su ruta exacta de destino y su sha256 (ver `docs/HANDOVER-IA.md` §9).
