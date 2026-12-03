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
| 4 | `src/extracto/fuentes.py` | 3 | `catalogo()` y `ventas()` devuelven la respuesta **verbatim**, sin transformar |
| 5 | `src/calidad/reglas.py` | 2 | Las 14 reglas son funciones puras `(vehiculo, config) -> resultado`; hay un test por regla con su ejemplo real |
| 6 | `src/calidad/evaluador.py` | 5 | Un vehículo con 3 errores cuenta una vez; el veredicto es ok / advertencia / error |
| 7 | `src/metricas/diarias.py` | 6 | Total, `sin_errores`, `con_errores`, `con_advertencias` y las dos medianas |
| 8 | `src/metricas/presencia.py` | 4, 6, 7 | Nuevos, desaparecidos, vendidos vs retirados, desglose de Corolla y 4Runner |
| 9 | `src/metricas/cambios_precio.py` | 7 | Bajadas y subidas frente al último precio conocido |
| 10 | `src/almacenamiento/r2.py` | 1 | Sube crudo inmutable con SHA-256; publica los 3 JSON |
| 11 | `src/almacenamiento/d1.py` | 1 | Lee y escribe por REST, con lotes de 200 y reintentos |
| 12 | `src/publicacion/reporte.py` | 7, 8, 9 | Arma los 3 JSON cumpliendo el contrato v1 (56 campos) y sus invariantes |
| 13 | `src/main.py` | 3–12 | Orquestador idempotente: corre dos veces el mismo día y el resultado es el mismo |
| 14 | `tests/` | 3–13 | Todas las pruebas pasan **sin red y sin credenciales** |
| 15 | `.github/workflows/reporte-diario.yml` | 13 | Dispara el cron y acepta reejecución manual |
| 16 | Integración en `maryendigital.com` | 12 | La web consume `latest.json` y avisa si el reporte tiene más de 48 h |

---

## Antes de escribir código

| Requisito | Estado |
|---|---|
| Owner (Maryen Digital) | ✅ |
| Repositorio en GitHub | ✅ `mcoderv/CARRO-DATA-VE` (privado, rama `main`) |
| Bucket `conduce-raw` creado | ⬜ falta |
| Bucket `conduce-publico` creado | ⬜ falta |
| Dominio `datosve.maryendigital.com` conectado | ⬜ falta |
| Base D1 creada | ⬜ falta |
| 5 secrets en GitHub | ⬜ falta |
| Orden "haz código" | ⬜ pendiente para la pieza 4 (`src/extracto/fuentes.py`) |

---

## Preguntas abiertas (no bloquean el código)

| # | Pregunta | Impacto si se pospone |
|---|---|---|
| P-001 | Reglas propias para el feed de `/sale-prices` | Las anomalías del feed (Lancer $70, Tucson 1.400.000 km) se filtran a mano |
| P-002 | Mitigación del cron caído en silencio | Riesgo residual aceptado: si el cron no dispara, nadie escribe `health.json` y no hay alerta |
| P-004 | Qué hacer con los días fallidos al reprocesar | Hoy no hay reprocesado; el hueco queda visible |
| P-005 | Validación efectiva de imágenes | Fichas con URL rota no se detectan |
| P-006 | ¿`fuentes.py` devuelve el JSON **verbatim** o **normalizado**? `docs/ARQUITECTURA.md` se contradice: el mapa de módulos dice "NORMALIZADOS" y la tabla de responsabilidades dice "verbatim"; `docs/PENDIENTE.md` dice verbatim | Es la pieza 4: sin resolverlo, el crudo archivado podría quedar transformado sin querer (D-004) |

---

## Pendientes que NO son de código

| # | Tarea | Quién |
|---|---|---|
| 1 | Provisionar R2 (2 buckets), D1 y el dominio | Owner |
| 2 | Cargar los 5 secrets en GitHub | Owner |
| 3 | Decidir si `Corolla Cross` se vigila como tercer modelo | Owner — **aplazado** el 03-dic-2026; no bloquea |
| 4 | ~~Decidir el techo de R03~~ | **Resuelto** el 03-dic-2026: se queda en +1 (D-028) |
| 5 | Siguiente pieza de la Fase 2 (pieza 4: `src/extracto/fuentes.py`) | IA, con orden del owner |

---

## Regla del proyecto

**No se escribe código sin la orden explícita del owner ("haz código").** Cuando la haya, se
construye la pieza 4 de la lista y se entrega con su comando de validación, un paso a la vez.
