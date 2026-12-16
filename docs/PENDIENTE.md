# PENDIENTE — CARRO_DATA_VE

> **Empieza por aquí si vienes a trabajar.** Dice qué falta, en qué orden y qué se acepta como
> terminado.
>
> **Este archivo es la FUENTE DE VERDAD del estado del proyecto** (decisión D-041). Los demás
> documentos —`README.md`, `AGENTS.md`, `docs/PLAN.md`, `docs/ESTADO.md`,
> `docs/HANDOVER-IA.md` y `.opencode/skills/carro-data-ve.md` — **remiten aquí** en lugar de
> repetir cifras. Si dos documentos dan dos números distintos, **gana esta tabla**.
>
> Última actualización: **2026-12-16** (D-054 y pieza 16 en curso).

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
| 14 | `tests/` | 3–13 | Todas las pruebas pasan **sin red y sin credenciales** | ✅ HECHO — 315 tests en 15 ficheros, sin red ni credenciales, dentro del gate |
| 15 | `.github/workflows/reporte-diario.yml` | 13 | Dispara el cron y acepta reejecución manual | ✅ HECHO — cron `30 6 * * *` (06:30 UTC = 02:30 VET), `workflow_dispatch`, sin `continue-on-error`; el gate lo valida (D-050) |
| 16 | Integración web en `datos.maryendigital.com` (repo nuevo `mcoderv/CARRO_DATA_WEB_VE`; detalle en `docs/WEB.md`) | 12 | La web consume `latest.json` y avisa si el reporte tiene más de 48 h | ⬜ PENDIENTE — archivos web preparados localmente (D-054); faltan commit/push, deploy y CORS del bucket |

**Resumen:** 15 de 16 piezas hechas; D-053 aceptada el 2026-12-16 (ver §1.1). El siguiente paso es la pieza 16: la web en `datos.maryendigital.com` (detalle en `docs/WEB.md`).

### 1.1 · D-053 aceptada: base de comparación report-to-report

Decidida el 2026-12-15 (cuerpo en `docs/DECISIONES.md` §5); **implementada y aceptada el
2026-12-16**. Gate en `RESUMEN: 17 chequeos | 17 correctos | 0 fallos`; suite con 315 tests OK.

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
  11 y 12 conservan sus cifras viejas (movimiento y precios calculados con el mecanismo anterior)
  hasta que exista el modo de reproceso (P-004, abierta).
- Segunda pasada de cifras hecha en `README.md`, `docs/ESTADO.md` y `docs/WEB.md`.

### 1.2 · D-054 aceptada: hosting de la web con Cloudflare Worker

Decidida y aceptada el 2026-12-16 (cuerpo en `docs/DECISIONES.md` §5). Sustituye solo el hosting
de D-051 (Cloudflare Pages). La web estática vive en `mcoderv/CARRO_DATA_WEB_VE` (rama `main`)
y se sirve con el Cloudflare Worker `carro-data-web-ve` (Workers Assets/Builds conectado a Git),
build command vacío, deploy `npx wrangler deploy`, assets en `./public`, dominio
`https://datos.maryendigital.com`. Sin pagos; no se toca el Worker `maryendigital`, ni
`maryendigital_page`, ni `r2.dev`.

- Archivos preparados en el repo de la web: `public/index.html`, `wrangler.jsonc` y `README.md`.
- `ORIGENES_CORS` en `src/config.py` ya incluye `https://datos.maryendigital.com`.
- **Pendiente del owner:** aplicar el CORS del bucket `conduce-publico` con `wrangler` (§4 fila
  9), hacer commit/push de la web y verificar la carga de `latest.json` sin error de CORS.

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
| Bucket `conduce-publico` creado | ✅ `conduce-publico`, con CORS real medido el 2026-12-09: solo `https://maryendigital.com` y `https://www.maryendigital.com` (GET/HEAD); falta añadir `https://datos.maryendigital.com` (D-051, ver `docs/WEB.md`) |
| Dominio `datosve.maryendigital.com` conectado | ✅ CNAME `datosve` → `conduce-publico` |
| Base D1 creada | ✅ `carro-data-ve` · `c22f52c7-a092-4cb9-b07a-3a4037c854d0` |
| 5 secrets en GitHub | ✅ los 5 cargados el 2026-12-08 |
| Orden "haz código" | ✅ dada para las piezas 7, 8, 9, 10, 11, 12 y 13 y para el cargador de `.env` (`src/entorno.py`); el 2026-12-15 para implementar D-053 y cerrar su documentación; y el 2026-12-16 para D-054 y la pieza 16 (web) |

---

## 3 · Preguntas abiertas (no bloquean el código)

| # | Pregunta | Impacto si se pospone |
|---|---|---|
| P-001 | Reglas propias para el feed de `/sale-prices` | Las anomalías del feed (Lancer $70, Tucson 1.400.000 km) se filtran a mano al analizar |
| P-002 | Mitigación del cron caído en silencio | Riesgo residual aceptado: si el cron no dispara, nadie escribe `health.json` y no hay alerta |
| P-004 | Qué hacer con los días fallidos al reprocesar | Hoy no hay reprocesado; el hueco queda visible |
| P-005 | Validación efectiva de imágenes | Fichas con URL rota no se detectan |
| P-007 | ~~El CORS realmente aplicado en `conduce-publico`~~ | **Resuelta el 2026-12-09 por D-039**: el bucket tiene `https://maryendigital.com` y `https://www.maryendigital.com`, solo `GET` y `HEAD`. `ORIGENES_CORS` ya lo refleja |
| P-008 | ~~¿La clave de gemelo (R12) debe incluir `country_id`?~~ | **Resuelta el 2026-12-09 por D-036**: la clave NO incluye el país y `rules_v2` se queda congelado; incluirlo obligaría a `rules_v3` + reprocesado del histórico sin ningún caso medido que lo justifique |
| P-006 | ~~R12 agrupa por la clave sin comprobar que el `id` sea distinto~~ | **Resuelta el 2026-12-08 por D-033**: R12 exige dos o más `id` distintos. Un duplicado de identidad activa R02, no R12. No cambia ninguna cifra actual (R02 = 0 medido) |

---

## 4 · Pendientes que NO son de código

| # | Tarea | Quién |
|---|---|---|
| 1 | ~~Provisionar R2 (2 buckets), D1 y el dominio~~ | **Hecho** el 2026-12-08 |
| 2 | ~~Cargar los 5 secrets en GitHub~~ | **Hecho** el 2026-12-08 |
| 3 | Decidir si `Corolla Cross` se vigila como tercer modelo | Owner — **aplazado** el 03-dic-2026; no bloquea |
| 4 | ~~Decidir el techo de R03~~ | **Resuelto** el 03-dic-2026: se queda en +1 (D-028) |
| 5 | ~~Siguiente pieza de la Fase 2~~ | **Hecho** el 2026-12-10 (piezas 7, 8, 9, 10, 11, 12, 13 y 15); la siguiente es la pieza 16 (la web en `datos.maryendigital.com`, detalle en `docs/WEB.md`) |
| 6 | ~~Leer el CORS real del bucket y alinear `ORIGENES_CORS`~~ | **Hecho** el 2026-12-09 (D-039): medido con `wrangler`; el bucket ya era correcto y `src/config.py` se alineó con él |
| 7 | ~~Crear el repositorio nuevo de la web~~ | **Hecho** el 2026-12-16: `mcoderv/CARRO_DATA_WEB_VE` (público), Worker `carro-data-web-ve` conectado a Git (D-054) |
| 8 | Apuntar `datos.maryendigital.com` al Worker `carro-data-web-ve` (ya no Pages) | Owner — verificar el dominio personalizado del Worker |
| 9 | Ampliar el CORS del bucket `conduce-publico` con `https://datos.maryendigital.com` | Owner — el CORS del bucket se hace con `wrangler` (ver `docs/WEB.md` §5.2); `ORIGENES_CORS` en `src/config.py` ya está actualizado |

---

## 5 · Regla del proyecto

**No se escribe código sin la orden explícita del owner ("haz código").** D-053 está cerrada
(ver §1.1) y D-054 está aceptada (ver §1.2). Lo siguiente es cerrar **la pieza 16 de la lista**
(la web en `datos.maryendigital.com`, detalle en `docs/WEB.md`): el owner aplica el CORS del
bucket, hace commit/push de `mcoderv/CARRO_DATA_WEB_VE` y verifica la página; se entrega con su
comando de validación, un paso a la vez.

**GitHub es de SOLO LECTURA para el agente.** El owner hace el commit y el push; el agente le
entrega los archivos con su ruta exacta de destino y su sha256 (ver `docs/HANDOVER-IA.md` §9).
