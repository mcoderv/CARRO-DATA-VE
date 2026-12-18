# AJUSTE-WEB-VENDEDORES.md
> **Decisiones D-061 a D-064 aprobadas por el dueño el 2026-12-18.** El plan sigue en ejecución: nada está hecho hasta tener salida real del dueño.

## 1. Objetivo
Crear una herramienta web gratuita para concesionarios de vehículos nuevos y usados que permita comprar al mejor precio y vender con referencia competitiva, sin bloques técnicos visibles para el público.

## 2. Alcance
- **Nuevos y usados separados** (regla aprobada 1a): nuevo = año actual o posterior, o km = 0; usado = años anteriores.
- **Cobertura nacional**: prioridad a cifras nacionales; una ciudad solo se muestra con muestra suficiente.
- **Reglas de muestra aprobadas**: n ≥ 20 mediana + P25/P75; n 10-19 mediana con sello «muestra preliminar»; n < 10 se oculta. Sin medianas por versión.
- **Exclusión de valores extremos aprobada (2a)**: fuera de las medianas los autos por debajo de $3.000 y por encima de $200.000.
- **Sin la palabra «margen»**: se habla de «brecha pedido-cierre».
- **`metodo.html` (aprobado 3a)**: sale de la navegación de la portada y queda accesible por enlace directo; no se elimina.
- **Fases**:
  - **E1**: limpieza de la portada pública y reglas de datos.
  - **E2**: backfill manual de fichas vendidas vía `GET /api/v1/landing/listing/{slug}`, tabla aditiva en D1 y crudo en R2. Bloqueada hasta autorización escrita de Conduce (ver §7).
  - **E3**: nueva portada orientada al concesionario con datos reales del feed actual.
  - **E4**: cierre, evidencia y sincronización.

### Datos comprobados de la fuente `listing/{slug}`
- Límite observado: `x-ratelimit-limit: 200` por ventana; `x-ratelimit-remaining` baja uno por petición (199, 198, 197, 196, 195 en cinco respuestas). **Ventana de reinicio no confirmada**: no hay `x-ratelimit-reset` ni `Retry-After`.
- No existe endpoint masivo de fichas completas: es una petición por `slug`.
- Plan si se autoriza: 150-160 fichas/día en lotes de 30-50 con pausa de 2-5 s, idempotencia y checkpoint por `slug`; 4 días hábiles para las 521 fichas objetivo. Detener el día si `x-ratelimit-remaining` ≤ 25 o si el encabezado no aparece; no apretar a 200 por ventana.
- Piloto de 5 fichas (3 vendidas + 2 activas), todas HTTP 200: `published_at` anterior a `sold_date` en 3/3, `unavailable_since == sold_date` en las vendidas, precio de ficha igual al del feed; en las activas `sold=false`, `sold_in_conduce=false`, `unavailable_since=null`.

### Dos escenarios de tiempo (sin fecha de cierre prometida)
| Escenario | Alcance | Duración estimada |
|---|---|---|
| (a) Con autorización escrita de Conduce | E1-E4 completas, incluido el backfill manual | 5-7 días hábiles de trabajo efectivo, de los cuales hasta 4 son backfill ejecutado por el dueño |
| (b) Mientras no haya autorización (vigente por la decisión 4a) | Solo feed actual: limpieza de portada, reglas de datos y nueva portada con ventas, precios y cambios del feed | 3-4 días hábiles; quedan fuera velocidad, ciudad, vistas y stock envejecido |

## 3. Fuera de alcance
- Bloques técnicos visibles para el público: calidad de fichas, reglas R08/R12/R10, «Ver las 14 reglas», salud o errores del pipeline, mensajes de «sin datos».
- Uso de la palabra «margen».
- Bloques sin muestra: se omiten, no se rellenan.
- Implementación del feed `/referrals/cars`, `/referrals/ticker` y fichas individuales (roadmap v2).
- Romper el contrato v1: solo evolución aditiva, sin renombrar campos internos.
- Backfill, llamadas automatizadas a `listing/{slug}` o código de scraping o enriquecimiento diario sin autorización escrita de Conduce.

## 4. Matriz de cumplimiento
Cada entrega se marca **Hecho** solo con salida real del dueño; nada pasa a Hecho por documento o por prueba local.

| Fase | Entregable | Criterio de aceptación medible | Evidencia exigida | Responsable | Estado |
|---|---|---|---|---|---|
| E1 | Portada pública limpia y reglas de datos | Sin bloques de calidad, reglas, salud, errores ni «sin datos»; selector Nuevos/Usados funcional y sin mezclar (nuevo = año actual o posterior o km 0; usado = años anteriores); umbrales de muestra n ≥ 20, n 10-19 y n < 10 aplicados; extremos < $3.000 y > $200.000 fuera de las medianas; cero apariciones de «margen»; etiquetas visibles según D-057; `metodo.html` fuera de la navegación y accesible por URL directa; pruebas y gate en verde | Diff de la portada, pruebas, salida real del dueño, vista previa local | Diseñador, Dev, Tester | Lista para iniciar con la orden «haz código» del dueño |
| E2 | Backfill de fichas vendidas (condicionado) | Autorización escrita de Conduce archivada (la solicitud es acción pendiente del dueño/PM; el borrador puede prepararse); piloto de 5 fichas repetible; tabla D1 aditiva y crudo en R2; cobertura ≥ 95 % de las ventas objetivo; reejecución idempotente sin duplicados; `published_at` < `sold_date`; `sold_in_conduce` contrastado con `sold_date`; precio de ficha igual al feed; sin nombre, foto ni WhatsApp; log por lote con solicitadas, ok, 404, errores y pendientes | Autorización escrita archivada, log por lote, consulta de conteo en D1, muestra de crudos R2 | Investigador, Dev, Dueño | Bloqueada por autorización escrita de Conduce |
| E3 | Nueva portada para concesionario | Solo con el feed actual mientras no haya autorización; datos reales de comprar, vender, ventas de 90 días y movimiento; bloques sin muestra omitidos; cobertura nacional primero y ciudad solo con n ≥ 20; `python preview.py --fixture` validado; pruebas sin red; revisión móvil y escritorio; sin términos técnicos visibles | Vista previa validada, capturas móvil/escritorio, pruebas, salida real del dueño | Diseñador, Dev, Tester | Lista para iniciar con la orden «haz código» del dueño |
| E4 | Cierre y sincronización | Acta de cierre completa; estado de D-061 a D-064 aprobado; gates `verificar_todo.py` 17/17 y `verificar_coherencia.py` 56/56 (o cifra real vigente); suite de pruebas en verde; verificación en producción con `Cache-Control: no-cache`; commits de ambos repos; `PENDIENTE.md` actualizado; aprobación del dueño con salida real | Acta firmada, salidas de los gates, respuesta HTTP de producción, hashes de los archivos | PM, Dueño | Pendiente |

## 5. Roles
- **Dueño**: define alcance, aprueba las decisiones, solicita la autorización a Conduce junto con el PM, da la orden «haz código», ejecuta el backfill manual si se autoriza y valida cada entrega con salida real.
- **PM**: coordina el flujo, mantiene el expediente como documento único y puede preparar el borrador de la solicitud a Conduce.
- **Investigador**: verifica la fuente, el límite real y los campos; aporta la evidencia del piloto.
- **Diseñador UI/UX**: define la experiencia para concesionarios.
- **Dev**: implementa las reglas de datos y la nueva portada; no escribe scraping ni enriquecimiento diario sin autorización escrita.
- **Tester**: valida reglas de muestra, selector Nuevos/Usados y pruebas sin red.

## 6. Metodología
- Un solo expediente para el ajuste: este documento.
- Decisiones en `docs/DECISIONES.md`: D-061 a D-064 aprobadas el 2026-12-18.
- Ninguna entrega pasa a **Hecho** sin salida real del dueño.
- Las cifras viven en un solo lugar: `docs/PENDIENTE.md` para el estado y este expediente para la matriz; no se duplican números en otros documentos.
- Verificación con `python scripts/verificar_todo.py` y `python scripts/verificar_coherencia.py` antes de cada cierre.
- `docs/apis de conduce.txt` es insumo de consulta: no se edita.

## 7. Riesgos
- **Legal bloqueante**: cláusula 14.3 «Anti-Scraping (Tolerancia Cero)» y Capítulo XXIII(c) de los términos de Conduce prohíben acceso automatizado y extracción masiva. Sin autorización escrita o export/bulk oficial no hay backfill ni código de scraping; la solicitud de autorización es acción pendiente del dueño/PM.
- **Ventana del límite no confirmada**: se conoce el techo de 200 por ventana (reinicio diario no confirmado); el plan usa 150-160/día con parada en remaining ≤ 25.
- **Campos fuera de OpenAPI**: `published_at`, `unavailable_since`, `views`, `seller` y `sold_in_conduce` no están documentados y pueden cambiar sin aviso.
- **`location` sin ciudad estructurada**: texto libre que a veces omite la ciudad; exige parser y regla de ciudad desconocida.
- **`valuation` incompleto**: puede venir nulo o con `low`/`high` nulos; no se asume que exista.
- **Privacidad del vendedor**: `seller` trae nombre, foto y a veces WhatsApp; solo se publica tipo de vendedor y ciudad.
- **Fichas vendidas que desaparecen**: una ficha puede dejar de responder antes del backfill; se registra el hueco, no se inventa.
- **Ejecución manual**: el backfill depende de la disponibilidad del dueño en tandas diarias.
- **Tiempos de validación del dueño**: cada entrega espera su salida real; el calendario depende de esa validación.

## 8. Decisiones aprobadas del dueño (2026-12-18)
| # | Pregunta | Opciones | Decisión aprobada |
|---|---|---|---|
| 1 | Regla nuevo/usado | (a) Nuevo = año actual o posterior, o km = 0; usado = años anteriores. (b) Nuevo = solo km = 0; usado = todo lo demás | **1a**: nuevo = año actual o posterior, o km = 0; usado = años anteriores |
| 2 | Excluir autos < $3.000 y > $200.000 de las medianas | (a) Excluir ambos extremos. (b) No excluir y mostrar el dato tal cual | **2a**: se excluyen ambos extremos de las medianas |
| 3 | `metodo.html` | (a) Sale de la navegación y queda accesible. (b) Se elimina del repo web | **3a**: sale de la navegación y queda accesible por enlace directo |
| 4 | Autorización a Conduce | (a) Solicitar autorización escrita para el backfill. (b) Plan sin backfill, solo con el feed actual | **4a**: se solicita autorización escrita a Conduce; mientras tanto se avanza E1 y E3 solo con el feed actual; backfill y llamadas automatizadas a `listing/{slug}` bloqueados hasta autorización escrita; sin autorización no se escribe código de scraping ni de enriquecimiento diario. La solicitud es acción pendiente del dueño/PM; el borrador puede prepararse |

## 9. Decisiones relacionadas
- D-056: modelos vigilados pasan de 2 a 15.
- D-057: etiquetas visibles vs. nombres internos del contrato v1.
- D-058: modelos seleccionados pasan de 15 a 9.
- D-059: nueva identidad visual del reporte.
- D-060: retirada del `og.png` no aprobado y de las meta de imagen social.
- D-061: alcance y experiencia pública orientada a concesionarios (aprobada el 2026-12-18).
- D-062: reglas de datos, nuevos/usados, atípicos y umbrales de muestra (aprobada el 2026-12-18).
- D-063: backfill de `listing/{slug}`, condición legal, D1 aditiva y crudo R2 (aprobada el 2026-12-18).
- D-064: contrato aditivo v1, documentación, evidencia y cierre (aprobada el 2026-12-18).

## 10. Acta de cierre (plantilla, pendiente de completar)
| Campo | Valor |
|---|---|
| Fecha real de cierre | |
| Commits de ambos repos | |
| Gates (`verificar_todo.py` / `verificar_coherencia.py`) | |
| URL y fecha del reporte verificado | |
| Matriz de cumplimiento completa | |
| Huecos declarados | |
| Aprobación del dueño (salida real) | |

## 11. Notas
- La web mantiene 9 modelos seleccionados en rejilla 3x3, sin botón «Ver todos» (`MAX_MODELOS_VISIBLES = 9`).
- La paleta morada y el logo del dueño se mantienen coherentes con la identidad visual (D-059).
- El total de decisiones del proyecto es 64 (D-001 a D-064).
