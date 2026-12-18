# DECISIONES TÉCNICAS — CARRO_DATA_VE 📋

**Versión:** 1.0  
**Fecha de creación:** 2026-12-01  
**Estado:** En ejecución - Fase 2 (código) · 16 de 16 piezas (D-053, D-054 y D-055 el 2026-12-16)
**Propietario:** Maryen Digital  
**Ingeniero/Auditor:** Qwen3.8  
**Documentos relacionados:** `docs/PLAN.md`, `docs/ARQUITECTURA.md`, `docs/CONTRATO-DATOS.md`, `docs/REGLAS-CALIDAD.md`

---

## 1. PROPÓSITO DE ESTE DOCUMENTO

Este archivo es la **memoria de decisiones** del proyecto. No describe el sistema: describe **por qué** el sistema es como es.

Su función es triple:

1. **Trazabilidad.** Cualquier persona (o IA) que retome el proyecto en el futuro entiende no solo *qué* se hizo, sino *por qué*.
2. **Justificación.** Los números de calidad de las fichas (R01-R14), los umbrales y el contrato de datos no son arbitrarios: cada uno tiene una razón documentada y una fecha.
3. **Control de cambios.** Cuando una decisión se revisa (por ejemplo, si cambian los umbrales de R10 o se añade un endpoint), queda registrada la versión anterior y la nueva, con el impacto.

> **Regla del proyecto:** ninguna decisión técnica se aplica sin pasar por aquí primero.

**Verificación de coherencia:** antes de cada commit, ejecutar `python scripts\verificar_coherencia.py`. El script comprueba que los 5 documentos de la Fase 1 sean coherentes entre sí (referencias cruzadas, IDs de decisión y de regla, versiones, constantes críticas y campos del contrato contra el esquema D1) y devuelve código de salida `1` si algo no cuadra, para que el commit no se haga con la documentación rota.

---

## 2. CUÁNDO REGISTRAR UNA DECISIÓN

Se registra una entrada **obligatoriamente** cuando ocurre cualquiera de estos casos:

| Caso | Ejemplo |
|---|---|
| Se elige una tecnología o un servicio | Usar GitHub Actions en vez de Render |
| Se fija un umbral o parámetro de negocio | R10 entre $1.000 y $500.000 |
| Se cambia un contrato de datos | Añadir un campo a `latest.json` |
| Se añade, cambia o retira una regla de calidad | R09 pasa de ADVERTENCIA a ERROR |
| Se altera el esquema de la base de datos | Nueva tabla `ventas_reales` |
| Se descarta una alternativa viable | No usar el subdominio `r2.dev` |
| Se acepta un riesgo técnico | Cron caído silencioso |

**No** se registra: detalles de implementación que no cambian el comportamiento observable, ni correcciones de typos, ni decisiones provisionales que se revierten en la misma sesión (esas se anotan como "descartada" dentro de la entrada original).

---

## 3. FORMATO DE UNA ENTRADA

Cada entrada tiene bloques fijos, siempre en el mismo orden:

| Bloque | Qué responde |
|---|---|
| **ID** | Identificador estable (`D-001`, `D-002`…). Nunca se reutiliza ni se renumera. |
| **Fecha** | Fecha de aprobación de la decisión (VET). |
| **Contexto** | Qué problema o pregunta la_originó. |
| **Opciones** | Alternativas consideradas, numeradas. |
| **Decisión** | Opción elegida. |
| **Justificación** | Por qué esa y no otra. Con datos cuando existen. |
| **Consecuencias** | Qué habilita y qué cuesta. Riesgos aceptados. |
| **Versión afectada** | Qué documento o artefacto cambia con esta decisión. |

---

## 4. ÍNDICE DE DECISIONES

| ID | Decisión | Fecha | Versión afectada |
|---|---|---|---|
| D-001 | Dos buckets R2 separados (privado y público) | 2026-12-01 | ARQUITECTURA.md v1 |
| D-002 | GitHub Actions como único disparador; Render fuera del MVP | 2026-12-01 | ARQUITECTURA.md v1 |
| D-003 | Repositorio privado para el pipeline | 2026-12-01 | ARQUITECTURA.md v1 |
| D-004 | Separar "guardar" de "publicar" | 2026-12-01 | ARQUITECTURA.md v1, PLAN.md v1.0 |
| D-005 | Separación en capas Bronze / Silver / Gold (R2 / D1 / JSON) | 2026-12-01 | PLAN.md v1.0 |
| D-006 | Solo `/catalog` y `/sale-prices` en el MVP | 2026-12-01 | PLAN.md v1.0 |
| D-007 | Cron diario a las 02:30 VET con zona `America/Caracas` | 2026-12-01 | ARQUITECTURA.md v1 |
| D-008 | UptimeRobot solo como alerta, no como disparador | 2026-12-01 | ARQUITECTURA.md v1 |
| D-009 | Dominio propio `datosve.maryendigital.com` en vez de `r2.dev` | 2026-12-01 | CONTRATO-DATOS.md v1 |
| D-010 | Contrato de datos v1 con evolución aditiva y 3 JSON públicos | 2026-12-01 | CONTRATO-DATOS.md v1 |
| D-011 | CORS limitado al dominio `maryendigital.com` | 2026-12-01 | CONTRATO-DATOS.md v1 |
| D-012 | Reglas de calidad en dos niveles: ERROR / ADVERTENCIA | 2026-12-01 | REGLAS-CALIDAD.md v1 (`rules_v1`) |
| D-013 | R03: año válido en el rango [1900 … año actual + 1] | 2026-12-01 | REGLAS-CALIDAD.md v1 (`rules_v1`) |
| D-014 | R09: versión "sucia" clasificada como ERROR | 2026-12-01 | REGLAS-CALIDAD.md v1 (`rules_v1`) |
| D-015 | R10: umbrales de precio [$1.000 … $500.000] | 2026-12-01 | REGLAS-CALIDAD.md v1 (`rules_v1`) |
| D-016 | R07 valida presencia y formato de imagen, sin descargarla | 2026-12-01 | REGLAS-CALIDAD.md v1 (`rules_v1`) |
| D-017 | Mediana de pedido acotada + mediana de cierre del testigo externo | 2026-12-01 | CONTRATO-DATOS.md v1 |
| D-018 | Desaparecidos separados en vendidos confirmados y retirados | 2026-12-01 | PLAN.md v1.0, CONTRATO-DATOS.md v1 |
| D-019 | Tabla de presencia en vez de detalle diario completo en D1 | 2026-12-01 | Esquema D1 v1 |
| D-020 | Tabla `cambios_precio` activa desde el día 1 | 2026-12-01 | Esquema D1 v1 |
| D-021 | Modelos vigilados en configuración, no en el esquema | 2026-12-01 | ARQUITECTURA.md v1 |
| D-022 | Archivado acumulado del feed `/sale-prices` | 2026-12-01 | Esquema D1 v1 |
| D-023 | D1 vía API REST HTTP con token de permisos mínimos y escrituras por lotes | 2026-12-01 | ARQUITECTURA.md v1 |
| D-024 | Idempotencia por fecha; los días fallidos no generan reporte | 2026-12-01 | PLAN.md v1.0 |
| D-025 | Web sin backend: consumo por `fetch()` de JSON públicos | 2026-12-01 | PLAN.md v1.0 |
| D-026 | Caché de extracción solo en desarrollo local | 2026-11-30 | ARQUITECTURA.md v1.1 |
| D-027 | Coincidencia de modelo por igualdad normalizada, con alias explícitos | 2026-11-30 | ARQUITECTURA.md v1.1, REGLAS-CALIDAD.md v1.1 |
| D-028 | R03 se queda en +1: el Corolla año 2029 cuenta como error | 2026-12-03 | REGLAS-CALIDAD.md v1.1, TRAMPAS-DE-DATOS.md v1.1 |
| D-029 | Cliente HTTP con urllib de la libreria estandar y User-Agent propio | 2026-12-03 | TRAMPAS-DE-DATOS.md v1.1, `src/extracto/cliente_api.py` |
| D-030 | `fuentes.py` devuelve verbatim y expone la respuesta completa para archivar | 2026-12-03 | ARQUITECTURA.md v1.1, `src/extracto/fuentes.py` |
| D-031 | Un único comando de verificación (`scripts/verificar_todo.py`) | 2026-12-03 | AGENTS.md, README.md |
| D-032 | El techo de R03 se ancla a la fecha del snapshot, no a la de ejecución | 2026-12-08 | REGLAS-CALIDAD.md v2 (`rules_v2`), `src/config.py` |
| D-033 | R12 exige ids distintos: un duplicado de identidad no es un gemelo | 2026-12-08 | REGLAS-CALIDAD.md v2 (`rules_v2`), `src/calidad/reglas.py` |
| D-034 | El `.env` local se carga al importar `config.py`; el entorno real siempre manda | 2026-12-08 | ARQUITECTURA.md v1.2, `src/entorno.py` |
| D-035 | La identidad de presencia es el `id`; el cruce de ventas es por `slug` | 2026-12-08 | CONTRATO-DATOS.md v1, `src/metricas/presencia.py` |
| D-036 | R12 se queda sin `country_id`: la clave es marca, modelo, año, precio y ciudad | 2026-12-09 | REGLAS-CALIDAD.md v2 (`rules_v2`), `src/calidad/reglas.py` |
| D-037 | `docs/ESTADO.md` es la única fuente de verdad del estado (sustituida por D-041) | 2026-12-09 | AGENTS.md, README.md, docs/PLAN.md |
| D-038 | `base_mediana` entra en el bloque `mercado` del contrato v1 (campo 57) | 2026-12-09 | CONTRATO-DATOS.md v1, `src/metricas/diarias.py` |
| D-039 | `ORIGENES_CORS` refleja el CORS real del bucket `conduce-publico` | 2026-12-09 | `src/config.py`, `docs/PENDIENTE.md` |
| D-040 | El gate único incluye las reglas, el evaluador y la suite completa de tests | 2026-12-09 | `scripts/verificar_todo.py`, AGENTS.md, README.md |
| D-041 | `docs/PENDIENTE.md` es la fuente de verdad del estado del proyecto | 2026-12-09 | `docs/PENDIENTE.md` y todos los documentos de estado |
| D-042 | Las tildes del código Python solo donde están declaradas | 2026-12-09 | `scripts/verificar_coherencia.py`, `docs/HANDOVER-IA.md` |
| D-043 | El bloque `cambios_precio` cuenta comparando precios, no por el porcentaje redondeado | 2026-12-10 | `src/metricas/cambios_precio.py`, `docs/CONTRATO-DATOS.md` |
| D-044 | El precio anterior se busca por el id en texto y, si falla, por el id del catálogo | 2026-12-10 | `src/metricas/cambios_precio.py` |
| D-045 | R2 se habla con `urllib` y firma AWS v4 propia: sin `boto3` ni dependencias | 2026-12-10 | `src/almacenamiento/r2.py`, ARQUITECTURA.md v1.3 |
| D-046 | El bucket se deduce del prefijo de la clave y el público solo admite los 3 JSON | 2026-12-10 | `src/almacenamiento/r2.py` |
| D-047 | D1 se habla con `urllib` de la librería estándar: sin `requests` ni dependencias | 2026-12-10 | `src/almacenamiento/d1.py` |
| D-048 | La publicación se parte en dos: el módulo arma los dicts y el orquestador los publica | 2026-12-10 | `src/publicacion/reporte.py` |
| D-049 | Cada tabla diaria se borra con su propia columna de fecha, y el precio de referencia de un cambio es el de antes de la corrida | 2026-12-10 | `src/main.py` |
| D-050 | El cron del workflow va en UTC (`30 6 * * *`) y el paso del pipeline no lleva `continue-on-error` | 2026-12-10 | `.github/workflows/reporte-diario.yml` |
| D-051 | La web va en un repo nuevo y dedicado (`mcoderv/CARRO-DATA-WEB`), en `datos.maryendigital.com`, sin tocar el Worker `maryendigital`; el CORS se amplía | 2026-12-12 | `docs/WEB.md`, `PLAN.md`, `ARQUITECTURA.md`, `CONTRATO-DATOS.md`, `README.md`, `AGENTS.md`, `HANDOVER-IA.md`, `PENDIENTE.md`, skill |
| D-052 | El crudo del bucket privado lleva una clave por corrida: `raw/<origen>/<fecha>/<corrida>.json` | 2026-12-14 | `src/almacenamiento/r2.py`, `src/main.py`, `tests/test_almacenamiento_r2.py`, `docs/ARQUITECTURA.md` |
| D-053 | La base de comparación es el reporte publicado del día de referencia (report-to-report). Decidida el 2026-12-15; implementada y aceptada el 2026-12-16 | 2026-12-15 | `src/main.py`, `src/almacenamiento/d1.py`, `src/almacenamiento/r2.py`, `docs/ARQUITECTURA.md`, `docs/PENDIENTE.md` |
| D-054 | La web estática se sirve con un Cloudflare Worker `carro-data-web-ve` (Workers Assets/Builds) conectado al repo `mcoderv/CARRO_DATA_WEB_VE`; sustituye el hosting de D-051. Implementada y aceptada el 2026-12-16 | 2026-12-16 | `docs/WEB.md`, `docs/PENDIENTE.md`, `src/config.py`, repo `mcoderv/CARRO_DATA_WEB_VE` |
| D-055 | Reproceso puntual de días pasados desde los crudos de R2 con la lógica vigente (D-053). Ejecutada y aceptada el 2026-12-16 sobre 2026-12-11 a 2026-12-15 | 2026-12-16 | `src/reproceso.py`, `tests/test_reproceso.py`, `docs/PENDIENTE.md`, `docs/ARQUITECTURA.md` |
| D-056 | Modelos vigilados pasan de 2 a 15 (Fase 1 C1): top 15 por fichas activas exactas marca+modelo en el catálogo público del 2026-12-17 (4.381 fichas; suma 1.841), igualdad normalizada sin alias ni subcadenas; contrato v1 intacto | 2026-12-17 | `src/config.py`, `tests/test_config.py`, `tests/test_idempotencia.py`, `src/main.py`, `docs/DECISIONES.md`, `docs/PENDIENTE.md`, `docs/ESTADO.md`, `README.md`, `docs/WEB.md`, `docs/CONTRATO-DATOS.md`, `docs/ARQUITECTURA.md`, `docs/HANDOVER-IA.md` |
| D-057 | Etiquetas visibles vs. nombres internos del contrato v1: la web puede cambiar copy visible ("Retirados", "Modelos seleccionados", etc.) sin renombrar campos del JSON ni claves internas; cualquier renombre interno exige contrato v2 o decisión explícita | 2026-12-17 | `docs/CONTRATO-DATOS.md`, `docs/WEB.md`, `docs/DECISIONES.md`, `docs/ESTADO.md`, `docs/HANDOVER-IA.md` |
| D-058 | Modelos seleccionados pasan de 15 a 9 (revisión de D-056): 6 primeros por fichas activas más Chevrolet Aveo, Ford Explorer y Chevrolet Optra; catálogo público del 2026-12-17 (4.397 fichas; suma 1.410), igualdad normalizada sin alias ni subcadenas; contrato v1 y etiquetas visibles (D-057) intactos | 2026-12-17 | `src/config.py`, `tests/test_config.py`, `public/index.html` (repo web), `docs/DECISIONES.md`, `docs/PENDIENTE.md`, `docs/ESTADO.md`, `README.md`, `docs/WEB.md`, `docs/CONTRATO-DATOS.md`, `docs/ARQUITECTURA.md`, `docs/PLAN.md`, `docs/HANDOVER-IA.md` |
| D-059 | Nueva identidad visual del reporte: encabezado blanco, logo morado (`public/logo.png`) y título "REPORTE DIARIO DEL MERCADO AUTOMOTRIZ VENEZOLANO (versión beta)"; paleta morada derivada del logo (`#9440dd` acento) en index, metodo y favicon; sin tocar lógica JS, contrato ni etiquetas D-057 | 2026-12-17 | `public/index.html`, `public/metodo.html`, `public/favicon.svg`, `public/logo.png` (repo web), `docs/DECISIONES.md`, `docs/WEB.md`, `docs/ESTADO.md`, `docs/HANDOVER-IA.md` |
| D-060 | Retirar el `og.png` no aprobado y las meta de imagen social: eliminado `public/og.png` y retiradas `og:image`, `og:image:width/height/alt`, `twitter:image` y `twitter:card`; conservadas el resto de meta OG/Twitter; sin imagen social hasta nueva aprobación del dueño | 2026-12-17 | `public/index.html`, `public/metodo.html`, `public/og.png` (repo web), `docs/DECISIONES.md`, `docs/WEB.md`, `docs/ESTADO.md`, `docs/HANDOVER-IA.md` |
| D-061 | Alcance y experiencia pública orientada a concesionarios (APROBADA el 2026-12-18, opción 1 y decisión 3a): portada gratuita para comprar y vender, nuevos y usados separados, nacional primero, sin bloques técnicos ni la palabra "margen"; `metodo.html` sale de la navegación y queda accesible; contrato v1 y etiquetas D-057 intactos | 2026-12-18 | `docs/AJUSTE-WEB-VENDEDORES.md`, `docs/WEB.md`, `public/index.html` (repo web) |
| D-062 | Reglas de datos, nuevos/usados, atípicos y umbrales de muestra (APROBADA el 2026-12-18, opción 1 y decisiones 1a/2a): nuevo = año actual o posterior o km 0, usado = años anteriores; excluir de medianas <$3.000 y >$200.000; n≥20 mediana + P25/P75, n 10-19 mediana con sello "muestra preliminar", n<10 oculta; sin medianas por versión | 2026-12-18 | `docs/REGLAS-CALIDAD.md`, `src/calidad/reglas.py`, `src/config.py`, `docs/AJUSTE-WEB-VENDEDORES.md` |
| D-063 | Backfill de `listing/{slug}`, condición legal, D1 aditiva, crudo R2 y ejecución manual por lotes (APROBADA el 2026-12-18, opción 1 y decisión 4a): se solicita autorización escrita a Conduce (cláusula 14.3); mientras tanto solo E1 y E3 con el feed actual; backfill y llamadas automatizadas bloqueados hasta autorización; límite 200 por ventana con reinicio no confirmado; 150-160 fichas/día en tandas de 30-50, idempotencia y checkpoint por slug; solo ciudad y tipo de vendedor | 2026-12-18 | `src/extracto/cliente_api.py`, `src/almacenamiento/d1.py`, `src/almacenamiento/r2.py`, `docs/AJUSTE-WEB-VENDEDORES.md` |
| D-064 | Contrato aditivo v1, documentación, evidencia y cierre (APROBADA el 2026-12-18, opción 1): solo añadir campos, nunca renombrar ni eliminar; cierre con matriz, acta, gates, verificación en producción y aprobación del dueño con salida real | 2026-12-18 | `docs/CONTRATO-DATOS.md` v1, `docs/AJUSTE-WEB-VENDEDORES.md`, `docs/DECISIONES.md`, `docs/PENDIENTE.md` |

---

## 5. DECISIONES

### D-001: Usar dos buckets R2 separados (privado y público)
**Fecha:** 2026-12-01  
**Contexto:** Cloudflare R2 no tiene permisos por objeto. Al conectar un bucket a un dominio público, **todo** su contenido queda expuesto. El pipeline necesita guardar snapshots crudos (que nunca deben ser públicos) y, a la vez, servir JSON al público.  
**Opciones:**  
1. Un solo bucket con todos los archivos (crudos + JSON públicos)  
2. Dos buckets: `conduce-raw` (privado) y `conduce-publico` (público)  
**Decisión:** Opción 2  
**Justificación:** Los snapshots crudos no deben ser públicos. La separación garantiza seguridad sin complejidad adicional: ambos buckets caben en los 10 GB gratuitos de R2.  
**Consecuencias:** Es necesario crear dos buckets en Cloudflare. El workflow escribe en ambos, con credenciales scopeadas a escritura. La web nunca puede leer `conduce-raw`.  
**Versión afectada:** ARQUITECTURA.md v1

---

### D-002: GitHub Actions como único disparador; Render fuera del MVP
**Fecha:** 2026-12-01  
**Contexto:** La visión original contemplaba Render para la ejecución programada. El plan gratuito de Render cubre web services, no cron jobs, y las instancias gratuitas se duermen a los 15 minutos sin tráfico.  
**Opciones:**  
1. Render como scheduler + GitHub Actions como backup  
2. GitHub Actions como único disparador, Render fuera del MVP  
**Decisión:** Opción 2  
**Justificación:** Un job que corre 1 vez cada 24 horas y dura ~2 minutos encaja perfectamente en Actions (~60 min/mes frente a los 2.000 disponibles). Eliminar Render reduce piezas móviles y, por tanto, puntos de fallo.  
**Consecuencias:** Menos piezas móviles, menos coste operativo y menos mantenimiento. Render queda disponible para una API futura si el proyecto lo requiere. UptimeRobot asume su rol natural: vigilar y avisar, no disparar.  
**Versión afectada:** ARQUITECTURA.md v1

---

### D-003: Repositorio privado para el pipeline
**Fecha:** 2026-12-01  
**Contexto:** GitHub Actions desactiva automáticamente los cron en repositorios públicos tras 60 días sin actividad. El pipeline debe correr todos los días sin mantenimiento.  
**Opciones:**  
1. Repositorio público con workflow keepalive  
2. Repositorio privado  
**Decisión:** Opción 2  
**Justificación:** La auto-desactivación por inactividad afecta **solo** a repos públicos. En privado, el límite de 2.000 min/mes es más que suficiente (~60 min/mes estimados) y los secretos no requieren ningún mecanismo extra de rotación.  
**Consecuencias:** El código del pipeline no es público. Esto es aceptable: el valor del proyecto está en los datos publicados, no en el código. Requiere plan de GitHub con Actions habilitadas para el repo.  
**Versión afectada:** ARQUITECTURA.md v1

---

### D-004: Separar "guardar" de "publicar"
**Fecha:** 2026-12-01  
**Contexto:** La web en Cloudflare Pages consume datos que cambian cada 24 horas. Rediseployar la página cada día sería frágil y caro en mantenimiento.  
**Opciones:**  
1. La web lee directamente de D1  
2. El pipeline escribe en almacenamiento y publica JSON; la web solo lee  
**Decisión:** Opción 2  
**Justificación:** Separar el almacenamiento del mecanismo de publicación permite que la web se despliegue **una vez** y lea siempre datos frescos. Además habilita el reprocesamiento: si mañana cambian las reglas de calidad, el histórico se recalcula desde los crudos sin volver a tocar la API.  
**Consecuencias:** La web nunca se redespliega por una corrida diaria. Cada corrida escribe tres archivos JSON que son la única superficie pública de datos.  
**Versión afectada:** ARQUITECTURA.md v1, PLAN.md v1.0

---

### D-005: Separación en capas Bronze / Silver / Gold (R2 / D1 / JSON)
**Fecha:** 2026-12-01  
**Contexto:** Se separan dos responsabilidades distintas: conservar la verdad original de la API y publicar métricas calculadas. Mezclarlas impide auditar y reprocesar.  
**Opciones:**  
1. Almacenar todo en un único almacén  
2. Bronze (crudos en R2) → Silver (validados) → Gold (métricas y JSON públicos)  
**Decisión:** Opción 2  
**Justificación:** Es el modelo de capas estándar en ingeniería de datos y encaja con los límites gratuitos: R2 para volumen (10 GB, <1 GB/año estimado) y D1 para consultas SQL (500 MB por DB, pocos MB/año).  
**Consecuencias:** Cada capa tiene su propósito y su repositorio. El crudo es inmutable; los cambios de reglas se aplican reprocesando.  
**Versión afectada:** PLAN.md v1.0

---

### D-006: Solo `/catalog` y `/sale-prices` en el MVP
**Fecha:** 2026-12-01  
**Contexto:** El extractor original del usuario también consultaba `/referrals/cars`, `/referrals/ticker` y las fichas individuales `/landing/listing/{slug}`. Cada endpoint adicional multiplica peticiones contra un límite de tasa.  
**Opciones:**  
1. Extraer las 5 fuentes desde el día 1  
2. Limitar el MVP a `/catalog` + `/sale-prices` (2 peticiones/día)  
**Decisión:** Opción 2  
**Justificación:** Dos peticiones diarias están muy por debajo de cualquier límite razonable y cubren el 100% de las métricas acordadas: total, calidad, precios, presencia y movimiento. Las fuentes restantes son un **plus** de contenido, no un requisito.  
**Consecuencias:** `/referrals/cars`, `/referrals/ticker` y las fichas individuales quedan para la v2 (roadmap). El MVP no se arriesga a agotar la rate limit ni a una ralentización por scraping masivo.  
**Versión afectada:** PLAN.md v1.0

---

### D-007: Cron diario a las 02:30 VET con zona `America/Caracas`
**Fecha:** 2026-12-01  
**Contexto:** Hay que fijar el momento de corte del "día" del reporte. GitHub Actions ejecuta los cron se encola masivamente al inicio de hora.  
**Opciones:**  
1. `0 6 * * *` UTC (minuto :00)  
2. `30 6 * * *` UTC equivalente a 02:30 VET, con zona `America/Caracas` declarada  
**Decisión:** Opción 2  
**Justificación:** El corte en hora venezolana hace que la fecha del reporte tenga sentido local para el usuario y para el público. El minuto :30 evita el pico de carga de GitHub al inicio de hora, lo que reduce el riesgo de retraso o cancelación del job. Declarar la zona IANA en el cron evita tener que recalcular el offset cada vez que Venezuela cambie de horario.  
**Consecuencias:** El job arranca a las 06:30 UTC. La fecha del reporte se calcula en VET (UTC-4), no en UTC, para evitar que un job de madrugada caiga en el día equivocado.  
**Versión afectada:** ARQUITECTURA.md v1

---

### D-008: UptimeRobot solo como alerta, no como disparador
**Fecha:** 2026-12-01  
**Contexto:** UptimeRobot puede disparar acciones (webhooks) cuando detecta un cambio en la URL vigilada. La visión original lo mencionaba dentro del flujo de ejecución.  
**Opciones:**  
1. UptimeRobot dispara la corrida y vigila el resultado  
2. UptimeRobot solo vigila `health.json` y avisa cuando aparece `"fallo"`  
**Decisión:** Opción 2  
**Justificación:** Un watchdog que además dispara puede provocar corridas duplicadas o en cadena. Con un solo disparador (D-002) el sistema tiene una única fuente de verdad sobre *cuándo* se ejecuta el pipeline. El monitor de tipo *keyword* está incluido en el plan gratuito y revisa cada 5 minutos.  
**Consecuencias:** Cada corrida escribe `health.json`, incluso si falla. Si el cron de GitHub no llegara a dispararse, nadie escribiría ese archivo: ese riesgo residual queda documentado en el PLAN (mitigación futura: heartbeat externo).  
**Versión afectada:** ARQUITECTURA.md v1

---

### D-009: Dominio propio `datosve.maryendigital.com` en vez de `r2.dev`
**Fecha:** 2026-12-01  
**Contexto:** Los buckets de R2 se pueden servir con el subdominio `r2.dev` o con un dominio propio conectado desde el dashboard.  
**Opciones:**  
1. `https://<bucket>.r2.dev/publico/latest.json`  
2. `https://datosve.maryendigital.com/publico/latest.json`  
**Decisión:** Opción 2  
**Justificación:** El subdominio `r2.dev` tiene límite de tasa y **no está pensado para producción**. Con un dominio propio se controla el CORS, se evita depender de una URL que puede cambiar y la URL pública es presentable en el contenido de la web.  
**Consecuencias:** Requiere crear el bucket, conectar el dominio en el dashboard de R2 y activar CORS para el origen `maryendigital.com`. El dominio es un dato de configuración, no un secreto.  
**Versión afectada:** CONTRATO-DATOS.md v1

---

### D-010: Contrato de datos v1 con evolución aditiva y 3 JSON públicos
**Fecha:** 2026-12-01  
**Contexto:** La web necesita consumir métricas del día, la serie histórica y el estado de salud del pipeline. Faltaba definir el contrato exacto.  
**Opciones:**  
1. Un único archivo `datos.json` con todo  
2. Tres archivos: `latest.json`, `history.json`, `health.json`  
**Decisión:** Opción 2  
**Justificación:** Cada archivo tiene un consumidor y una frecuencia distintos: `latest.json` (web, cada corrida), `history.json` (gráficas, cada corrida, ~200 KB/año) y `health.json` (monitor, cada corrida incluso fallida). Separarlos permite que el vigilante lea un archivo diminuto y que la web no descargue la serie completa.  
**Reglas del contrato:**  
- **Evolución aditiva:** se pueden añadir campos nuevos; nunca renombrar ni eliminar dentro de v1. La web ignora campos desconocidos.  
- Conteos: enteros ≥ 0, nunca nulos. Medianas: número en USD o `null` si no hay datos.  
- Fechas de día en hora venezolana (`AAAA-MM-DD`); instantes en UTC con sufijo `Z`.  
- El bloque `movimiento` es `null` solo el primer día (no existe "ayer" contra el que comparar).  

**Consecuencias:** `latest.json` tiene 6 bloques: `meta`, `mercado`, `movimiento`, `cambios_precio`, `modelos`, `calidad`. Invariantes verificables por la web: `total_vehículos = sin_errores + con_errores` y `desaparecidos = desaparecidos_vendidos + desaparecidos_retirados`. Si `history.json` crece, se divide por año (`history-2027.json`) sin romper el contrato.  
**Versión afectada:** CONTRATO-DATOS.md v1

---

### D-011: CORS limitado al dominio `maryendigital.com`
**Fecha:** 2026-12-01  
**Contexto:** Los JSON se sirven desde `datosve.maryendigital.com` y se consumen desde `maryendigital.com`. Son dominios distintos, así que el navegador aplica CORS.  
**Opciones:**  
1. CORS abierto (`*`) por simplicidad  
2. CORS con origen permitido explícito `maryendigital.com`  
**Decisión:** Opción 2  
**Justificación:** Los JSON son públicos por diseño, pero un CORS abierto permite que cualquier sitio los use como proxy. Limitar el origen a los dominios propios mantiene el control sin afectar a la web.  
**Consecuencias:** Si en el futuro la web se sirve en otro dominio (por ejemplo `www.maryendigital.com`), hay que añadir ese origen a la política CORS del bucket.  
**Actualizado por:** D-039 (2026-12-09) — el bucket ya tenía `www.maryendigital.com` y `ORIGENES_CORS` se alineó con lo medido.  
**Versión afectada:** CONTRATO-DATOS.md v1

---

### D-012: Reglas de calidad en dos niveles: ERROR / ADVERTENCIA
**Fecha:** 2026-12-01  
**Contexto:** El binario que el usuario quiere publicar ("fichas sin errores" vs "fichas con errores") se oscurece si las validaciones mezclan datos imposibles con datos simplemente faltantes.  
**Opciones:**  
1. Un solo nivel: error / sin error  
2. Dos niveles: ERROR (dato imposible o corrupto) y ADVERTENCIA (dato faltante o sospechoso)  
**Decisión:** Opción 2  
**Justificación:** Con dos niveles, el binario público sigue siendo claro y el desglose por regla aporta valor sin contaminarlo. Un vehículo con 3 errores cuenta **una sola vez** en "fichas con error"; "sin errores" incluye a los que solo tienen advertencias.  
**Consecuencias:** El reporte publica `sin_errores`, `con_errores` y `con_advertencias` (subconjunto de `sin_errores`). El desglose por regla se guarda aparte en la tabla `reglas_diarias`. El catálogo completo queda congelado como `rules_v1`.  
**Versión afectada:** REGLAS-CALIDAD.md v1 (`rules_v1`)

---

### D-013: R03: año válido en el rango [1900 … año actual + 1]
**Fecha:** 2026-12-01  
**Contexto:** Se observaron años imposibles en el catálogo real, por ejemplo un Chevrolet Silverado con año `"1415"` (id 10775). El límite superior debe tolerar los "modelos adelantados" comunes en Venezuela.  
**Opciones:**  
1. Rango [1990 … año actual]  
2. Rango [1900 … año actual + 1]  
**Decisión:** Opción 2  
**Justificación:** Un piso de 1900 es holgado pero seguro (no hay vehículos de producción en Venezuela anteriores a esa fecha). El techo de año actual + 1 (hoy 2027) absorbe el patrón local de publicar el próximo modelo antes de que esté disponible.  
**Consecuencias:** El techo es dinámico: se calcula con la fecha de ejecución, no como constante fija, para no quedar obsoleto en el futuro. Un año no numérico o fuera del rango es ERROR.  
**Versión afectada:** REGLAS-CALIDAD.md v1 (`rules_v1`)

---

### D-014: R09: versión "sucia" clasificada como ERROR
**Fecha:** 2026-12-01  
**Contexto:** Algunas fichas traen en `version` texto que no describe una versión: por ejemplo `"#toyotakavak #barquisimeto"` (Hilux id 11550) o `"2025!"` (Baleno id 10738).  
**Opciones:**  
1. ADVERTENCIA (dato sospechoso)  
2. ERROR (contenido corrupto visible en la ficha)  
**Decisión:** Opción 2  
**Justificación:** Un hashtag o un texto de promoción en el campo de versión es contenido corrupto, no un dato ausente: el campo existe pero no cumple su función. Es visible para el usuario final en la ficha, por lo que degrada la calidad real del dato.  
**Consecuencias:** La versión vacía (R08) sigue siendo ADVERTENCIA; solo el contenido basura es ERROR. La diferencia importa para la interpretación del reporte: "sin errores" sigue incluyendo fichas con versión vacía.  
**Versión afectada:** REGLAS-CALIDAD.md v1 (`rules_v1`)

---

### D-015: R10: umbrales de precio [$1.000 … $500.000]
**Fecha:** 2026-12-01  
**Contexto:** La propuesta inicial era $100 … $500.000. El usuario señaló que ConduceApp incluye **alquileres de vehículos** con precios cercanos a $100, que no son vehículos en venta.  
**Opciones:**  
1. Umbrales $100 … $500.000  
2. Umbrales $1.000 … $500.000  
**Decisión:** Opción 2  
**Justificación:** El piso de $1.000 separa los precios de alquiler de los de venta sin descartar vehículos legítimos de bajo precio (los más baratos del catálogo rondan los $1.500-$2.000). El techo de $500.000 deja fuera vehículos de lujo o errores de tipeo por un orden de magnitud.  
**Consecuencias:** Los alquileres de ~$100 quedan marcados como atípicos por R10 (ADVERTENCIA), no como error, y **quedan excluidos del cálculo de la mediana** (ver D-017). La distribución real de precios se recalibrará con datos de varias corridas antes de fijar una v2 de las reglas.  
**Versión afectada:** REGLAS-CALIDAD.md v1 (`rules_v1`)

---

### D-016: R07 valida presencia y formato de imagen, sin descargarla
**Fecha:** 2026-12-01  
**Contexto:** Una regla más fuerte sería descargar cada imagen del catálogo para verificar que exista realmente.  
**Opciones:**  
1. Verificar cada imagen descargándola  
2. Validar solo que el campo exista y tenga forma de URL  
**Decisión:** Opción 2  
**Justificación:** Descargar ~3.650 imágenes diarias son 3.650 peticiones contra un límite de 200 por ventana: el costo no compensa el beneficio en el MVP. La validación de que la URL *responde* es una mejora futura, no una necesidad.  
**Consecuencias:** R07 es ERROR (sin imagen no hay ficha publicable). La verificación efectiva de imágenes queda en el roadmap de validación adicional.  
**Versión afectada:** REGLAS-CALIDAD.md v1 (`rules_v1`)

---

### D-017: Mediana de pedido acotada + mediana de cierre del testigo externo
**Fecha:** 2026-12-01  
**Contexto:** El precio pedido incluye alquileres y valores atípicos, que distorsionarían cualquier mediana. Además, el precio pedido no es lo que el mercado realmente paga.  
**Opciones:**  
1. Mediana sobre todos los precios del catálogo  
2. Mediana solo sobre precios en [$1.000 … $500.000], más la mediana de cierre real del feed `/sale-prices`  
**Decisión:** Opción 2  
**Justificación:** Acotar el rango de la mediana hace el número comparable con el resto de la serie. Publicar además la mediana de cierre real (hoy: $15.900 sobre 470 ventas) permite un contenido de alto valor: la diferencia entre lo que se **pide** y lo que se **paga** en el mercado venezolano.  
**Consecuencias:** El contrato publica `mediana_pedido_usd`, `mediana_cierre_usd` y el objeto `rango_mediana` con los umbrales usados, para que la web pueda declarar el criterio. La mediana de cierre puede ser `null` si el feed no trae ventas ese día.  
**Versión afectada:** CONTRATO-DATOS.md v1

---

### D-018: Desaparecidos separados en vendidos confirmados y retirados
**Fecha:** 2026-12-01  
**Contexto:** "Desaparecidos del catálogo" mezcla dos realidades de negocio: vehículos vendidos (ya no están porque se vendieron) y vehículos retirados por el vendedor (ya no están porque nadie los compró).  
**Opciones:**  
1. Un solo contador `desaparecidos`  
2. Dos contadores: `desaparecidos_vendidos` (confirmado contra `/sale-prices`) y `desaparecidos_retirados`  
**Decisión:** Opción 2  
**Justificación:** "Se vendieron X Corollas esta semana" es contenido de mercado accionable; "desaparecieron X" es ambiguo y mezcla dos señales opuestas. Como el MVP ya incluye `/sale-prices`, el cruce por `slug` es barato y añade valor real al reporte.  
**Consecuencias:** Invariante del contrato: `desaparecidos = desaparecidos_vendidos + desaparecidos_retirados`. El cruce de slug entre catálogo y ventas es la fuente de la clasificación.  
**Versión afectada:** PLAN.md v1.0, CONTRATO-DATOS.md v1

---

### D-019: Tabla de presencia en vez de detalle diario completo en D1
**Fecha:** 2026-12-01  
**Contexto:** Para calcular "nuevos vs. ayer" y "desaparecidos vs. ayer" hay dos caminos: guardar el detalle de cada vehículo cada día, o mantener un índice de presencia con primera y última vista.  
**Opciones:**  
1. Detalle completo diario en D1 (~1,3M filas/año)  
2. Tabla `vehículos_vistos` con `primera_vista` y `ultima_vista` (1 fila por vehículo visto alguna vez)  
**Decisión:** Opción 2  
**Justificación:** La opción 1 llenaría una base de datos gratuita (500 MB) en 1-2 años y multiplicaría las escrituras. La opción 2 responde exactamente a las métricas acordadas, ocupa pocos MB en años y además habilita una métrica futura: días en mercado. El detalle completo queda disponible en los crudos de R2.  
**Consecuencias:** `nuevos` = primera vista hoy. `desaparecidos` = última vista ayer y ausente hoy. El histórico detallado se reconstruye desde R2 cuando se necesite.  
**Versión afectada:** Esquema D1 v1

---

### D-020: Tabla `cambios_precio` activa desde el día 1
**Fecha:** 2026-12-01  
**Contexto:** Los cambios de precio respecto a la última vista permiten contenido tipo "bajadas de precio de la semana". La tabla fue propuesta como opcional.  
**Opciones:**  
1. Activarla desde el día 1  
2. Dejarla para una versión posterior  
**Decisión:** Opción 1  
**Justificación:** El costo es marginal: solo escribe una fila cuando el precio cambia frente al último valor conocido (que ya está en `vehículos_vistos`). Una vez que exista el histórico, saber "qué bajó de precio" es una pregunta que solo se puede responder con los datos acumulados desde el primer día.  
**Consecuencias:** Se registra el evento solo cuando hay cambio real (PK: `id_vehículo` + `fecha`), con `precio_anterior`, `precio_nuevo` y `delta_pct`. El reporte publica `total`, `bajadas` y `subidas`.  
**Versión afectada:** Esquema D1 v1

---

### D-021: Modelos vigilados en configuración, no en el esquema
**Fecha:** 2026-12-01  
**Contexto:** El usuario pidió seguimiento específico de Toyota Corolla y Toyota 4Runner. La definición de "modelos vigilados" podría vivir en el esquema de base de datos o en un archivo de configuración.  
**Opciones:**  
1. Tabla o columna fija en D1 con los modelos vigilados  
2. Lista en `config.py`  
**Decisión:** Opción 2  
**Justificación:** La lista es un parámetro de negocio, no una estructura de datos. En configuración, añadir un modelo mañana es cambiar una constante, sin migración SQL ni versión de esquema. La tabla `metricas_modelo` está preparada con PK por fecha + marca + modelo.  
**Consecuencias:** `metricas_modelo` es genérica: admite cualquier cantidad de modelos vigilados. Un modelo puede tener distinta granularidad de coincidencia (marca + modelo exacto vs. con substring), lo que se define en configuración.  
**Versión afectada:** ARQUITECTURA.md v1

---

### D-022: Archivado acumulado del feed `/sale-prices`
**Fecha:** 2026-12-01  
**Contexto:** El feed de precios de cierre tiene una **ventana móvil** (hoy: 2026-06-01 → 2026-11-28). Lo que sale de la ventana desaparecería si solo se guardara el snapshot del día.  
**Opciones:**  
1. Guardar cada día solo el snapshot del feed  
2. Archivar cada venta de forma acumulativa en la tabla `ventas_reales`  
**Decisión:** Opción 2  
**Justificación:** El snapshot diario es inmutable pero parcial. La tabla `ventas_reales` (PK: `slug`) acumula cada venta con precio, fecha, km, marca, modelo, versión, año y tipo: es el dataset permanente de cierres reales aunque el feed rote. Crece ~1.000 filas/año.  
**Consecuencias:** El feed se archiva **verbatim** (sin aplicar reglas de calidad): sus anomalías —un Lancer con mínimo $70, una Tucson con 1.400.000 km— se filtran al analizar, no al capturar. Las reglas propias del feed de ventas quedan para una v2 de las reglas. El feed **no trae `id`**: la llave es el `slug`.  
**Versión afectada:** Esquema D1 v1

---

### D-023: D1 vía API REST HTTP con token de permisos mínimos y escrituras por lotes
**Fecha:** 2026-12-01  
**Contexto:** Cloudflare D1 no ofrece un driver nativo de Python equivalente al de SQLite. La alternativa es `wrangler` desde la línea de comandos.  
**Opciones:**  
1. Ejecutar `wrangler d1 execute` como subproceso  
2. Llamar a la API REST de D1 por HTTP  
**Decisión:** Opción 2  
**Justificación:** La API HTTP con un token de permisos mínimos es más controlable y portable que depender de un binario de Node en el runner. Permite además enviar loteas: escribir fila por fila serían ~3.700 llamadas HTTP por corrida, impracticable.  
**Consecuencias:** Se requiere `CF_API_TOKEN` con permiso de edición sobre D1 y `CF_D1_DATABASE_ID`, ambos como Secrets de GitHub. Las escrituras van por lotes. El token nunca se expone en el repo ni en la web.  
**Versión afectada:** ARQUITECTURA.md v1

---

### D-024: Idempotencia por fecha; los días fallidos no generan reporte
**Fecha:** 2026-12-01  
**Contexto:** Un job puede reejecutarse (botón manual, reintento del scheduler, error de red). Y una corrida puede fallar a medio camino.  
**Opciones:**  
1. Cada corrida inserta filas nuevas  
2. La fecha de reporte (VET) es única: reejecutar el mismo día reemplaza; los fallos no generan reporte  
**Decisión:** Opción 2  
**Justificación:** Con la fecha como clave, reejecutar el mismo día es seguro. Y si la extracción falla, la corrida queda registrada como "fallo" **sin tocar** presencia ni reporte: el histórico nunca se contamina con ceros falsos. El hueco en la serie es visible y honesto.  
**Consecuencias:** La tabla `corridas` guarda el historial de todas las ejecuciones (incluidas fallidas) para auditoría, mientras que `reporte_diario` solo tiene días exitosos. Si ayer falló, el reporte compara contra el **último día exitoso** y lo declara en `fecha_comparacion`. La web muestra aviso de datos desactualizados si `fecha_reporte` tiene más de 48 horas.  
**Versión afectada:** PLAN.md v1.0

---

### D-025: Web sin backend: consumo por `fetch()` de JSON públicos
**Fecha:** 2026-12-01  
**Contexto:** La web es estática y vive en Cloudflare Pages. Debe mostrar el reporte del día sin depender de un servidor de aplicación.  
**Opciones:**  
1. Backend en Render que consulta D1 y sirve la API  
2. La página hace `fetch()` directo a los JSON públicos de R2  
**Decisión:** Opción 2  
**Justificación:** Elimina el backend del MVP: menos piezas, menos coste, menos modos de fallo. La web queda como una página estática que lee datos frescos sin redeploy.  
**Consecuencias:** La página debe manejar el caso "sin datos todavía" y el de "datos desactualizados" (regla de honestidad visual: si `fecha_reporte` supera las 48 horas, se avisa en vez de fingir frescura). El selector ES/EN actual queda intacto; el reporte se muestra en español por ahora, con el bilingüe en el roadmap. `history.json` alimentará las gráficas de tendencias cuando llegue la fase estética.  
**Versión afectada:** PLAN.md v1.0

### D-026: Caché de extracción solo en desarrollo local
**Fecha:** 2026-11-30  
**Contexto:** El extractor original del usuario guardaba las respuestas en disco con TTL (6 h para listados, 24 h para fichas) para poder reanudar una corrida interrumpida sin volver a gastar peticiones. La decisión pendiente era si esa caché debía existir también en el runner de GitHub Actions.  
**Opciones:**  
1. Caché activa en local y en GitHub Actions  
2. Caché activa solo en desarrollo local, desactivada en CI  
3. Sin caché en ningún entorno  
**Decisión:** Opción 2  
**Justificación:** En el cron diario solo interesa el dato fresco. Un archivo de caché en el runner añade estado en disco que confunde el diagnóstico de fallos: ante un valor raro, no se puede distinguir si es el dato de hoy o uno de hace seis horas. En local la caché sí es una ayuda real de productividad: permite depurar el parser sin gastar peticiones y reanudar una corrida interrumpida.  
**Consecuencias:** `src/config.py` expone `cache_habilitada()`, que devuelve `False` en cuanto detecta `GITHUB_ACTIONS=true`, y se puede forzar con la variable de entorno `CACHE_HABILITADA=1|0`. El runner de producción nunca escribe en `data/`: cada corrida lee siempre la fuente vigente. `data/cache/` permanece en `.gitignore`.  
**Versión afectada:** ARQUITECTURA.md v1.1, `src/config.py`

### D-027: Coincidencia de modelo por igualdad normalizada, con alias explícitos
**Fecha:** 2026-11-30  
**Contexto:** Para el desglose de Toyota Corolla y Toyota 4Runner hay que decidir cómo se compara el campo `model` de la API con el modelo vigilado. La pregunta abierta (P-003) era si la coincidencia sería por igualdad exacta o por subcadena. La decisión se tomó **midiendo el catálogo real**, no por intuición.  
**Opciones:**  
1. Subcadena: `"corolla" in model` — más simple de escribir  
2. Igualdad exacta: `model == "Corolla"`  
3. Igualdad exactificada con lista de alias declarados a mano  
**Decisión:** Opción 3  
**Justificación:** Medido sobre los 3.963 vehículos del catálogo real, el campo `model` viene limpio (609 modelos distintos, ninguno vacío) y trae tres valores para los dos modelos vigilados: `Corolla` (292), `Corolla Cross` (111) y `4Runner` (308). La subcadena contaría **403** Corolla en lugar de **292**: los 111 `Corolla Cross` son un crossover distinto del sedán, así que el conteo quedaría inflado un **38%**. La igualdad es correcta, y los alias permiten admitir de forma explícita y auditable una variante si la fuente la introduce (por ejemplo `Corolla 1.8`), sin que el código tenga que subcadena nunca.  
**Consecuencias:** La comparación se hace sobre texto normalizado (recortado, sin tildes, con espacios colapsados y en mayúsculas) porque la fuente no es uniforme: hay marcas en mayúsculas (JAC, BMW, MG, KTM) y 65 modelos con capitalización irregular (`frontier pro`, `320i`, `FJ Cruiser`). `Corolla Cross` queda **fuera** del conteo de Corolla y se cuenta como otro modelo. `src/config.py` expone `ModeloVigilado(marca, modelo, alias)`: añadir un alias es cambiar una constante. Un alias habilita **exactamente** esa forma, nunca una subcadena.  
**Versión afectada:** ARQUITECTURA.md v1.1, REGLAS-CALIDAD.md v1.1, `src/config.py`, `src/utilidades.py`

---

### D-028: El Corolla año 2029 cuenta como error; el techo de R03 se queda en +1
**Fecha:** 2026-12-03  
**Contexto:** R03 marca como ERROR todo año fuera de `[1900 … año actual + 1]`. En el catálogo medido hay tres casos: un Chevrolet Silverado con año 1415, un Empire Kee Horse con año 2506 y un Toyota Corolla con año 2029 (id 10884). Los dos primeros son corrupción evidente; el tercero se discutió como posible "modelo adelantado" legítimo. `docs/TRAMPAS-DE-DATOS.md` anotaba que, de aceptarse, bastaba subir el margen a +2.  
**Opciones:**  
1. Mantener el margen en +1 (techo 2027) y contar el Corolla 2029 como error  
2. Subir el margen a +2 (techo 2028) y tratar el 2029 como válido  
3. Subir el margen a +3 (techo 2029) y tratar el 2029 como válido  
**Decisión:** Opción 1  
**Justificación:** El owner razona que lo más probable es que el año 2029 del Corolla sea un error de la ficha y no un "modelo adelantado". Es además la lectura conservadora: un año imposible real se cuenta como error de todos modos, mientras que un "modelo adelantado" legítimo se pierde por un día. Se mantiene D-013 sin cambios y no hay reprocesado de histórico.  
**Corrección de la documentación previa:** la vía que se había anotado (+2) era incorrecta: con el año actual 2026, `ANIO_MAX_OFFSET = 2` fija el techo en **2028** y el Corolla 2029 seguiría entrando como ERROR; admitirlo exigiría **+3**. La sugerencia queda anulada en `docs/TRAMPAS-DE-DATOS.md`.  
**Consecuencias:** `ANIO_MAX_OFFSET` sigue en 1 y el techo se calcula con la fecha de ejecución (`anio_max()`). El conteo de R03 varía con el estado de la fuente (el Corolla 2029 aparece y desaparece del catálogo según el día): la línea base del 30-nov-2026 registró 3 casos y la del 03-dic-2026, 2. El `Corolla Cross` **sigue sin vigilarse** por separado (aplazado por el owner el 03-dic-2026; `MODELOS_VIGILADOS` no cambia).  
**Versión afectada:** REGLAS-CALIDAD.md v1.1, TRAMPAS-DE-DATOS.md v1.1, `src/config.py` (sin cambios)

---

### D-029: Cliente HTTP con urllib de la libreria estandar y User-Agent propio
**Fecha:** 2026-12-03  
**Contexto:** La pieza 3 de la Fase 2 (`src/extracto/cliente_api.py`) es la unica que habla con la red. `docs/ARQUITECTURA.md` (secciones 4 y 10) deja abiertas dos decisiones: si usar `urllib` de la libreria estandar o `requests`, y como se verifica que la respuesta tenga la forma esperada. Medir la API antes de escribir el codigo dio dos hechos que condicionan el diseno: (1) con el User-Agent por defecto de Python (`Python-urllib/3.11`) la API responde **403 Forbidden**, y con el propio responde 200; (2) `/landing/sale-prices` devuelve `data.models` (agregados por modelo) y `data.sales` (ventas individuales), y solo la segunda lista trae `slug`, `price` y `sold_date`.  
**Opciones:**  
1. `requests` (dependencia externa) o `urllib` (libreria estandar)  
2. Verificacion de esquema tomando "la primera lista que aparezca", o con una ruta explicita declarada por el llamador  
**Decisión:** Opcion 1 = `urllib` de la libreria estandar; opcion 2 = ruta explicita.  
**Justificación:** `urllib` evita una dependencia externa en el unico punto donde el pipeline puede fallar por falta de una instalacion. La ruta explicita evita el error que la medicion hace evidente: tomar `data.models` por error produce 169 "ventas" sin un solo `slug`. Ademas, el 403 por User-Agent es una trampa silenciosa: no es un fallo de red ni un limite de tasa, asi que se documenta como trampa medida.  
**Consecuencias:** `src/extracto/cliente_api.py` no importa `requests`: el transporte real usa `urllib.request` y envia siempre `config.HTTP_USER_AGENT` (D-029 deja `requests` como opcion para el cliente de D1, que es la pieza 11). El cliente no sabe que es un catalogo ni una venta: el llamador declara `campos_esperados` y `ruta_items` (`("data",)` para el catalogo, `("data", "sales")` para las ventas). La verificacion es estricta a proposito: si falta la clave pedida, la lista llega vacia o el primer registro no trae los campos esperados, la corrida falla con un mensaje claro en vez de producir ceros (un vehículo sin `price` lo detecta la regla R04, no un esquema roto). Dos politicas internas quedan en el modulo porque no son parametros del pipeline: `RETRY_AFTER_MAX_S` (300 s, tope para que un `Retry-After` enorme no deje el cron colgado) y `JITTER` (0,25). El reloj, el transporte y la espera son inyectables, de modo que las pruebas corren sin red y sin esperar de verdad. `docs/ARQUITECTURA.md` seccion 4 ya admitia `urllib` de la libreria estandar, asi que no requiere cambio.  
**Versión afectada:** TRAMPAS-DE-DATOS.md v1.1, AGENTS.md, PENDIENTE.md, ESTADO.md, README.md, `src/extracto/cliente_api.py`

---

### D-030: `fuentes.py` devuelve verbatim y expone la respuesta completa para archivar
**Fecha:** 2026-12-03  
**Contexto:** La pieza 4 (`src/extracto/fuentes.py`) da acceso a las dos fuentes: el catálogo y el feed de ventas. `docs/ARQUITECTURA.md` (sección 5) fija que su salida es `list[dict]` y que devuelve la respuesta **verbatim**. Pero el crudo que se archiva en R2 es "la respuesta verbatim de `/landing/catalog`" (secciones 8 y 9), no la lista re-serializada: si solo existiera la lista, el archivo perdería el envoltorio (`success`, `summary`) y no sería la respuesta, sino una reconstrucción.  
**Opciones:**  
1. Solo `catalogo()` y `ventas()`, con la lista  
2. La lista, más una función que devuelve la respuesta completa con el cuerpo crudo en bytes  
**Decisión:** Opción 2: `catalogo()` y `ventas()` devuelven la lista; `respuesta_catalogo()` y `respuesta_ventas()` devuelven la respuesta completa.  
**Justificación:** El archivo crudo tiene que ser lo que mandó el servidor, byte a byte, para que el SHA-256 sea el del original y para que reprocesar el histórico no dependa de cómo se serialice el JSON en Python. Re-serializar la lista pierde bytes y el envoltorio.  
**Consecuencias:** `RespuestaAPI` (en `src/extracto/cliente_api.py`) gana el campo `cuerpo: bytes`, y la clase de respuesta cruda pasa a ser pública (`RespuestaCruda`) porque las pruebas tienen que construir respuestas falsas. **Una petición por endpoint:** llamar a `catalogo()` y a `respuesta_catalogo()` son dos peticiones (en local la caché las hace gratis; en CI no hay caché, y el presupuesto documentado de 2 peticiones por corrida se multiplicaría por dos). La capa de archivo debe llamar a `respuesta_*` una vez y sacar de ahí tanto los registros como los bytes. `catalogo()` y `ventas()` devuelven los mismos objetos que envió la API: sin copias, sin limpios. El precio 0, la ciudad con el string `"None"` y el año 1415 llegan intactos a las reglas R03, R04 y R14, que son quienes deciden.  
**Versión afectada:** ARQUITECTURA.md v1.1, DECISIONES.md, PENDIENTE.md, ESTADO.md, AGENTS.md, README.md, `src/extracto/fuentes.py`, `src/extracto/cliente_api.py`

---

### D-031: Un único comando de verificación del proyecto
**Fecha:** 2026-12-03  
**Contexto:** El proyecto tiene cinco comprobaciones (los cuatro módulos con autoverificación y el verificador de coherencia). Cada módulo conserva su comando propio porque **cada pieza tiene que poder probarse sola** (criterio de `docs/PENDIENTE.md`). Pero recordar cinco comandos antes de cada commit es fricción real, y la cadena con `&&` de `AGENTS.md` solo funciona en CMD, no en PowerShell ni en Linux.  
**Opciones:**  
1. Dejar los cinco comandos y la cadena con `&&`  
2. Un corredor que corra los cinco y devuelva un único código de salida  
3. Unir los módulos para reducir el número de comprobaciones  
**Decisión:** Opción 2: `scripts/verificar_todo.py`. Los módulos **no** se tocan.  
**Justificación:** La estructura de módulos es la que garantiza el criterio de construcción pieza a pieza y cada módulo con dependencias distintas: unir el cliente HTTP con las fuentes metería el dominio en la capa de red, y unir las reglas con el evaluador rompería que las reglas no toquen disco ni red. Lo que sobraba no eran los módulos sino los comandos. El corredor usa el mismo intérprete (`sys.executable`), funciona desde cualquier directorio y, cuando algo falla, imprime la salida completa del chequeo que falló: el diagnóstico no se pierde.  
**Consecuencias:** Un solo comando antes de cada commit, en Windows, Linux y CI por igual. El runner es un corredor, no un sustituto: cada chequeo sigue disponible por separado. Las autoverificaciones de los módulos (721 de las 2.708 líneas del proyecto, un 27 %) siguen siendo mini-suites; cuando se construya `tests/` (pieza 14) se 못하고 a pytest y cada módulo conservará solo un chequeo de humo.  
**Versión afectada:** AGENTS.md, README.md, ESTADO.md, `scripts/verificar_todo.py`

**Actualización (2026-12-09, D-040):** la suite `tests/` ya está en marcha y corre con `unittest` de la
librería estándar, no con pytest (para no añadir dependencias), y el gate único ejecuta ahora las
reglas, el evaluador y la suite completa.

---

### D-032: El techo de R03 se ancla a la fecha del snapshot, no a la de ejecución
**Fecha:** 2026-12-08  
**Contexto:** El techo del rango de años válidos (R03) es dinámico: `anio_max()` = año actual + 1 (D-028). Se calculaba con la **fecha de ejecución**, así que reprocesar un crudo antiguo volvía a evaluar con un techo mayor y la serie histórica se movía sola: un vehículo de 2028 era ERROR el día que se publicó y dejaba de serlo al reprocesarlo un año después. El catálogo no lo advertía, y el crudo de R2 es inmutable: justo lo que hace posible el reprocesado.  
**Opciones:**  
1. Techo con la fecha de ejecución (lo que había)  
2. Techo con la fecha del snapshot: el día al que pertenecen los datos  
3. Guardar el techo usado dentro del propio crudo y leerlo al reprocesar  
**Decisión:** Opción 2. El techo derivado se publica en el bloque `meta` del reporte, de modo que la web puede declarar con qué criterio se calculó.  
**Justificación:** Es la única que hace que el reprocesado sea **reproducible**: los crudos son inmutables y la fecha del snapshot está en su nombre, así que el mismo crudo con la misma fecha da siempre los mismos veredictos. La opción 3 da lo mismo con más piezas (un campo más que mantener y que leer). La opción 1 es la que se deja de hacer. Como además cambia la semántica de una regla, la versión del catálogo pasa a `rules_v2`: mezclar series con reglas distintas sin declararlo es el error más caro de este pipeline (REGLAS-CALIDAD.md, sección 7).  
**Consecuencias:** `src/config.py` gana `ConfigFechada` y `config_con_fecha(fecha)`: una vista de solo lectura que reenvía todo al módulo y solo fija `anio_max()`. **Ninguna regla cambia**, R03 sigue leyendo `cfg.anio_max()`. La corrida diaria no se entera (la fecha del snapshot es la de hoy); el reprocesado es el que cambia. Cada reporte guarda la versión usada, que ahora es `rules_v2`.  
**Versión afectada:** REGLAS-CALIDAD.md v2 (`rules_v2`), `src/config.py`, `src/metricas/diarias.py`

---

### D-033: R12 exige ids distintos: un duplicado de identidad no es un gemelo
**Fecha:** 2026-12-08  
**Contexto:** R12 marca los vehículos gemelo: los que comparten marca, modelo, año, precio y ciudad. El catálogo lo define desde el principio como vehículos **distintos** (`id` diferente), pero la implementación agrupaba por la clave sin comprobar el `id`: un duplicado de identidad con la misma marca, modelo, precio y ciudad activaba **también** R12, y se contaba como gemelo además de como duplicado. Hoy no se manifiesta (R02 = 0 en la línea base del 30-nov-2026), pero inflaría el conteo de gemelos en cuanto aparezca un duplicado.  
**Opciones:**  
1. Dejarlo como está y documentar la limitación  
2. Corregir R12: un grupo solo cuenta si tiene dos o más **ids distintos**  
3. Corregir R12 y cambiar además el nivel de la regla  
**Decisión:** Opción 2. Un grupo con el mismo `id` repetido deja de ser gemelo: de eso se ocupa R02, que ya lo marca como ERROR.  
**Justificación:** El código estaba incumpliendo su propia especificación (P-006). La opción 3 no hace falta: R12 ya es ADVERTENCIA y su conteo no era un error, era una inflación. Con la corrección, el conteo de gemelos pasa a ser el número de fichas realmente repetidas, que es lo que la web necesita para no hacer pasar dos veces por el mismo auto al usuario.  
**Consecuencias:** El cambio **no altera ninguna cifra actual** (R02 = 0 medido), así que la línea base sigue valiendo. La especificación de R12 no se toca, se corrige el código para cumplirla. El test que documentaba el comportamiento pendiente (`test_duplicado_con_misma_clave_activa_r12`) se sustituye por `test_duplicado_no_activa_r12`.  
**Versión afectada:** REGLAS-CALIDAD.md v2 (`rules_v2`), `src/calidad/reglas.py`, `tests/test_evaluador.py`

---

### D-034: El `.env` local se carga al importar `config.py`; el entorno real siempre manda
**Fecha:** 2026-12-08  
**Contexto:** Las credenciales del pipeline son cinco variables de entorno: `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `CF_ACCOUNT_ID`, `CF_API_TOKEN` y `CF_D1_DATABASE_ID`. En GitHub Actions llegan como secrets, pero en el PC del dueño no llegaban de ninguna manera: el archivo `.env` local existía para `wrangler --env-file .env`, y **el código Python no lo leía**. `src/config.py` leía `os.environ` y nada cargaba el archivo, así que `python src\config.py` seguía diciendo "Secrets faltantes" con las cinco líneas presentes en el `.env`.  
**Opciones:**  
1. Exportar las variables a mano en cada terminal (`set ...`)  
2. Un cargador de `.env` propio, solo con la librería estándar  
3. Un cargador de `.env` con `python-dotenv`, más un parser propio de respaldo  
**Decisión:** Opción 3. `src/entorno.py` carga el `.env` **al importar `config.py`**, de modo que en local basta con que el archivo exista en la raíz del repositorio. `python-dotenv` es el backend preferido; si no está instalado, actúa un parser propio con la librería estándar, para que el PC funcione sin instalar nada.  
**Justificación:** El objetivo es que el PC quede usable de verdad para las piezas 10-16, y eso no se cumple con un `set` manual que hay que repetir en cada terminal. La dependencia externa queda como preferencia y no como requisito: `pip install python-dotenv` activa el parser de referencia y, sin él, el propio se comporta igual en el formato habitual (`CLAVE=valor`). Lo que hace que esto sea seguro es una regla fija: **el entorno real manda sobre el archivo**. Si una variable ya existe, el `.env` no la pisa. Así, en GitHub Actions el archivo —que no existe— no puede cambiar nada, y en local un `.env` viejo no puede pisar lo que exportó la consola.  
**Consecuencias:** `src/config.py` gana `CARGA_ENTORNO` (un `ResultadoCarga`) y su sección "Entorno" dice de dónde salió cada variable. `src/entorno.py` es un módulo más: `python src\entorno.py` se autoverifica y entra en el corredor de `scripts/verificar_todo.py`, que pasa de 6 a 7 chequeos. Las pruebas suben de 69 a 92. En CI el archivo no existe y no pasa nada: es el caso normal. El `.env` sigue fuera de git (`.gitignore`) y el módulo nunca imprime su contenido: solo nombres de variables.  
**Versión afectada:** ARQUITECTURA.md v1.2, `src/entorno.py`, `src/config.py`, `tests/test_entorno.py`, `scripts/verificar_todo.py`

---

### D-035: La identidad de presencia es el `id`; el cruce de ventas es por `slug`
**Fecha:** 2026-12-08  
**Contexto:** Para decir qué es nuevo y qué ha desaparecido hace falta una identidad estable de vehículo entre dos días. El catálogo trae `id`; el feed de ventas **no** (D-022) y su llave es el `slug` (D-018). La pieza 8 tiene que fijar las dos cosas, y además qué hacer con los vehículos que no tienen `id`: la regla R01 los marca como ERROR, pero el reporte igual tiene que contarlos en algún sitio.  
**Opciones:**  
1. Identidad por `slug` en todas partes  
2. Identidad por `id` para la presencia y cruce de ventas por `slug`  
3. Identidad por `id` y, para los vehículos sin `id`, cruzarlos por `slug`  
**Decisión:** Opción 2. La presencia se sigue por `id` —la PK de `vehículos_vistos` (D-019)— y el cruce con el feed de ventas es por `slug`, comparado en texto normalizado. Un vehículo sin `id` **no se puede seguir de un día a otro**: no cuenta como nuevo ni como desaparecido, porque no hay manera de saber si estaba ayer.  
**Justificación:** El `id` es la única clave que el catálogo da de forma estable, y es la que ya usa el esquema de D1. El `slug` sirve para el cruce con las ventas precisely porque las ventas no traen `id`. La opción 3 duplicaría la identidad y dejaría dos reglas conviviendo (por `id` y por `slug`) para un caso que además es un error de datos: R01 ya avisa de esos vehículos.  
**Consecuencias:** El primer día, sin catálogo de ayer, el bloque `movimiento` va en `null` y los cuatro campos de movimiento de cada modelo van en `0` (el contrato los exige enteros): la web los ignora cuando `movimiento` es `null`. La mediana de cada modelo reutiliza las reglas de la mediana general (R10 y rango) llamando a la función de la pieza 7, que por eso pasa a ser pública: las dos medianas no pueden divergir. `src/metricas/diarias.py` cambia lo mínimo (dos nombres públicos y una función nueva).  
**Versión afectada:** CONTRATO-DATOS.md v1, ARQUITECTURA.md v1.2, `src/metricas/presencia.py`, `src/metricas/diarias.py`



### D-036: R12 se queda sin `country_id`: la clave es marca, modelo, año, precio y ciudad
**Fecha:** 2026-12-09  
**Contexto:** La clave de gemelo de R12 es `(brand, model, year, price, city_name)`. La auditoría del 2026-12-09 preguntó si no debería incluir además `country_id`: dos vehículos con la misma ciudad homónima pero de países distintos se agruparían como gemelos. Es una pregunta legítima, pero cambia la semántica de una regla congelada.  
**Opciones:**  
1. Dejar la clave como está y dejarlo escrito  
2. Incluir `country_id` en la clave de R12  
**Decisión:** Opción 1. La clave no cambia.  
**Justificación:** El catálogo viene de una sola fuente y es de un solo país: R14 ya marca lo que se escape (`country_id` distinto de Venezuela). Las 8 filas medidas con `country_id` nulo están **ya** marcadas por R06 y R14, así que el dato ausente no se cuela unnoticed. Añadir el país a la clave convertiría una coincidencia de ciudad homónima en un gemelo, y para eso no hay ningún caso medido. Además, cambiar la clave de una regla cambia su semántica: obligaría a publicar un catálogo `rules_v3` y a reprocesar el histórico, con lo que la serie histórica se movería.  
**Consecuencias:** La especificación de `rules_v2` se queda congelada tal cual. Queda escrito aquí para que la pregunta no se reabra en cada auditoría. Si algún día la fuente trae vehículos de otro país, se revisa **con datos**, no por preventiva. **P-008 queda cerrada.**  
**Versión afectada:** REGLAS-CALIDAD.md v2 (`rules_v2`), `src/calidad/reglas.py`

### D-037: `docs/ESTADO.md` es la única fuente de verdad del estado
**Fecha:** 2026-12-09  
**Contexto:** Al cerrar la auditoría del 2026-12-09, el estado del proyecto estaba repetido en cinco sitios: `AGENTS.md`, `README.md`, `docs/PLAN.md`, `docs/HANDOVER-IA.md` y la skill del repo. Cada uno decía una cifra distinta (de "4 de 16" a "8 de 16") y ninguna se actualizaba al ritmo de las piezas. Ningún verificador puede atrapar eso: compara tokens compartidos, no afirmaciones.  
**Opciones:**  
1. Que cada documento mantenga su propia copia del estado  
2. Que un solo documento sea la fuente de verdad y los demás la referencien  
**Decisión:** Opción 2. `docs/ESTADO.md` es la fuente de verdad del estado y de las cifras.  
**Justificación:** Mantener un dato replicado cuesta caro, porque se desincroniza sin que nada avise: el mismo repositorio llegó a decir "4 de 16", "6 de 16" y "8 de 16" en tres ficheros a la vez. Referenciar es más barato de mantener y deja una sola línea que corregir.  
**Consecuencias:** `AGENTS.md`, `README.md`, `docs/PLAN.md`, `docs/HANDOVER-IA.md` y la skill del repo dejan de repetir cifras y pasan a apuntar a `docs/ESTADO.md`. Si un número aparece en dos sitios, es un defecto. La cifra de piezas del encabezado de este documento es la excepción consciente: se escribe aquí y no en los demás.  
**Versión afectada:** AGENTS.md, README.md, docs/PLAN.md, docs/HANDOVER-IA.md, `.opencode/skills/carro-data-ve.md`
**Estado:** sustituida por **D-041** (2026-12-09): el estado del proyecto vive ahora en `docs/PENDIENTE.md`. Se conserva porque su número ya estaba publicado y un número de decisión no cambia de significado.

### D-038: `base_mediana` entra en el bloque `mercado` del contrato v1 (campo 57)
**Fecha:** 2026-12-09
**Contexto:** El contrato de datos v1 mencionaba `base_mediana` en los casos límite ("ningún
vehículo cumple el rango de la mediana → `mediana_pedido_usd = null`, `base_mediana = 0`") y la
base de datos tiene la columna `base_mediana`, pero **ningún bloque del contrato publicado la
contiene**: el JSON nunca la llevaría. Quien construyera la web esperando ese dato se encontraría
con un campo que no llega.
**Opciones:**
1. Publicarlo como campo nuevo del bloque `mercado` (v1 es aditivo: añadir está permitido)
2. Retirarlo del contrato y dejar la columna solo en la base de datos
**Decisión:** Opción 1.
**Justificación:** Es exactamente para lo que existe la evolución aditiva: la columna ya está en
D1, el dato se calcula sin coste extra y publicar el tamaño de la muestra permite que la web
declare sobre cuántos vehículos se calculó la mediana, en lugar de presentar un número sin
contexto. La alternativa (retirarlo del contrato) sería borrar una referencia útil para que el
documento encaje con el código, al revés de lo que manda este repo: si el documento y el código
se contradicen, el que tiene que cambiar es el código.
**Consecuencias:** El contrato v1 pasa de **56 a 57 campos**. `src/metricas/diarias.py` calcula la
muestra y la publica en `mercado()`; la mediana se calcula una sola vez y de esa misma lista sale
el tamaño. El contrato documenta la invariante "si hay mediana, hay muestra". La pieza 12
(`publicacion/reporte.py`) ya solo tiene que copiar el bloque.
**Versión afectada:** CONTRATO-DATOS.md v1, `src/metricas/diarias.py`, `tests/test_metricas_diarias.py`

### D-039: `ORIGENES_CORS` refleja el CORS real del bucket `conduce-publico`
**Fecha:** 2026-12-09
**Contexto:** `src/config.py` declaraba un solo origen CORS (`https://maryendigital.com`) mientras
el bucket `conduce-publico` tiene dos (`https://maryendigital.com` y
`https://www.maryendigital.com`). La guía de infraestructura registraba los dos, el código uno, y
nadie lo había leído desde fuera: una contradicción sin resolver (P-007). Si la web se sirviera en
`www.maryendigital.com`, el `fetch()` de los JSON fallaría por CORS.
**Opciones:**
1. Dejar la constante como estaba y anotar la discrepancia
2. Medir el CORS real y alinear la constante con él
3. Cambiar el CORS del bucket para que coincida con la constante
**Decisión:** Opción 2.
**Justificación:** El bucket es la fuente de verdad de lo que el navegador acepta. Cambiar la
infraestructura para que cuadre con una suposición de código sería al revés de lo que manda este
repo. La medición del 2026-12-09 (`wrangler r2 bucket cors list conduce-publico --env-file .env`)
da dos orígenes y solo `GET` y `HEAD`: exactamente lo que la web necesita y lo que ya exigía
D-011 (CORS restringido).
**Consecuencias:** `ORIGENES_CORS` pasa a tener los dos orígenes y su comentario dice que refleja
lo medido. Sigue siendo una constante **declarativa**: ningún código la consume, porque no hay
ningún paso del repo que configure el bucket (eso se hace a mano con `wrangler`). **El CORS del
bucket no se toca: ya es correcto.** P-007 queda cerrada.
**Versión afectada:** `src/config.py`, `docs/PENDIENTE.md`, `docs/ARQUITECTURA.md`

### D-040: El gate único incluye las reglas, el evaluador y la suite completa de tests
**Fecha:** 2026-12-09
**Contexto:** `scripts/verificar_todo.py` es el control que se corre antes de cada commit, y
decía gatear el proyecto entero. Corría ocho chequeos: los módulos con autoverificación y la
coherencia de los documentos. **No** corría `src/calidad/reglas.py`, **no** corría
`src/calidad/evaluador.py` y **no** corría la suite de tests. Además, **ningún test importaba
`src/extracto/*`**: la capa de red solo se ejercitaba porque el corredor lanzaba el módulo como
script.
**Opciones:**
1. Dejar el gate como estaba y correr la suite aparte, como una disciplina distinta
2. Meter las reglas, el evaluador y la suite en el gate
**Decisión:** Opción 2.
**Justificación:** Un control que no gatea lo que dice gatear es peor que no tener control: da una
falsa sensación de seguridad. Con una regla de calidad mal escrita, `python src\calidad\reglas.py`
fallaba pero el gate salía en verde, y la regresión llegaba a producción. Lo que sobraba no eran
los módulos, sino los chequeos que los cubren.
**Consecuencias:** El gate pasa de 8 a **11 chequeos**; la salida esperada es
`RESUMEN: 11 chequeos | 11 correctos | 0 fallos`. La suite completa entra como un chequeo
más. Se añaden `tests/test_config.py` (la rama que desactiva la caché en CI, D-026, que nunca se
había ejercitado) y `tests/test_extraccion.py` (la capa de extracción: caché byte a byte,
`Retry-After` en formato fecha, tope de espera), de modo que la suite deja de ser ajena a la
capa de red. La pieza 14 de `docs/PENDIENTE.md` deja de estar abierta como "tests pendientes".
**Nota de numeración (2026-12-09):** se publicó como D-036 y se renumera a **D-040** para que el número D-036 conserve el significado que ya tiene publicado (R12 sin `country_id`). El contenido no cambia.
**Versión afectada:** `scripts/verificar_todo.py`, `AGENTS.md`, `README.md`,
`docs/HANDOVER-IA.md`, `.opencode/skills/carro-data-ve.md`

### D-041: `docs/PENDIENTE.md` es la fuente de verdad del estado del proyecto
**Fecha:** 2026-12-09
**Contexto:** El estado del proyecto estaba repetido en seis sitios —`AGENTS.md`, `README.md`,
`docs/PLAN.md`, `docs/ESTADO.md`, `docs/HANDOVER-IA.md` y `.opencode/skills/carro-data-ve.md` —
con seis cifras distintas, y ninguno mandaba. El manual que la siguiente IA lee primero decía que
el motor de calidad no existía, y la skill decía que el catálogo de reglas iba en `rules_v1`
cuando el código va en `rules_v2`. El documento que un dueño abre por el final recibía la
instrucción del día 1.
**Opciones:**
1. Regenerar a mano todos los documentos en cada cierre de sesión
2. Dejar una sola fuente de verdad y que los demás documentos remitan a ella con una fecha
**Decisión:** Opción 2, con `docs/PENDIENTE.md` como fuente de verdad.
**Justificación:** `PENDIENTE.md` ya tenía lo que hace falta: la lista pieza a pieza con su
criterio de aceptación. El problema no era la información, era su duplicación: las cifras
envejecen solas y un dato repetido en seis sitios está mal en cuanto uno de ellos se queda
atrás. Repetir menos es lo que mantiene el repo diciendo la verdad.
**Consecuencias:** Los seis documentos **remiten** a `docs/PENDIENTE.md` con la fecha de
consulta en lugar de repetir cifras. Se eliminan de `HANDOVER-IA.md` los recuentos de líneas y
constantes (envejecen solos y ya estaban desfasados) y la referencia al HEAD (que quedó
desfasada en el mismo commit que lo actualizó). Las preguntas abiertas viven en `PENDIENTE.md`.
**Nota de numeración (2026-12-09):** se renumera desde D-037 (que ya está publicado con otro significado) y **sustituye a D-037**, que señalaba `docs/ESTADO.md` como fuente de verdad del estado.
**Versión afectada:** `docs/PENDIENTE.md`, `AGENTS.md`, `README.md`, `docs/PLAN.md`,
`docs/ESTADO.md`, `docs/HANDOVER-IA.md`, `.opencode/skills/carro-data-ve.md`

### D-042: Las tildes del código Python solo donde están declaradas
**Fecha:** 2026-12-09
**Contexto:** La regla del repo decía "el código Python en ASCII puro (sin tilde ni eñe)" mientras
los `.md` sí llevan tildes. El código que analiza los documentos tiene que comparar sus títulos con
acentos ("ÍNDICE DE DECISIONES", "RESUMEN DEL CATÁLOGO", "CATÁLOGO DETALLADO"), la raya de los
identificadores de regla, el patrón de "año actual" y la tabla de normalización, más dos casos de
prueba con "José": **8 líneas en 3 ficheros** que son datos o patrones, no estilo. La auditoría del
2026-12-09 lo dejó como lote pendiente ("ASCII puro") sin medir cuántas líneas eran ni por qué.
**Opciones:**
1. Escapar los 8 patrones con `\uXXXX` para que el código sea ASCII al 100 %
2. Declarar los 3 ficheros y vigilar que no entren más líneas
3. Relajar la regla sin control: los `.md` y el código pueden llevar tildes sin que nadie lo mire
**Decisión:** Opción 2, por orden del dueño.
**Justificación:** Los escapes no cambian el comportamiento (son el mismo patrón), pero esconden lo
que el código compara con el documento: el verificador existe para que una persona pueda leerlo y
decir "esto casa con el título". Y no hay riesgo de portabilidad: el fuente de Python es UTF-8 por
defecto y todos los `.md` se leen con `encoding="utf-8"` explícito. Lo que sí hace falta es que la
excepción sea **explicita y vigilada**: si mañana alguien añade un acento en un cuarto fichero,
tiene que ser una decisión y no un descuido.
**Consecuencias:** La regla del repo se reescribe: el código es UTF-8 y puede llevar los caracteres
que necesite para compararse con los `.md`; no se usan escapes `\uXXXX`. `scripts/verificar_coherencia.py`
declara los 3 ficheros con su número de líneas y de caracteres (grupo I) y **falla** si aparece un
cuarto fichero con tildes, o **avisa** si cambia el recuento de un fichero declarado. Solo se mira
el código del proyecto (`src/`, `scripts/`, `tests/`): el `.venv` y las carpetas ajenas no son código
nuestro y tienen tildes legítimas. La regla queda escrita en `docs/HANDOVER-IA.md` y en la skill del repo.
**Versión afectada:** `scripts/verificar_coherencia.py`, `.opencode/skills/carro-data-ve.md`, `docs/HANDOVER-IA.md`



### D-043: El bloque `cambios_precio` cuenta comparando precios, no por el porcentaje redondeado
**Fecha:** 2026-12-10
**Contexto:** La pieza 9 redondea `delta_pct` a 2 decimales, porque es lo que se publica en el JSON y
lo que se guarda en D1. La pregunta es de dónde salen las cuentas `bajadas` y `subidas`. Si salieran
del porcentaje **ya redondeado**, un cambio de un céntimo en un coche de 100.000 $ redondearía a
0.0 y ese vehículo no entraría ni como bajada ni como subida: el bloque publicaría `total` = 1 con
`bajadas` = 0 y `subidas` = 0, rompiendo la invariante que el propio contrato declara
(`cambios_precio.total = bajadas + subidas`, CONTRATO-DATOS.md sección 3.4).
**Opciones:**
1. Contar por el delta ya redondeado
2. Contar comparando los dos precios, y dejar el redondeo solo para publicar
3. No redondear el delta
**Decisión:** Opción 2.
**Justificación:** El porcentaje es la presentación; el hecho (ha cambiado de precio) es la
comparacion de los dos precios. La opción 3 quita un redondeo que existe para que el JSON sea
legible, y la opción 1 deja el bloque internamente incoherente. Contar por la comparación hace que
`total = bajadas + subidas` sea cierto por construcción y no por casualidad de los números.
**Consecuencias:** `bloque_cambios_precio()` cuenta comparando `precio_nuevo` con
`precio_anterior`. Hay un test que cubre exactamente el cambio de un céntimo, que es el caso que
la opción 1 habría roto.
**Versión afectada:** `src/metricas/cambios_precio.py`, `tests/test_cambios_precio.py`,
`docs/CONTRATO-DATOS.md`

### D-044: El precio anterior se busca por el id en texto y, si falla, por el id del catálogo
**Fecha:** 2026-12-10
**Contexto:** La identidad de un vehículo es su `id` (D-035), pero su forma depende de dónde venga: en
el catalogo es un **número** (10775) y en D1 se guarda como **texto** (`vehículos_vistos.id_vehículo`
es TEXT). El mapa `precios_previos` lo arma el que llama, y si lo arma indexado por el id
numérico, una busqueda solo por texto no encuentra nada y el módulo devuelve cero eventos **sin
avisar**: un fallo silencioso que en produccion sería un reporte de "0 cambios de precio" sin
motivo.
**Opciones:**
1. Buscar solo por el id en texto (como lo guarda D1) y documentar que las claves son de texto
2. Buscar por el id en texto y, si no aparece, por el id tal cual viene del catalogo
**Decisión:** Opción 2.
**Justificación:** El que escribe las claves del mapa es la pieza 11, que todavia no existe; no se
puede asumir que lo hara de una manera y no de otra. La opción 2 hace que las dos formas funcionen y
que el coste sea una línea. El id es la identidad, no su representacion: un `id` de 10775 y un
`"10775"` son el mismo vehículo.
**Consecuencias:** La búsqueda del precio anterior prueba el id en texto y, si no hay nada, el id
del catalogo. Hay un test con el mapa indexado por id numerico.
**Versión afectada:** `src/metricas/cambios_precio.py`, `tests/test_cambios_precio.py`

### D-045: R2 se habla con `urllib` y firma AWS v4 propia, sin `boto3`
**Fecha:** 2026-12-10
**Contexto:** `docs/ARQUITECTURA.md` §4 preveía `boto3` para la API S3 de R2. Pero la regla del
proyecto es que la suite corra **sin red, sin credenciales y sin instalar nada** (D-029: el
cliente HTTP usa `urllib` de la librería estándar), y `boto3` es una dependencia que hay que
instalar en cada `.venv` y en el runner de GitHub Actions. La firma AWS Signature V4 son unas
60 líneas de `hmac` + `hashlib`, y se puede **probar sin red** con los vectores públicos de AWS
(el `get-vanilla`, cuya firma es `5fa00fa3…`) y con un vector propio de PUT sobre R2.
**Opciones:**
1. `boto3`: menos código, pero dependencia externa obligatoria y tests atados a su API
2. `urllib` + firma AWS v4 escrita en el repo: sin dependencias, totalmente testeable
**Decisión:** Opción 2.
**Justificación:** La ventaja de `boto3` no está en evitar escribir la firma, sino en su
fiabilidad; esa fiabilidad se recupera **probando la firma contra el vector oficial de AWS**,
que es pública y reproducible. Con eso, la firma no es "código que creo que funciona" sino un
resultado verificable byte a byte. Además el módulo no necesita nada de `boto3` más allá de
firmar y hacer un PUT: el resto es urllib.
**Consecuencias:** `src/almacenamiento/r2.py` no importa nada fuera de la librería estándar. El
`README.md` y `ARQUITECTURA.md` §4 ya no piden instalar `boto3`. La firma tiene dos vectores de
prueba en el propio módulo (`_autoverificar`) y dos tests (`test_vector_a`, `test_vector_b`): si
alguien cambia el algoritmo, el gate falla.
**Versión afectada:** `src/almacenamiento/r2.py`, `tests/test_almacenamiento_r2.py`,
`docs/ARQUITECTURA.md` §4, `README.md`

### D-046: El bucket se deduce del prefijo de la clave y el público solo admite los 3 JSON
**Fecha:** 2026-12-10
**Contexto:** `conduce-publico` está conectado a un dominio público: **todo** lo que hay en él es
público (D-001). `ARQUITECTURA.md` §8.2 dice que ese bucket "solo contiene estos tres archivos" y
que "si aparece algo más, es un error de configuración". La pieza 10 tiene que subir el crudo a
`conduce-raw` y los tres JSON a `conduce-publico`; si el módulo recibiera el bucket como un
parámetro libre, un despiste pondría el crudo en el bucket público.
**Opciones:**
1. El bucket es un parámetro de cada llamada
2. El bucket se deduce del prefijo de la clave (`raw/` → `conduce-raw`, `publico/` → `conduce-publico`)
**Decisión:** Opción 2, y el bucket público **rechaza** cualquier clave que no sea una de las tres
del contrato.
**Justificación:** La clave y el bucket no son dos decisiones independientes: la clave dice dónde
va el fichero. Que el módulo deduzca el bucket de la clave hace imposible mezclar los dos, sin
importar quién llama. Y como el bucket público está expuesto en Internet, la restricción se
comprueba en el módulo y no solo en el documento: `subir_bytes("publico/otro.json", …)` falla
antes de hacer nada.
**Consecuencias:** `ClienteR2._bucket_de_clave` decide el bucket y `clave_publica` valida el nombre
contra `config.NOMBRE_ARCHIVOS`. La clave inválida lanza `ErrorClave`, que hereda de `ErrorR2`
(todo fallo de R2 se captura igual) y de `ValueError` (el dato que falla es un valor).
**Versión afectada:** `src/almacenamiento/r2.py`, `tests/test_almacenamiento_r2.py`

---

### D-047: D1 se habla con `urllib` de la librería estándar, sin `requests`
**Fecha:** 2026-12-10
**Contexto:** `docs/ARQUITECTURA.md` §4 dejaba `requests` como opción para el cliente de D1, y
`README.md` pedía `pip install requests`. Pero la regla del proyecto (D-029, y después D-045
para R2) es que **la suite corra sin red, sin credenciales y sin instalar nada**. `requests` es una
dependencia que hay que instalar en cada `.venv` y en el runner de GitHub Actions, y para lo que
hace el cliente —un POST con cabeceras y cuerpo JSON, con reintentos y backoff— `urllib` de la
librería estándar ya está.
**Opciones:**
1. `requests`: más cómodo de escribir, con reintentos incluidos, pero dependencia externa obligatoria
2. `urllib` de la librería estándar: sin dependencias, totalmente testeable, y el mismo
   patrón que el cliente HTTP (D-029) y el de R2 (D-045)
**Decisión:** Opción 2. `requests` queda **fuera** del proyecto.
**Justificación:** El proyecto ya tiene dos clientes HTTP sobre `urllib` (el de la API de
ConduceApp y el de R2) y los tres se prueban sin red. Añadir `requests` solo para D1 daría
tres caminos distintos para lo mismo y volvería a meter una dependencia en el `.venv` y en el
CI. Y D1 no necesita nada que `urllib` no dé: la cabecera `Authorization: Bearer`, el cuerpo JSON y
el `timeout` ya están resueltos.
**Consecuencias:** `src/almacenamiento/d1.py` no importa nada fuera de la librería estándar
(`urllib`, `json`, `random`, `time`). `README.md` y `ARQUITECTURA.md` §4 ya no piden instalar
`requests` ni `boto3`: **el proyecto no tiene dependencias externas**. El cliente reutiliza
`RespuestaR2` de `src/almacenamiento/r2.py` como forma de transporte, así los tres clientes
comparten la misma idea de respuesta cruda y el mismo transporte inyectable en las pruebas.
**Versión afectada:** `src/almacenamiento/d1.py`, `tests/test_almacenamiento_d1.py`,
`docs/ARQUITECTURA.md` §4, `README.md`

### D-048: La publicación se parte en dos: el módulo arma los dicts y el orquestador los publica
**Fecha:** 2026-12-10
**Contexto:** La secuencia de una corrida (`ARQUITECTURA.md` §6) tiene dos pasos distintos: el 12
arma los tres JSON y el 13 los publica en `conduce-publico`. Si un solo módulo hiciera las dos
cosas, la prueba del contrato v1 (57 campos, 6 invariantes y los 9 casos límite) necesitaría
red y credenciales, y ese módulo tendría que saber qué filas de D1 son de días exitosos,
que es una decisión de orquestación y no de formato.
**Opciones:**
1. Un módulo que arma **y** publica: lee D1, arma los dicts y los sube a R2
2. Un módulo puro que arma los tres dicts; el orquestador (pieza 13) lee D1 y publica con
   `publicar_lote`
**Decisión:** Opción 2.
**Justificación:** El contrato v1 ya está aprobado y es la única fuente de verdad de los
57 campos: el módulo solo traduce, no decide. Separar el formato del efecto permite probar el
contrato entero sin red —igual que las piezas 7, 8 y 9, que también son puras— y deja la
idempotencia (borrar por fecha + upsert) en un solo sitio: el orquestador.
**Consecuencias:** `src/publicacion/reporte.py` no importa `json`, `datetime`, `time`, `urllib` ni
`socket` y no abre ficheros: un test lo comprueba sobre el fuente. El orquestador (pieza 13) es quien
lee de D1, decide qué días entran en la serie y llama a `publicar_lote` con los tres dicts.
`history.json` se reconstruye entero desde las filas de D1 en cada corrida: no es un log
incremental, así que la serie y el reporte del día no puedan contradecirse.
**Versión afectada:** `src/publicacion/reporte.py`, `tests/test_publicacion_reporte.py`,
`docs/ARQUITECTURA.md` §6, `docs/CONTRATO-DATOS.md`

### D-049: Cada tabla diaria se borra con su propia columna de fecha, y el precio de referencia es el de antes de la corrida
**Fecha:** 2026-12-10
**Contexto:** La idempotencia de la corrida (D-024) se sostiene sobre dos cosas: borrar el día
antes de reescribirlo, y comparar cada precio con el precio **anterior**. Al escribir la pieza
13, las dos fallaron en la práctica. Primera: las 4 tablas diarias no comparten columna de
fecha —`cambios_precio` usa `fecha` y las otras tres usan `fecha_reporte`— y el cliente D1
acepta un solo nombre de columna por llamada, así que borrar las cuatro juntas pedía una
columna inexistente y la corrida real moría en el paso 5, antes de publicar nada. Segunda: el
precio de referencia se leía de `vehiculos_vistos.ultimo_precio_usd`, que la propia corrida de
hoy ya había sobrescrito con el precio de hoy; en la segunda corrida del mismo día, el precio
"anterior" era el de hoy, no se detectaba ningún cambio y el bloque `cambios_precio` publicaba
cero. El síntoma visible era que la base y el JSON se contradijesen: la tabla decía que un
precio había subido y `latest.json` decía que no.
**Opciones:**
1. Guardar el precio de ayer en una columna nueva de `vehiculos_vistos`
2. Usar la fila del propio día en `cambios_precio` como precio de referencia, y borrar cada
   tabla con su columna
3. No reescribir `vehiculos_vistos` en la reejecución y quedarse con el precio de ayer
**Decisión:** Opción 2.
**Justificación:** No tocar el esquema. La opción 1 obligaría a cambiar el DDL y el `ESQUEMA` de
`src/almacenamiento/d1.py` (pieza ya publicada) y la copia literal del esquema en
`docs/ARQUITECTURA.md` §8.3; y el precio de referencia es, por definición, un dato de la
corrida, no una columna permanente. La opción 3 dejaría `vehiculos_vistos` mintiendo: su
`ultimo_precio_usd` tiene que ser el último precio visto. Con la opción 2, el precio anterior
es el `precio_anterior` de la fila de `cambios_precio` del día si existe (o sea, si la corrida de
hoy ya detectó un cambio), y el `ultimo_precio_usd` si no; se lee antes de borrar el día. Con eso
la primera corrida compara contra el precio de ayer y la segunda vuelve a comparar contra el
mismo precio, y las dos convergen.
**Consecuencias:** El borrado por fecha va en dos llamadas (una por nombre de columna). Antes de
publicar, el orquestador **relee** `cambios_precio` y comprueba que el bloque del JSON, las dos
columnas de `reporte_diario` y las filas de D1 dicen lo mismo: si no, la corrida falla y no se
publica un JSON que no cuadra con la base. Y el D1 falso de las pruebas valida las columnas
como el real, para que un fallo de este tipo se vea en la suite y no en producción.
**Versión afectada:** `src/main.py`, `tests/test_idempotencia.py`,
`docs/ARQUITECTURA.md` §6, `docs/ESTADO.md`

### D-050: El cron del workflow va en UTC y el paso del pipeline no lleva `continue-on-error`
**Fecha:** 2026-12-10
**Contexto:** El workflow que dispara el pipeline tiene que salir a las 02:30 VET (el corte del día
en hora local) y, si la corrida falla, tiene que dejar el job en rojo para que GitHub avise por
email. Dos trampas lo ameaçaban: el cron de GitHub Actions se evalúa en **UTC** (no en la zona del
repositorio), y un `continue-on-error` en el paso del pipeline dejaría el job verde aunque el
pipeline fallara.
**Opciones:**
1. `cron: "30 2 * * *"` con la clave `timezone: America/Caracas`
2. `cron: "30 6 * * *"` en UTC (06:30 UTC = 02:30 VET), sin clave `timezone`
3. `cron: "30 6 * * *"` en UTC y `continue-on-error: true` en el paso del pipeline
**Decisión:** Opción 2, y sin `continue-on-error`.
**Justificación:** Venezuela es UTC−4 todo el año (no tiene horario de verano desde 2016), así que
un cron en UTC da siempre las 02:30 VET sin depender de la clave `timezone`, que no todos los
runners admiten. D-007 ya había elegido la opción 2: los resúmenes de los documentos se habían
desviado a `30 2 * * *`, que en GitHub Actions disparaba a las 22:30 VET del día anterior, con la
fecha equivocada. Y el paso del pipeline **no** puede tragarse el error: `src/main.py` sale con
código 1 cuando la corrida falla, y ese código tiene que llegar al job.
**Consecuencias:** El workflow tiene dos disparadores (`schedule` y `workflow_dispatch`), sin
`push` ni `pull_request`, y el gate lo valida con `scripts/verificar_workflow.py` (sin PyYAML:
el proyecto no tiene dependencias) y `tests/test_workflow.py`. El primer disparo real es el que
prueba la cadena entera contra la API, R2 y D1 reales.
**Versión afectada:** `.github/workflows/reporte-diario.yml`, `scripts/verificar_workflow.py`,
`tests/test_workflow.py`, `docs/ARQUITECTURA.md` §12

### D-051: La web va en un repositorio nuevo y dedicado, en el subdominio `datos.maryendigital.com`, sin tocar el Worker `maryendigital`, y el CORS del bucket se amplía
**Fecha:** 2026-12-12  
**Contexto:** La pieza 16 (la web) era la única que faltaba. Varios documentos (`PLAN.md`,
`ARQUITECTURA.md`, `README.md` y la skill del repo) decían que la web vivía en `maryendigital.com`,
en Cloudflare Pages sobre el dominio de la agencia. Esa afirmación ya no valía: el landing de la
agencia (`maryendigital_page`) está "en construcción" y el Worker `maryendigital` sirve
`maryendigital.com`. Meter la web de datos ahí mezclaría dos productos y dos despliegues. Además,
la web necesita un origen propio para no confundirse con el de los JSON
(`datosve.maryendigital.com`).  
**Opciones:**  
1. Reutilizar `maryendigital_page` y publicar la web dentro del landing de la agencia.  
2. Meter la web dentro de CARRO_DATA_VE, en el mismo repositorio del pipeline.  
3. Crear un repositorio nuevo y dedicado (`mcoderv/CARRO-DATA-WEB`, público), publicarlo en
   Cloudflare Pages en `datos.maryendigital.com` y no tocar el Worker `maryendigital`.  
**Decisión:** Opción 3.  
**Justificación:** El pipeline y la web tienen ciclos de vida distintos: el pipeline cambia cuando
cambian las reglas o el contrato; la web cambia cuando cambia el diseño. Separarlos en dos
repositorios deja a CARRO_DATA_VE como pipeline y evita que un redespliegue de la web toque el
cron. El subdominio nuevo da a la web un origen propio y estable, distinto del de los JSON, y
mantiene `maryendigital.com` para la agencia. El Worker `maryendigital` no se toca porque ya sirve
el dominio de la agencia y no es la web de datos. `r2.dev` se sigue descartando (D-009).  
**Consecuencias:** La web vive en `mcoderv/CARRO-DATA-WEB` (público) y se despliega con Cloudflare
Pages en `https://datos.maryendigital.com`. El CORS del bucket `conduce-publico` hay que ampliarlo
con ese origen: en `src/config.py`, añadir `https://datos.maryendigital.com` a `ORIGENES_CORS`
(D-039), y en el bucket, ejecutar el `cors set` con `wrangler`. Los dos cambios son de código y de
infraestructura y exigen la orden del owner; el agente los documenta, no los ejecuta. Si se olvida
el CORS, el navegador bloquea el `fetch()` y la página se ve vacía sin error visible. El detalle
completo queda en `docs/WEB.md`, y la decisión queda en el repositorio, no solo en la memoria de un
agente: `PLAN.md`, `ARQUITECTURA.md`, `README.md`, `AGENTS.md`, `docs/HANDOVER-IA.md`,
`docs/PENDIENTE.md` y `.opencode/skills/carro-data-ve.md` remiten a `docs/WEB.md`. La pieza 16 se
cierra cuando la web carga `latest.json` sin error de CORS, muestra los bloques del contrato y avisa
cuando el reporte tiene más de 48 h.  
**Versión afectada:** `docs/WEB.md` (nuevo), `docs/PLAN.md`, `docs/ARQUITECTURA.md`,
`docs/CONTRATO-DATOS.md`, `README.md`, `AGENTS.md`, `docs/HANDOVER-IA.md`, `docs/PENDIENTE.md`,
`.opencode/skills/carro-data-ve.md`; `src/config.py` (`ORIGENES_CORS`, pendiente de la orden del
owner) y el CORS del bucket `conduce-publico` (infraestructura).

### D-052: El crudo del bucket privado lleva una clave por corrida
**Fecha:** 2026-12-14  
**Contexto:** La clave del crudo era `raw/<origen>/<fecha>.json`, es decir, solo por fecha. Cuando
un mismo dia corre mas de una vez, la segunda corrida **sobrescribe** el crudo de la primera.
Medido: el 2026-12-11 tuvo tres corridas (12:41 local, 12:50 manual de Actions y 23:48
programada) y las tres escribieron en `raw/catalogo/2026-12-11.json` con tres SHA-256 distintos;
en el bucket solo queda el ultimo. Dos de los tres SHA-256 registrados en la tabla `corridas` no
corresponden a ningun objeto que exista, y el crudo de las dos primeras corridas se perdio para
siempre. Eso rompe la trazabilidad que promete el README ("cada snapshot crudo en R2 es inmutable y
tiene su SHA-256 registrado en la tabla `corridas`") y deja a un auditor sin poder reconstruir lo
que se midio en una corrida concreta.  
**Opciones:**  
1. Mantener la clave por fecha y aceptar que la ultima corrida del dia gane  
2. Meter el id de corrida en la clave: `raw/<origen>/<fecha>/<corrida>.json`  
3. Conservar la clave por fecha y guardar las versiones anteriores con un sufijo, mirando antes si
el objeto ya existe  
**Decision:** Opcion 2.  
**Justificacion:** El crudo es la capa Bronze: su valor es poder reprocesar el historico desde el
crudo y poder auditar que se publico. Con la clave por fecha, dos corridas del mismo dia se pisan y
el registro de hashes deja de corresponder a lo que hay en el bucket. Con el id de corrida en la
clave, cada corrida tiene su crudo inmutable y "el crudo de un dia" sigue siendo un unico
objeto: el de la corrida que lo publico, que se resuelve con la cadena de punteros que ya existe
(`reporte_diario.id_corrida` -> `corridas.clave_r2_catalogo`). La opcion 3 exige una peticion HEAD
por corrida para saber si el objeto existe: mas complejidad para el mismo resultado. Ademas el
argumento `id_corrida` es obligatorio y sin valor por defecto: si un llamador se olvida de
pasarlo y el valor por defecto devolviera la clave plana, volveria el defecto de origen.  
**Consecuencias:** Cada corrida escribe su crudo en su propia clave, y los SHA-256 de la tabla
`corridas` corresponden siempre a un objeto que existe. Los crudos ya publicados con la clave
plana (`raw/<origen>/<fecha>.json`) no se borran ni se migran: se siguen leyendo por su clave
exacta, y por eso la base del dia de referencia se puede pedir tanto en el formato viejo como en
el nuevo. La clave publica no cambia: el bucket publico sigue admitiendo solo los tres JSON
(D-046). La correccion de la base de comparacion es una decision aparte.  
**Version afectada:** `src/almacenamiento/r2.py`, `src/main.py`,
`tests/test_almacenamiento_r2.py`, `docs/ARQUITECTURA.md`, `docs/DECISIONES.md`

---

### D-053: La base de comparación es el reporte publicado del día de referencia (report-to-report)
**Fecha:** 2026-12-15  
**Estado:** Decidida el 2026-12-15; implementada y aceptada el 2026-12-16 (gate 17/17, primera corrida real con movimiento report-to-report e invariante cuadrado, migración 18 -> 19 aplicada en D1).
**Contexto:** La comparación de presencia y de precios se alimentaba de la unión de todas las
corridas del día (`vehiculos_vistos` y el último precio conocido), no del reporte publicado.
Medido: el 2026-12-12 publicó "1 nuevo / 57 desaparecidos" (56 retirados + 1 vendido) porque la
base incluía ids vistos en corridas que no se publicaron; recalculado sobre el reporte publicado
del 11 (4.295 -> 4.279), el movimiento real es 1 nuevo / 17 desaparecidos. Los 24 cambios de
precio del 11 (21 bajadas + 3 subidas) fueron intra-día (tres corridas el mismo día) y no deben
aparecer en la serie. El contrato v1 ya declara la semántica correcta: desaparecidos son los que
"estaban ayer y hoy no" (§3.3) y `fecha_comparacion` es el último día exitoso (§3.1); el código se
había desviado de ella.
**Opciones:**
1. Mantener la unión de corridas como base y documentar la semántica como "última vista".
2. Base = el catálogo crudo del reporte publicado del día de referencia, leído de R2 por la cadena
   `reporte_diario.id_corrida` -> `corridas.clave_r2_catalogo`.
3. Tabla nueva en D1 con el detalle del catálogo publicado por día.
**Decisión:** Opción 2.
**Justificación:** La serie publica reportes, no corridas: la comparación debe ser entre dos
reportes publicados consecutivos para que el movimiento sea determinista y auditable desde los
crudos (D-052 garantizó una clave por corrida). La opción 1 hace depender las cifras de cuántas
veces corrió el pipeline. La opción 3 duplica almacenamiento que ya existe en R2 y revive el
detalle diario completo que D-019 descartó; D-019 no se revierte. No exige v2 del contrato: los
campos no cambian de nombre ni de tipo, y el código queda alineado con la semántica que v1 ya
declara.
**Consecuencias:**
- El crudo base se lee del bucket privado `conduce-raw` con GET firmado (clave plana o por
  corrida, D-052). Si no se puede leer, la corrida FALLA: `health.json` = "fallo" y no se publica
  `latest.json`; no se publica nada con cifras inventadas.
- Día 1 sin día previo: `movimiento` null y cambios 0, sin fallo (contrato §3.3 y §9).
- `vehiculos_vistos` se conserva como historia; deja de alimentar la comparación.
- El mecanismo de D-049 (`SQL_PRECIOS_PREVIOS_HOY`) queda obsoleto: la base report-to-report es
  determinista.
- Se añade `id_corrida_base TEXT NULL` a `reporte_diario` (18 -> 19 columnas) con migración
  idempotente: `CREATE TABLE IF NOT EXISTS` no añade columnas; se detecta con
  `SELECT name FROM pragma_table_info('reporte_diario')` y se hace `ALTER TABLE` solo si falta,
  con fallback try/except "duplicate column name". La aplica el pipeline; la primera vez puede
  aplicarla el dueño a mano con `wrangler d1 execute ... --skip-confirmation`.
- `presencia.py` y `cambios_precio.py` siguen puros: reciben el catálogo/precios base como entrada.
- Invariante aditivo a documentar: `total_ayer + nuevos - desaparecidos = total_hoy`.
- El cambio de precio mide entre dos reportes publicados consecutivos: el movimiento intra-día no
  aparece en la serie (es lo correcto, no un bug).
- Corrección asumida: al reejecutar el 2026-12-12 el movimiento pasa de 1/57 a 1/17 y la fila del
  11 en `history.json` pasa de 21/3 a 0/0. Reejecutar días pasados exige un modo de reproceso
  desde crudos que aún no existe (P-004; entonces sin mecanismo, resuelta por D-055 el
  2026-12-16). Tras la primera corrida real con D-053 hace
  falta una segunda pasada de cifras en `README.md`, `docs/ESTADO.md` y `docs/WEB.md`.
**Versión afectada:** `src/main.py`, `src/almacenamiento/d1.py`, `src/almacenamiento/r2.py`,
`src/metricas/presencia.py`, `src/metricas/cambios_precio.py`, `tests/`,
`docs/ARQUITECTURA.md` §6 y §8.3, `docs/PENDIENTE.md`, `docs/HANDOVER-IA.md`

---

### D-054: La web estática se sirve con un Cloudflare Worker con Assets/Builds conectado a Git
**Fecha:** 2026-12-16  
**Estado:** Implementada y aceptada el 2026-12-16: web activa en `https://datos.maryendigital.com/` (HTTP 200), Worker `carro-data-web-ve` conectado a `mcoderv/CARRO_DATA_WEB_VE`, CORS aplicado con 3 orígenes y solo `GET`/`HEAD`  
**Contexto:** D-051 designó Cloudflare Pages para publicar la web en `datos.maryendigital.com`. El owner creó un Worker conectado a Git llamado `carro-data-web-ve`, enlazado al repositorio público `mcoderv/CARRO_DATA_WEB_VE` (rama `main`), con el asistente de "Comando de compilación" vacío y deploy `npx wrangler deploy`. El asistente de Cloudflare ya no ofrece Pages; el hosting debe usar Workers Assets/Builds.  
**Opciones:**  
1. Mantener Cloudflare Pages y buscar otro flujo de alta.  
2. Servir la web estática con el Worker `carro-data-web-ve` (Workers Assets/Builds) conectado al repo `mcoderv/CARRO_DATA_WEB_VE`.  
**Decisión:** Opción 2.  
**Justificación:** El Worker ya existe, está conectado a Git y despliega con `npx wrangler deploy`; los archivos estáticos viven en `./public` y se publican sin backend ni pagos. Sustituye solo la parte de hosting de D-051 (Cloudflare Pages); el resto de D-051 sigue vigente: repo nuevo y dedicado, dominio `datos.maryendigital.com`, CORS ampliado y sin tocar `maryendigital`.  
**Consecuencias:** El repo de la web es `mcoderv/CARRO_DATA_WEB_VE` (público, rama `main`), con `wrangler.jsonc` (`name: carro-data-web-ve`, `assets.directory: ./public`) y la página en `public/index.html`. La URL de la web sigue siendo `https://datos.maryendigital.com`; no se toca el Worker `maryendigital`, ni `maryendigital_page`, ni `r2.dev`; sin pagos. El CORS del bucket `conduce-publico` quedó pendiente al decidir y el owner lo aplicó el 2026-12-16 (3 orígenes, solo `GET` y `HEAD`); `ORIGENES_CORS` en `src/config.py` ya incluye `https://datos.maryendigital.com`.  
**Versión afectada:** `docs/WEB.md`, `docs/PENDIENTE.md`, `src/config.py`, `mcoderv/CARRO_DATA_WEB_VE` (`public/index.html`, `wrangler.jsonc`, `README.md`)

---

### D-055: Reproceso puntual de los días 2026-12-11 y 2026-12-12 desde los crudos de R2 con la lógica vigente (D-053)
**Fecha:** 2026-12-16  
**Estado:** Implementada, ejecutada y aceptada el 2026-12-16 (gate 17/17 con tests nuevos). Ejecución real del owner: reproceso de 2026-12-11 y 2026-12-12 primero, y de 2026-12-13 a 2026-12-15 después porque 13 y 15 no cumplían el invariante con las cifras viejas; serie de 6 días recalculada y cuadrada en `history.json`
**Contexto:** D-053 cambió la base de comparación a report-to-report y retiró el mecanismo de precios previos de D-049. Los días 2026-12-11 y 2026-12-12 quedaron en `history.json` con cifras viejas (movimiento y cambios de precio calculados con la lógica anterior). P-004 preguntaba qué hacer con esos días; el owner aprobó reprocesarlos desde los crudos ya existentes en R2 con la lógica vigente.  
**Opciones:**  
1. Dejar los días 11 y 12 con cifras viejas y documentar la diferencia.  
2. Reprocesar los días 11 y 12 desde los crudos de R2 con la lógica vigente (D-053), sin crear crudos ni corridas nuevas.  
3. Borrar los días 11 y 12 de la serie.  
**Decisión:** Opción 2. Reproceso puntual limitado a los días 2026-12-11 y 2026-12-12 (u otros que se pasen como argumento), procesados en orden ascendente.  
**Justificación:** Los crudos de R2 son inmutables y conservan todo lo necesario para recalcular las métricas con las mismas reglas `rules_v2` y los mismos módulos puros que la corrida diaria. Reprocesar conserva la serie de 6 días y la hace coherente con D-053 sin inventar datos ni tocar `latest.json` ni `health.json`.  
**Consecuencias:**  
- **Alcance:** solo los días pedidos, en orden ascendente. Los crudos de R2 no se modifican, ni se crean crudos nuevos, ni se toca `corridas`.  
- **Fuente:** crudos ya existentes en R2, con clave plana heredada (`raw/<origen>/<fecha>.json`) o clave por corrida de D-052, leídos con `leer_bytes`. Si falta un crudo o no se puede leer, se aborta **antes** de escribir nada y no se publica.  
- **Cálculo:** mismas reglas `rules_v2` y mismos módulos puros que la corrida diaria (`evaluador`, `diarias`, `presencia`, `cambios_precio`, `reporte`). Día sin reporte anterior en la serie o con comparación previa inexistente: día 1, `movimiento` null y cambios 0. Cada día posterior compara contra el crudo del reporte del día anterior (report-to-report, D-053) y guarda `id_corrida_base`; el `id_corrida` de `reporte_diario` se conserva (no se inventan corridas).  
- **Verificación:** invariante `total_ayer + nuevos - desaparecidos = total_hoy` antes de escribir o publicar.  
- **Escritura:** reescribe de forma idempotente (borrar por fecha + upsert) solo las filas derivadas de esas fechas en D1: `reporte_diario`, `metricas_modelo`, `reglas_diarias` y `cambios_precio`. NO toca `vehiculos_vistos` (historia acumulada y ya no es la base de comparación), ni `ventas_reales`, ni `corridas`, ni los crudos.  
- **Publicación:** actualiza solo `history.json`; no altera el contenido de `latest.json` del 2026-12-16 ni `health.json`. El contrato v1 no cambia (57 campos, aditivo).  
- **Comando:** `python -m src.reproceso 2026-12-11 2026-12-12`, implementado en `src/reproceso.py`, reutilizando la lógica de `src/main.py` sin duplicarla.  
- **Aceptación:** gate 17/17 con tests nuevos y ejecución real del owner el 2026-12-16 con salida 0. Primero se reprocesaron 2026-12-11 y 2026-12-12; al revisar la serie, 13 y 15 no cumplían el invariante con las cifras viejas (`4293 + 54 - 37 != 4330` y `4348 + 90 - 75 != 4374`), así que el owner pasó el mismo módulo, sin código nuevo, a 2026-12-13, 2026-12-14 y 2026-12-15. La serie de 6 días resultante cumple el invariante y no conserva cifras viejas.  
- **Resultado real (2026-12-16, `history.json`):** 11-dic total 4.295 (0 nuevos / 0 desaparecidos; 0 bajadas / 0 subidas; día 1); 12-dic total 4.293 (35/37; 4/2; base `deabc27a-62cf-454f-aa0a-57284fac1512`); 13-dic total 4.330 (55/18; 18/1; base `e9e819d1-f90b-427f-9a15-2a440124a481`); 14-dic total 4.348 (146/128; 33/5; base `f662b349-f1da-4195-a666-be667aec82fc`); 15-dic total 4.374 (90/64; 31/3; base `a6899669-068e-4fc4-bd92-527eb3af260f`); 16-dic total 4.368 (50/56; 26/6; sin cambios). `latest.json` no cambió (generado 2026-12-16T21:03:24Z, total 4.368, movimiento 50/56, cambios 26/6) y `health.json` tampoco (ok, fecha 2026-12-16, último éxito 2026-12-16T21:04:01Z). El contrato v1 y los 57 campos siguen intactos.  
**Versión afectada:** `src/reproceso.py` (nuevo), `tests/test_reproceso.py` (nuevo), `docs/PENDIENTE.md`, `docs/ARQUITECTURA.md`, `docs/ESTADO.md`, `README.md`, `docs/HANDOVER-IA.md`, `docs/WEB.md`, `docs/PLAN.md`, `docs/CONTRATO-DATOS.md`, `docs/REGLAS-CALIDAD.md`

---

### D-056: Modelos vigilados pasan de 2 a 15 (Fase 1 C1)
**Fecha:** 2026-12-17  
**Estado:** Documentada — lista exacta de 15 modelos en `src/config.py`; próxima corrida diaria o `workflow_dispatch` publica 15 modelos; histórico antiguo conserva 2 por día hasta reproceso opcional; web Fase 1 lista en local pendiente de aprobación del dueño y commit. Revisada por D-058 (2026-12-17): la lista queda reducida a 9 modelos seleccionados.
**Contexto:** El catálogo público del 2026-12-17 tiene 4.381 fichas; los 15 modelos top por fichas activas (marca+modelo, igualdad normalizada sin alias ni subcadenas) suman 1.841 fichas. Modelos cercanos excluidos por ser distintos: Corolla Cross vs Corolla; Land Cruiser Prado/200/70 Series vs Land Cruiser; Explorer Sport/platinum/Sport Trac vs Explorer; Yaris Cross/Sedán/iA vs Yaris; Grand Cherokee L vs Grand Cherokee; Silverado LTD vs Silverado; GR Corolla vs Corolla.  
**Decisión:** Ampliar `MODELOS_VIGILADOS` en `src/config.py` a la lista ordenada de 15: Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer, Toyota Yaris, Jeep Grand Cherokee, Jeep Cherokee, Toyota Camry, Toyota RAV4, Ford Fiesta, Chevrolet Silverado.  
**Justificación:** Criterio medido y objetivo; sin alias; el contrato v1 no cambia (array `modelos` ya es lista aditiva de 57 campos).  
**Consecuencias:**  
- Próxima corrida diaria (o `workflow_dispatch`) publica 15 modelos en `latest.json` y `history.json`.  
- Serie histórica antigua mantiene 2 modelos/día hasta reproceso opcional (D-055 permite reproceso puntual).  
- Web Fase 1 (repo `CARRO_DATA_WEB_VE` cambios locales sin commit: `index.html`, `metodo.html`, `favicon.svg`, `og.png`, `preview.py`, `README.md`) ya preparada para mostrar 15 con "Ver todos".  
**Versión afectada:** `src/config.py`, `tests/test_config.py`, `tests/test_idempotencia.py`, `src/main.py`, `docs/DECISIONES.md`, `docs/PENDIENTE.md`, `docs/ESTADO.md`, `README.md`, `docs/WEB.md`, `docs/CONTRATO-DATOS.md`, `docs/ARQUITECTURA.md`, `docs/HANDOVER-IA.md`

---

### D-057: Etiquetas visibles vs. nombres internos del contrato v1
**Fecha:** 2026-12-17  
**Estado:** Documentada — aplica a la web Fase 1 y a cualquier consumidor de los JSON publicados.  
**Contexto:** En la web Fase 1 se cambiaron etiquetas visibles: "Desaparecidos" → "Retirados" y "Modelos vigilados" → "Modelos seleccionados". El dueño indica que esos términos no deben usarse fuera del proyecto para no romper el contrato de datos ni la compatibilidad con la web publicada y otros consumidores: los nombres internos del JSON y las claves internas no se renombran; solo cambian las etiquetas visibles.  
**Decisión:** Las etiquetas visibles al usuario pueden evolucionar sin tocar el contrato: `desaparecidos` se muestra como "Retirados"; `desaparecidos_vendidos` como "vendido(s)"; `desaparecidos_retirados` como "sin venta"; `modelos` se muestra como "Modelos seleccionados" (en config siguen siendo `MODELOS_VIGILADOS`/modelos vigilados técnicas). Los nombres de campos del contrato v1 (`desaparecidos`, `desaparecidos_vendidos`, `desaparecidos_retirados`, `modelos`, etc.), las claves internas del JS y las funciones exportadas NO se renombran para preservar compatibilidad con `latest.json`/`history.json`/`health.json` publicados, la web publicada y otros consumidores.  
**Consecuencias:** Cualquier renombre de campos internos exige nueva versión del contrato (v2) o decisión explícita; nunca por un cambio de copy. La tabla de equivalencias visible↔contrato queda documentada en `docs/CONTRATO-DATOS.md` §2.1 y `docs/WEB.md` §6.  
**Versión afectada:** `docs/CONTRATO-DATOS.md`, `docs/WEB.md`, `docs/DECISIONES.md`, `docs/ESTADO.md`, `docs/HANDOVER-IA.md`

---

### D-058: Modelos seleccionados pasan de 15 a 9 (revisión de D-056)
**Fecha:** 2026-12-17  
**Estado:** Documentada — lista exacta de 9 modelos en `src/config.py`; próxima corrida diaria o `workflow_dispatch` publica 9 modelos; web con `MAX_MODELOS_VISIBLES = 9` (rejilla 3x3 sin botón "Ver todos").  
**Contexto:** El dueño aprueba reducir de 15 a 9 para rejilla 3x3. Se midió el catálogo público de ConduceApp del 2026-12-17 (4.397 fichas) por igualdad normalizada marca+modelo, sin alias ni subcadenas. Cifras verificadas: Toyota Corolla 314, Toyota 4Runner 298, Toyota Fortuner 213, Toyota Land Cruiser 160, Toyota Corolla Cross 114, Toyota Hilux 107, Chevrolet Aveo 93, Ford Explorer 84, Chevrolet Optra 27 (suma 1.410 fichas).  
**Decisión:** `MODELOS_VIGILADOS` queda en la lista ordenada de 9: Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer, Chevrolet Optra. Orden descendente por fichas activas; Optra queda 9º por decisión del dueño.  
**Justificación:** Rejilla 3x3 equilibrada; criterio único y medido; el contrato v1 y las etiquetas visibles (D-057) no cambian.  
**Consecuencias:**  
- Próxima corrida diaria (o `workflow_dispatch`) publica 9 modelos en `latest.json` y `history.json`.  
- Web Fase 1 (`CARRO_DATA_WEB_VE/public/index.html`) usa `MAX_MODELOS_VISIBLES = 9` y muestra las 9 tarjetas en 3x3 sin botón "Ver todos".  
- D-056 se conserva como histórico; esta decisión revisa su lista de 15 a 9.  
**Versión afectada:** `src/config.py`, `tests/test_config.py`, `public/index.html` (repo web), `docs/DECISIONES.md`, `docs/PENDIENTE.md`, `docs/ESTADO.md`, `README.md`, `docs/WEB.md`, `docs/CONTRATO-DATOS.md`, `docs/ARQUITECTURA.md`, `docs/PLAN.md`, `docs/HANDOVER-IA.md`

---

### D-059: Nueva identidad visual del reporte: encabezado blanco, logo morado y título en versión beta
**Fecha:** 2026-12-17  
**Estado:** Documentada — cambios locales en `CARRO_DATA_WEB_VE` sin commit; `public/og.png` pendiente (sigue con azul y nombre viejo). El pendiente de `og.png` quedó resuelto con D-060 (2026-12-17): retirado por no aprobado.  
**Contexto:** El reporte estrena identidad visual en `index.html` y `metodo.html`: encabezado con fondo blanco, logo a la izquierda (`public/logo.png`, copia exacta del logo del dueño, morado `#9440dd`) y H1 «REPORTE DIARIO DEL MERCADO AUTOMOTRIZ VENEZOLANO (versión beta)». En `index` se elimina el subtítulo duplicado; en `metodo` se conserva «Método y estado técnico» y el enlace «← Volver al reporte» en morado.  
**Decisión:** Aplicar una paleta morada derivada del logo en ambas páginas y en el favicon: `#9440dd` acento, `#7a2fc2` hover, `#f2e8fc` acento suave, `#d9c2f2` borde de acento, `#f7f5fa` fondo, `#241a33` texto, `#655a78` texto suave y `#e3d9f0` bordes; los colores semánticos verde/ámbar/rojo quedan intactos. Actualizar `theme-color`, títulos y metadatos visibles al nuevo nombre; se conservan las menciones a `CARRO_DATA_VE` en el pie de contrato y la consola.  
**Justificación:** Identidad coherente con el logo del dueño y título en versión beta, sin alterar el comportamiento ni el contrato.  
**Consecuencias:**  
- No se toca la lógica JS, el contrato de datos, los campos internos ni los textos visibles de D-057 («Retirados», «Modelos seleccionados»).  
- `public/og.png` queda pendiente: sigue con azul y el nombre viejo porque no estaba en el encargo.  
**Versión afectada:** `public/index.html`, `public/metodo.html`, `public/favicon.svg`, `public/logo.png` (repo web), `docs/DECISIONES.md`, `docs/WEB.md`, `docs/ESTADO.md`, `docs/HANDOVER-IA.md`

---

### D-060: Retirar el og.png no aprobado y las meta de imagen social
**Fecha:** 2026-12-17  
**Estado:** Documentada — cambios locales en `CARRO_DATA_WEB_VE` sin commit; `public/og.png` eliminado y sin imagen social hasta que el dueño apruebe una nueva.  
**Contexto:** El `og.png` antiguo (azul, nombre viejo) no está aprobado y no debe estar en el proyecto. El dueño no aprobó generar una imagen nueva; si más adelante quiere miniatura social se decidirá.  
**Decisión:** Eliminar `public/og.png`; en `public/index.html` y `public/metodo.html` retirar las meta `og:image`, `og:image:width`, `og:image:height`, `og:image:alt`, `twitter:image` y `twitter:card`. Conservar `og:title`, `og:description`, `og:url`, `og:site_name`, `twitter:title` y `twitter:description`; la configuración OG de Ajustes/OG site_name del encabezado sigue siendo «REPORTE DIARIO DEL MERCADO AUTOMOTRIZ VENEZOLANO (versión beta)» (no se toca).  
**Justificación:** Evitar que la web publique una imagen social no aprobada y obsoleta; el resto de metadatos de texto sigue siendo válido.  
**Consecuencias:**  
- No hay imagen social ni meta `og:image`/`twitter:image` por ahora; si el dueño quiere miniatura social, se decidirá más adelante.  
- No se toca lógica JS, contrato ni etiquetas visibles D-057.  
**Versión afectada:** `public/index.html`, `public/metodo.html`, `public/og.png` (repo web), `docs/DECISIONES.md`, `docs/WEB.md`, `docs/ESTADO.md`, `docs/HANDOVER-IA.md`

---

### D-061: Alcance y experiencia pública orientada a concesionarios
**Fecha:** 2026-12-18  
**Estado:** APROBADA el 2026-12-18 por el dueño (opción 1 y decisión 3a: `metodo.html` sale de la navegación y queda accesible)  
**Contexto:** La web actual es un reporte técnico con bloques de calidad, reglas y salud del pipeline visibles. El destino del usuario cambia: ahora es un concesionario de vehículos nuevos y usados que necesita comprar al mejor precio y vender con referencia competitiva, de forma gratuita.  
**Opciones:**  
1. (Elegida) Rediseñar la web completa con enfoque de concesionario: nuevos y usados separados, cobertura nacional primero, metodología documental accesible y sin bloques técnicos ni la palabra «margen».  
2. Ajuste incremental de la portada actual conservando los bloques técnicos y añadiendo cifras de compra y venta.  
3. Mantener el reporte técnico y publicar la herramienta para concesionarios como página aparte.  
**Decisión aprobada:** Opción 1. Portada pública orientada al concesionario, gratis, con nuevos y usados separados, cifras nacionales primero y ciudad solo con muestra suficiente, sección de metodología documental y bloques sin muestra omitidos. Se retiran de la vista pública la calidad de fichas, las reglas R08/R12/R10, «Ver las 14 reglas», la salud y los errores del pipeline y los mensajes de «sin datos». Se sustituye «margen» por «brecha pedido-cierre». `metodo.html` sale de la navegación de la portada y queda accesible por enlace directo, con la metodología documental intacta; no se elimina.  
**Justificación:** El reporte técnico no responde a la pregunta del concesionario (a cuánto compra y a cuánto vende con referencia de mercado). La opción 1 evita dos relatos contradictorios en la misma web; las opciones 2 y 3 dejan el ruido técnico o duplican mantenimiento. Sacar `metodo.html` de la navegación quita ruido sin perder la metodología.  
**Consecuencias:**  
- Nueva portada orientada al vendedor y al comprador; las secciones sin datos desaparecen, no se rellenan.  
- El contrato v1 y las etiquetas visibles de D-057 no se tocan.  
- La identidad visual de D-059 y la parrilla de 9 modelos se mantienen.  
- `metodo.html` deja de estar en la navegación principal y sigue disponible por URL directa.  
**Versión afectada:** `docs/AJUSTE-WEB-VENDEDORES.md`, `docs/WEB.md`, `public/index.html` (repo web)

---

### D-062: Reglas de datos, nuevos/usados, atípicos y umbrales de muestra
**Fecha:** 2026-12-18  
**Estado:** APROBADA el 2026-12-18 por el dueño (opción 1; decisiones 1a y 2a del expediente)  
**Contexto:** La nueva experiencia necesita reglas explícitas sobre qué se compara y qué se muestra. Hoy no existe una regla escrita de nuevo/usado ni un umbral de muestra; las medianas pueden mezclar años, kilómetros y valores extremos.  
**Opciones:**  
1. (Elegida) Reglas propuestas completas: nuevos y usados separados; se excluyen de las medianas los autos por debajo de $3.000 y por encima de $200.000; n ≥ 20 mediana + P25/P75, n 10-19 mediana con sello «muestra preliminar», n < 10 se oculta; sin medianas por versión.  
2. Separar nuevos y usados con el criterio de kilómetros: nuevo = km 0, usado = cualquier km mayor que 0; mantener el resto de reglas propuestas.  
3. Sin umbrales de muestra: publicar toda mediana disponible y solo separar nuevos y usados.  
**Decisión aprobada:** Opción 1. Regla nuevo/usado (1a): nuevo = año actual o posterior, o km = 0; usado = años anteriores. Atípicos (2a): se excluyen de las medianas los autos por debajo de $3.000 y por encima de $200.000. Muestra: n ≥ 20 mediana + P25/P75; n 10-19 mediana con sello «muestra preliminar»; n < 10 se oculta; sin medianas por versión. No se reescribe ninguna regla existente de v1 ni de v2.  
**Justificación:** Sin separación, la mediana mezcla un 0 km con un usado de 150.000 km. Sin umbral de muestra, una mediana de 2 fichas se presenta como mercado. La opción 3 publica ruido; la 2 cambia el eje de comparación sin ventaja verificable. El criterio por año o km 0 es verificable con los campos del feed y la exclusión de extremos evita que un atípico mueva la mediana.  
**Consecuencias:**  
- Cambia qué tarjetas y medianas aparecen: los casos con n < 10 se ocultan y los de n 10-19 llevan sello de muestra preliminar; nuevos y usados nunca se mezclan; los extremos no entran en las medianas.  
- Las reglas se formalizan en `docs/REGLAS-CALIDAD.md` y `src/calidad/reglas.py`, con sus pruebas, cuando el dueño dé la orden de código.  
- Las reglas existentes de v1 y v2 quedan intactas.  
**Versión afectada:** `docs/REGLAS-CALIDAD.md`, `src/calidad/reglas.py`, `src/config.py`, `docs/AJUSTE-WEB-VENDEDORES.md`

---

### D-063: Backfill de `listing/{slug}`, condición legal, tabla D1, crudo R2 y ejecución manual por lotes
**Fecha:** 2026-12-18  
**Estado:** APROBADA el 2026-12-18 por el dueño (opción 1 y decisión 4a: se solicita autorización escrita a Conduce; mientras tanto se avanza E1 y E3 solo con el feed actual)  
**Contexto:** `GET /api/v1/landing/listing/{slug}` devuelve datos que el feed actual no trae: `published_at`, `location`, `seller.type` («Agencia»/«Particular»), `views`, `sold`, `sold_in_conduce`, `unavailable_since`, `specs.mileage`, `condition` y `valuation`. El piloto de 5 fichas (3 vendidas y 2 activas) respondió HTTP 200 con las 24 claves superiores, `published_at` anterior a `sold_date` en 3/3, `unavailable_since == sold_date` en las vendidas y precio de ficha igual al del feed. No hay endpoint masivo: es una petición por `slug`. El insumo de consulta es `docs/apis de conduce.txt`, que no se edita.  
**Opciones:**  
1. (Elegida) Backfill manual por lotes de `listing/{slug}`, con autorización escrita previa de Conduce, guardando datos en una tabla aditiva de D1 y el crudo en R2.  
2. Pedir a Conduce un export o bulk oficial y cargarlo sin llamadas una por una.  
3. No hacer backfill: usar solo el feed que ya consume el pipeline y dejar fuera velocidad, ciudad, vistas y stock envejecido.  
**Decisión aprobada:** Opción 1 con la decisión 4a: se solicita autorización escrita a Conduce para el backfill; la opción 2 (export o bulk oficial) queda como sustituta si Conduce la ofrece. Mientras no haya autorización escrita se avanza solo en E1 y E3 con el feed actual, y quedan bloqueados el backfill y cualquier llamada automatizada a `listing/{slug}`. Sin autorización no se ejecuta el backfill ni se escribe código de scraping ni de enriquecimiento diario; la opción 3 es el alcance vigente mientras tanto. La solicitud de autorización a Conduce es una acción pendiente del dueño/PM (el borrador de solicitud puede prepararse). Condición legal bloqueante: `https://conduceapp.com/legal/terminos` (actualizado 2026-10-08), cláusula 14.3 «Anti-Scraping (Tolerancia Cero)» prohíbe robots, spiders, scraping y extracción masiva y anuncia acciones penales; el Capítulo XXIII(c) prohíbe mecanismos automatizados para acceder, consultar, recopilar o extraer datos. `robots.txt` permite `/api/v1/landing/` y la OpenAPI habla de uso permitido con atribución, pero no cubre 521 llamadas automatizadas.  
**Justificación:** El endpoint aporta la señal de venta y de vendedor que el catálogo actual no tiene, y con ella la referencia de precio de cierre. La ejecución manual respeta el techo comprobado de 200 peticiones por ventana (reinicio diario no confirmado) y deja rastro auditable por lote; automatizarla sin permiso expondría al proyecto a la cláusula 14.3. Pedir autorización primero protege al proyecto y no frena E1 ni E3.  
**Consecuencias:**  
- Acción pendiente del dueño/PM: solicitar autorización escrita a Conduce (el borrador puede prepararse).  
- Mientras no haya autorización: solo E1 y E3 con el feed actual; nada de backfill, llamadas automatizadas a `listing/{slug}` ni código de scraping o enriquecimiento diario.  
- Si se autoriza, límite comprobado `x-ratelimit-limit: 200` y `x-ratelimit-remaining` baja uno por petición; la ventana de reinicio no está confirmada y no hay `x-ratelimit-reset` ni `Retry-After`. Plan: 150-160 fichas/día en tandas de 30-50 con pausa de 2-5 s, idempotencia y checkpoint por `slug`; 4 días hábiles para las 521 fichas. Detener el día si `remaining` ≤ 25 o si el encabezado no aparece.  
- Si se autoriza: tabla D1 aditiva y crudo en R2; reejecución idempotente sin duplicados y log por lote con solicitadas, ok, 404, errores y pendientes.  
- Privacidad: se guarda y publica solo ciudad y tipo de vendedor; nunca nombre, foto ni WhatsApp de `seller`.  
- `published_at`, `unavailable_since`, `views`, `seller` y `sold_in_conduce` no están en el esquema OpenAPI y pueden cambiar sin aviso; se validan tras cada lote y se guarda solo lo verificado.  
- `sold` significa «vendido o retirado»: se usa `sold_in_conduce` contrastado con `sold_date` y se valida `success`, `price` y `published_at < unavailable_since`.  
- `location` es texto libre que a veces omite la ciudad: exige parser y regla de ciudad desconocida. `valuation` puede faltar o traer `low`/`high` nulos: no se asume.  
- Una ficha vendida puede dejar de responder antes del backfill: se registra el hueco, no se inventa el dato.  
**Versión afectada:** `src/extracto/cliente_api.py`, `src/almacenamiento/d1.py`, `src/almacenamiento/r2.py`, `docs/AJUSTE-WEB-VENDEDORES.md`

---

### D-064: Contrato aditivo v1, documentación, evidencia y cierre
**Fecha:** 2026-12-18  
**Estado:** APROBADA el 2026-12-18 por el dueño (opción 1)  
**Contexto:** El ajuste añade campos y significados nuevos, pero `latest.json`, `history.json` y `health.json` ya están publicados y tienen consumidores. Cualquier cambio de nombres o de tipos rompería la web y los históricos.  
**Opciones:**  
1. (Elegida) Evolución aditiva de v1: solo añadir campos, nunca renombrar ni eliminar; documentar, evidenciar y cerrar con acta.  
2. Subir a v2 con renombres y limpieza de campos internos.  
3. Congelar v1 sin campos nuevos y dejar el ajuste solo en la capa visual.  
**Decisión aprobada:** Opción 1. Se añaden solo campos; los 57 campos actuales y las etiquetas visibles de D-057 no cambian. El cierre exige matriz de cumplimiento completa, acta con fecha real, commits de ambos repos, gates `verificar_todo.py` 17/17 y `verificar_coherencia.py` 56/56 (o la cifra real vigente), suite de pruebas en verde, verificación en producción con `Cache-Control: no-cache` y aprobación del dueño con salida real.  
**Justificación:** Aditivo preserva compatibilidad y evita una migración doble; la opción 2 obliga a tocar consumidores, y la 3 deja fuera los datos que justifican el ajuste.  
**Consecuencias:**  
- El array `modelos` sigue siendo lista aditiva y los campos existentes conservan nombre y tipo.  
- El histórico anterior mantiene sus valores hasta un reproceso opcional.  
- Ninguna entrega pasa a «Hecho» sin salida real del dueño; si algo falla después de publicar, la decisión se reabre y se corrige antes de dar el cierre por bueno.  
**Versión afectada:** `docs/CONTRATO-DATOS.md` v1, `docs/AJUSTE-WEB-VENDEDORES.md`, `docs/DECISIONES.md`, `docs/PENDIENTE.md`

---

## 6. DECISIONES PENDIENTES (ABIERTAS)

Estas preguntas están identificadas pero **no resueltas**. Se moverán a la sección 5 cuando se decidan.

> **Actualización 2026-11-30:** P-003 quedó resuelta por la decisión D-027 (coincidencia por igualdad normalizada con alias explícitos), verificada contra el catálogo real.

| ID provisional | Pregunta | Depende de | Impacto si se pospone |
|---|---|---|---|
| P-001 | ¿Reglas de calidad propias para el feed `/sale-prices` (v2 de `rules_v1`)? | D-022 | **Aparcada el 2026-12-16 por decisión del owner:** sin plan activo; se retoma si se monetiza el feed |
| P-002 | ¿Mitigación del cron caído en silencio (heartbeat externo)? | D-008, D-024 | **Riesgo aceptado explícitamente por el owner el 2026-12-16:** sin mitigación por ahora; se revisa si el cron vuelve a fallar |
| P-004 | ~~¿Qué ocurre con el backlog de días fallidos al reprocesar?~~ | D-024 | **Resuelta y cerrada el 2026-12-16 por D-055:** reproceso puntual ejecutado y aceptado sobre 11 a 15; la serie de 6 días ya no tiene cifras viejas |
| P-005 | ¿Se implementa validación efectiva de imágenes (descargar y verificar)? | D-016 | **Aparcada el 2026-12-16 por decisión del owner:** sin plan activo; se retoma si se añaden imágenes |
| P-007 | ~~¿Cuál es el CORS realmente aplicado en el bucket `conduce-publico`?~~ | D-009, D-011 | **Resuelta el 2026-12-09 por D-039**: el bucket tiene `https://maryendigital.com` y `https://www.maryendigital.com`, solo `GET` y `HEAD`; `ORIGENES_CORS` ya lo refleja. **Actualizada el 2026-12-16 (D-054)**: se añadió `https://datos.maryendigital.com` y siguen solo `GET` y `HEAD` |
| P-008 | ~~¿La clave de gemelo (R12) debe incluir `country_id`?~~ | D-027, D-036 | **Resuelta el 2026-12-09 por D-036**: la clave NO incluye el país; `rules_v2` se queda congelado |

> La lista completa de preguntas abiertas vive en `docs/PENDIENTE.md` (fuente de verdad, D-041).

---

## 7. CONTROL DE VERSIONES DE ESTE DOCUMENTO

| Versión | Fecha | Cambio | Autor |
|---------|-------|--------|-------|
| 1.0 | 2026-12-01 | Creación inicial: 25 decisiones (D-001 a D-025) y 5 pendientes | Qwen3.8 |
| 1.1 | 2026-11-30 | Añadida D-026 (caché solo en local) al iniciar la Fase 2 | Qwen3.8 |
| 1.2 | 2026-11-30 | Añadida D-027 (coincidencia de modelo por igualdad). P-003 resuelta | Qwen3.8 |
| 1.3 | 2026-12-03 | Añadida D-028 (el Corolla 2029 se cuenta como error; R03 se queda en +1) | MCode |
| 1.4 | 2026-12-03 | Añadida D-029 (cliente HTTP con urllib y User-Agent propio). Pieza 3 de la Fase 2 | MCode |
| 1.5 | 2026-12-03 | Añadida D-030 (`fuentes.py` verbatim y respuesta completa para archivar). Pieza 4 de la Fase 2 | MCode |
| 1.6 | 2026-12-03 | Añadida D-031 (un único comando de verificación del proyecto) | MCode |
| 1.7 | 2026-12-08 | Añadidas D-032 (el techo de R03 se ancla a la fecha del snapshot) y D-033 (R12 exige ids distintos). Pieza 7 de la Fase 2 | MCode |
| 1.8 | 2026-12-09 | Añadidas D-036 (el gate incluye reglas, evaluador y suite), D-037 (`docs/PENDIENTE.md` como fuente de verdad del estado) y D-038 (`base_mediana` en el bloque `mercado`). Correcciones de la auditoría del repo | MCode |
| 1.10 | 2026-12-09 | Corrección de numeración: la decisión del gate pasa a **D-040** y la de `docs/PENDIENTE.md` a **D-041**, para que ningún número ya publicado cambie de significado. Se restituyen **D-036** (R12 sin `country_id`, que cerraba P-008) y **D-037** (`docs/ESTADO.md` como fuente de verdad). Los ficheros de tests de extracción se consolidan en `tests/test_extraccion.py` | MCode |
| 1.11 | 2026-12-09 | Añadida D-042 (las tildes del código Python solo donde están declaradas, con un check que las vigila). Cierra el lote "ASCII puro" de la auditoría | MCode |
| 1.13 | 2026-12-10 | Añadidas D-045 (R2 con `urllib` y firma AWS v4 propia, sin `boto3`) y D-046 (el bucket se deduce del prefijo de la clave y el público solo admite los 3 JSON). Pieza 10 cerrada: el gate pasa a 13 chequeos y la suite a 194 tests | MCode |
| 1.14 | 2026-12-10 | Añadida D-047 (D1 con `urllib` de la librería estándar, sin `requests`: el proyecto se queda sin dependencias externas). Pieza 11 cerrada: el gate pasa a 14 chequeos y la suite a 224 tests | MCode |
| 1.15 | 2026-12-10 | Añadida D-048 (la publicación se parte en dos: `publicacion/reporte.py` arma los dicts y el orquestador los publica). Pieza 12 cerrada: el gate pasa a 15 chequeos y la suite a 262 tests | MCode |
| 1.16 | 2026-12-10 | Añadida D-049 (cada tabla diaria se borra con su propia columna de fecha y el precio de referencia es el de antes de la corrida). Pieza 13 cerrada: el gate pasa a 16 chequeos y la suite a 277 tests | MCode |
| 1.17 | 2026-12-10 | Añadida D-050 (el cron del workflow va en UTC y el paso del pipeline no lleva `continue-on-error`). Pieza 15 cerrada: el gate pasa a 17 chequeos y la suite a 295 tests | MCode |
| 1.18 | 2026-12-12 | Añadida D-051 (la web va en un repo nuevo y dedicado, en `datos.maryendigital.com`, sin tocar el Worker `maryendigital`; el CORS se amplía). Se crea `docs/WEB.md` | MCode |
| 1.12 | 2026-12-10 | Añadidas D-043 (el bloque `cambios_precio` cuenta comparando precios) y D-044 (el precio anterior se busca por id en texto y por el id del catalogo). Pieza 9 cerrada: el gate pasa a 12 chequeos y la suite a 168 tests | MCode |
| 1.9 | 2026-12-09 | Añadida D-039 (`ORIGENES_CORS` refleja el CORS real del bucket, medida con `wrangler`). Cierra P-007 | MCode |
| 1.19 | 2026-12-14 | Añadida D-052 (el crudo del bucket privado lleva una clave por corrida: `raw/<origen>/<fecha>/<corrida>.json`). Tres tests nuevos en `tests/test_almacenamiento_r2.py` | MCode |
| 1.20 | 2026-12-15 | Añadida D-053 (la base de comparación es el reporte publicado del día de referencia: report-to-report). Decidida, pendiente de implementar; el mecanismo de precios previos de D-049 queda obsoleto | Qwen3.7 |
| 1.21 | 2026-12-16 | D-053 implementada y aceptada: gate 17/17, primera corrida real (2026-12-16) con movimiento report-to-report e invariante cuadrado, migración 18 -> 19 aplicada en D1. Segunda pasada de cifras en README, ESTADO y WEB | Dev CARRO-DATA-VE |
| 1.22 | 2026-12-16 | Añadida D-054: la web estática se sirve con el Cloudflare Worker `carro-data-web-ve` (Workers Assets/Builds) conectado al repo `mcoderv/CARRO_DATA_WEB_VE`; sustituye solo el hosting de D-051. Se actualiza `ORIGENES_CORS` con `https://datos.maryendigital.com` | Dev CARRO-DATA-VE |
| 1.23 | 2026-12-16 | D-054 implementada y aceptada y pieza 16 cerrada (16 de 16): web activa en `https://datos.maryendigital.com/`, CORS del bucket aplicado con los 3 orígenes y solo `GET`/`HEAD` | Dev CARRO-DATA-VE |
| 1.24 | 2026-12-16 | Añadida D-055 (reproceso puntual de 2026-12-11 y 2026-12-12 desde los crudos de R2 con la lógica D-053, implementado en `src/reproceso.py`); P-004 resuelta, P-002 aceptada como riesgo, P-001 y P-005 aparcadas | Dev CARRO-DATA-VE |
| 1.25 | 2026-12-16 | D-055 ejecutada y aceptada: reproceso real de 2026-12-11 a 2026-12-15 (11-12 primero; 13-15 porque 13 y 15 no cuadraban el invariante con las cifras viejas); serie de 6 días cuadrada, `latest.json` y `health.json` intactos | Dev CARRO-DATA-VE |
| 1.26 | 2026-12-17 | Añadida D-056 (modelos vigilados pasan de 2 a 15 (Fase 1 C1)); criterio top 15 por fichas activas exactas marca+modelo en catálogo público del 2026-12-17 (4.381 fichas; suma 1.841), igualdad normalizada sin alias ni subcadenas; contrato v1 intacto (array modelos ya es lista aditiva); próxima corrida diaria o workflow_dispatch publica 15 modelos; web Fase 1 lista en local pendiente de aprobación del dueño | Dev CARRO-DATA-VE |
| 1.27 | 2026-12-17 | Añadida D-057 (etiquetas visibles vs. nombres internos del contrato v1): solo cambian etiquetas visibles ("Retirados", "vendidos", "sin venta", "Modelos seleccionados"); los campos del contrato y claves internas no se renombran; renombre interno exige v2 o decisión explícita | Dev CARRO-DATA-VE |
| 1.28 | 2026-12-17 | Añadida D-058 (revisión de D-056): modelos seleccionados pasan de 15 a 9 (6 primeros por fichas activas más Chevrolet Aveo, Ford Explorer y Chevrolet Optra; catálogo 2026-12-17 con 4.397 fichas; suma 1.410); contrato v1 y etiquetas visibles (D-057) intactos; web con `MAX_MODELOS_VISIBLES = 9` en rejilla 3x3 sin botón "Ver todos" | Dev CARRO-DATA-VE |
| 1.29 | 2026-12-17 | Añadida D-059 (nueva identidad visual del reporte): encabezado blanco, logo morado `public/logo.png` y H1 «REPORTE DIARIO DEL MERCADO AUTOMOTRIZ VENEZOLANO (versión beta)»; paleta morada derivada del logo en index, metodo y favicon; sin tocar lógica JS, contrato ni etiquetas D-057; `og.png` pendiente | Dev CARRO-DATA-VE |
| 1.30 | 2026-12-17 | Añadida D-060 (retirada del `og.png` no aprobado y de las meta de imagen social): eliminado `public/og.png`; retiradas `og:image`, `og:image:width`, `og:image:height`, `og:image:alt`, `twitter:image` y `twitter:card`; conservadas el resto de meta OG/Twitter; sin imagen social hasta nueva aprobación del dueño | Dev CARRO-DATA-VE |
| 1.31 | 2026-12-18 | Añadida D-061 (alcance y experiencia pública orientada a concesionarios) como propuesta: portada gratuita, nuevos y usados separados, nacional primero, sin bloques técnicos ni «margen»; pendiente de aprobación del dueño | Memory Keeper CARRO-DATA-VE |
| 1.32 | 2026-12-18 | Añadida D-062 (reglas de datos, nuevos/usados, atípicos y umbrales de muestra) como propuesta: criterio nuevo/usado y exclusión de extremos pendientes del dueño; no se reescribe v1 ni v2 | Memory Keeper CARRO-DATA-VE |
| 1.33 | 2026-12-18 | Añadida D-063 (backfill de `listing/{slug}`) como propuesta y condicionada a autorización escrita de Conduce por la cláusula 14.3; límite 200 por ventana con reinicio no confirmado, 150-160 fichas/día en tandas de 30-50, D1 aditiva y crudo R2, privacidad del vendedor | Memory Keeper CARRO-DATA-VE |
| 1.34 | 2026-12-18 | Añadida D-064 (contrato aditivo v1, documentación, evidencia y cierre) como propuesta: matriz de cumplimiento por fase, acta, gates y verificación en producción antes de pasar a Hecho | Memory Keeper CARRO-DATA-VE |
| 1.35 | 2026-12-18 | D-061 a D-064 aprobadas por el dueño (opciones 1a, 2a, 3a y 4a): nuevo = año actual o posterior o km 0 y exclusión de <$3.000 y >$200.000 de medianas; `metodo.html` sale de la navegación y queda accesible; se solicita autorización escrita a Conduce y hasta entonces solo E1 y E3 con el feed actual; índice actualizado a APROBADA | Memory Keeper CARRO-DATA-VE |

---

**Fin del documento DECISIONES.md**  
**Próximo paso:** las 16 piezas están cerradas y la web está activa en `https://datos.maryendigital.com/`; D-055 está ejecutada y aceptada (serie de 6 días cuadrada en `history.json`); D-056 registró el paso de 2 a 15 modelos vigilados y D-058 revisa la lista a 9 modelos seleccionados; D-057 fija etiquetas visibles separadas de los nombres internos del contrato v1, D-059 estrena identidad visual morada, D-060 retira el `og.png` no aprobado y D-061 a D-064, aprobadas el 2026-12-18 (64 decisiones en total), fijan el ajuste web para concesionarios: E1 y E3 pendientes de la orden «haz código» del dueño con el feed actual, y E2 bloqueada hasta la autorización escrita de Conduce; estado completo en `docs/PENDIENTE.md` y el expediente en `docs/AJUSTE-WEB-VENDEDORES.md`.
