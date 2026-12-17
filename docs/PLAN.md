# PLAN DEL PROYECTO: CARRO_DATA_VE 🚗📊

**Versión:** 1.0  
**Fecha de aprobación:** 2026-12-01  
**Estado:** En ejecución - Fase 2 (código) · 16 de 16 piezas  
**Propietario:** Maryen Digital  
**Ingeniero/Auditor:** Qwen3.8  

---

## 1. RESUMEN EJECUTIVO

CARRO_DATA_VE es un pipeline de ingeniería de datos que extrae, valida, transforma y publica diariamente métricas del mercado automotriz venezolano desde ConduceApp.com. El sistema opera completamente en capas gratuitas (GitHub Actions, Cloudflare R2, Cloudflare D1, UptimeRobot) y genera un histórico confiable para análisis de tendencias, detección de anomalías y generación de contenido de mercado.

**Frecuencia de ejecución:** Diaria a las 02:30 VET (06:30 UTC)  
**Fuentes de datos:** `/api/v1/landing/catalog` (~3.650 vehículos) y `/api/v1/landing/sale-prices` (~470 ventas reales)  
**Publicación:** `https://datosve.maryendigital.com/publico/` (latest.json, history.json, health.json)  
**Contrato de datos:** v1 (evolución aditiva)  
**Reglas de calidad:** `rules_v2` (R01-R14, dos niveles: ERROR y ADVERTENCIA)  

---

## 2. VISIÓN Y MISIÓN

### Visión
Convertir datos crudos del mercado automotriz venezolano en inteligencia accionable, permitiendo:
- Identificar tendencias de precios y disponibilidad
- Detectar anomalías y errores en fichas de vehículos
- Generar contenido de valor para el mercado venezolano
- Construir un histórico confiable para análisis a largo plazo

### Misión
Operar un pipeline de datos automatizado, idempotente y auditable que:
- Extraiga datos de ConduceApp.com respetando límites de tasa
- Valide la calidad de cada ficha con reglas versionadas
- Almacene snapshots crudos inmutables para trazabilidad completa
- Publique métricas diarias en formato JSON para consumo web
- Permita reprocesar el histórico si las reglas de calidad cambian

---

## 3. OBJETIVOS

### Objetivo Principal
Construir y operar un pipeline de datos diario que genere un histórico confiable del mercado automotriz venezolano, con métricas de calidad, precios y disponibilidad, publicable en una web estática sin backend.

### Objetivos Específicos (SMART)

| # | Objetivo | Específico | Medible | Alcanzable | Relevante | Temporal |
|---|----------|-----------|---------|------------|-----------|----------|
| 1 | Extraer datos diariamente | Catálogo + precios de cierre | 2 peticiones/día | ✅ API pública | Base del histórico | Continuo |
| 2 | Validar calidad de fichas | 14 reglas R01-R14 | % sin errores / con errores | ✅ Definidas | Confianza en datos | Continuo |
| 3 | Calcular métricas de mercado | Total, mediana, nuevos/desaparecidos | 10+ métricas diarias | ✅ Algoritmos claros | Análisis de tendencias | Continuo |
| 4 | Publicar JSON para web | latest/history/health.json | 3 archivos actualizados | ✅ R2 + dominio | Consumo sin backend | Diario |
| 5 | Garantizar trazabilidad | Snapshots crudos + SHA-256 | 100% de corridas auditables | ✅ R2 inmutable | Reprocesamiento | Continuo |
| 6 | Monitorear salud del pipeline | UptimeRobot + health.json | Alertas <5 min | ✅ Gratuito | Detección de fallos | Continuo |

### Métricas de Éxito del Proyecto

| Métrica | Meta | Frecuencia de medición |
|---------|------|------------------------|
| Tasa de éxito de corridas | ≥98% (≤7 fallos/mes) | Mensual |
| Tiempo promedio de ejecución | <3 minutos | Por corrida |
| Cobertura de validación | 100% de vehículos pasan por R01-R14 | Por corrida |
| Disponibilidad de JSON públicos | ≥99.5% | Mensual |
| Tiempo de detección de fallo | <5 minutos | Por incidente |
| Crecimiento del histórico | +1 día de datos por día exitoso | Diario |

---

## 4. ALCANCE DEL PROYECTO

### 4.1 INCLUYE (MVP - Fase 1-5)

#### Fuentes de Datos
- ✅ `GET /api/v1/landing/catalog` - Catálogo completo (~3.650 vehículos)
- ✅ `GET /api/v1/landing/sale-prices` - Precios de cierre reales (~470 ventas)
- ❌ NO incluye: `/referrals/cars`, `/referrals/ticker`, fichas individuales (futuro)

#### Validación de Calidad (v1)
- ✅ 14 reglas R01-R14 con dos niveles (ERROR / ADVERTENCIA)
- ✅ Conteo binario: sin errores vs con errores
- ✅ Desglose por regla con ejemplos (hasta 3 slugs)
- ✅ Versionado de reglas (rules_v2) para comparabilidad histórica
- ✅ Reprocesamiento desde crudos si las reglas cambian

#### Métricas Calculadas
- ✅ Total de vehículos activos
- ✅ Vehículos sin errores / con errores / con advertencias
- ✅ Mediana de precio pedido (solo $1.000-$500.000, excluye alquileres)
- ✅ Mediana de precio de cierre real (testigo externo)
- ✅ Nuevos vs desaparecidos (vendidos confirmados vs retirados)
- ✅ Cambios de precio (bajadas / subidas)
- ✅ Desglose por modelo vigilado: 9 modelos seleccionados (Toyota Corolla, Toyota 4Runner, Toyota Fortuner, Toyota Land Cruiser, Toyota Corolla Cross, Toyota Hilux, Chevrolet Aveo, Ford Explorer y Chevrolet Optra en `src/config.py`, D-058)

#### Almacenamiento
- ✅ Cloudflare R2 - Bucket privado `conduce-raw` (snapshots crudos inmutables)
- ✅ Cloudflare R2 - Bucket público `conduce-publico` (JSON para web)
- ✅ Cloudflare D1 - Base de datos analítica (6 tablas + 1 opcional)
- ✅ Carpeta local `data/` para snapshots de prueba durante desarrollo

#### Publicación
- ✅ `latest.json` - Reporte completo del último día exitoso
- ✅ `history.json` - Serie histórica compacta (1 fila por día exitoso)
- ✅ `health.json` - Estado del pipeline para monitoreo
- ✅ Dominio: `https://datosve.maryendigital.com/publico/`
- ✅ CORS configurado con `maryendigital.com`, `www.maryendigital.com` y `https://datos.maryendigital.com` (aplicado el 2026-12-16; solo `GET`/`HEAD`, ver `docs/WEB.md`)

#### Automatización
- ✅ GitHub Actions - Cron configurado `30 6 * * *` (06:30 UTC = 02:30 VET); su disparo a la hora aún no está observado (ver `docs/ESTADO.md` §5)
- ✅ Workflow manual (workflow_dispatch) para re-ejecuciones
- ✅ Idempotencia: re-ejecutar el mismo día reemplaza, nunca duplica
- ✅ Secrets: R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, CF_ACCOUNT_ID, CF_API_TOKEN, CF_D1_DATABASE_ID

#### Monitoreo
- ✅ UptimeRobot - Monitor keyword cada 5 minutos sobre health.json
- ✅ Alerta cuando aparece "fallo" en health.json
- ✅ GitHub Actions - Notificaciones por email en fallos
- ✅ Riesgo residual documentado: cron caído silencioso (mitigación futura)

#### Web (`datos.maryendigital.com`, ver `docs/WEB.md`)
- ✅ **Hecho (D-051, D-054):** la web vive en `datos.maryendigital.com`, en el repo `mcoderv/CARRO_DATA_WEB_VE`; consume `latest.json` y avisa si el reporte tiene más de 48 h.
- ✅ **Decidido:** español (MVP). El bilingüe ES/EN no está decidido en D-051.
- ✅ **Hecho 2026-12-16:** web activa en `https://datos.maryendigital.com/` con el Worker `carro-data-web-ve` y CORS aplicado.
- ⬜ **Pendiente:** gráficas de tendencias desde `history.json` (futuro; no forman parte del criterio de cierre de la pieza 16).

### 4.2 NO INCLUYE (Por ahora - Roadmap futuro)

#### Fuentes de Datos Adicionales
- ❌ `/referrals/cars` - Vehículos con recompensa (bounty)
- ❌ `/referrals/ticker` - Directorio de vendedores
- ❌ `/landing/listing/{slug}` - Fichas individuales (km, specs, valuación)
- ❌ Otros portales automotrices venezolanos (comparativa)

#### Métricas Avanzadas
- ❌ Días promedio en mercado por modelo
- ❌ Tasa de venta real (vendidos / publicados)
- ❌ Markup: precio pedido vs precio de cierre
- ❌ Análisis por ciudad o región
- ❌ Análisis por tipo de vendedor (agencia vs particular)
- ❌ Detección de duplicados "gemelos" (misma marca/modelo/año/precio/ciudad)

#### Validación de Calidad Adicional
- ❌ Reglas para el feed de ventas (sale-prices tiene anomalías: Lancer $70, Tucson 1.4M km)
- ❌ Validación de imágenes (descarga y verificación de URL)
- ❌ Detección de precios manipulados o inconsistentes con el mercado

#### Web Avanzada
- ❌ Dashboard interactivo con filtros
- ❌ Comparativas entre modelos
- ❌ Alertas personalizadas (email cuando un modelo baja de precio)
- ❌ API pública para terceros
- ❌ Versión en inglés

#### Monetización
- ❌ Contenido premium (reportes semanales/mensuales)
- ❌ Publicidad de agencias o servicios automotrices
- ❌ Afiliados con ConduceApp u otros portales
- ❌ Consultoría de mercado basada en datos

---

## 5. ARQUITECTURA DE ALTO NIVEL

### Diagrama de Flujo de Datos

```text
┌─────────────────────────────────────────────────────────────────┐
│                    GITHUB ACTIONS (Cron 02:30 VET)               │
│                    reporte-diario.yml                            │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│              PIPELINE PYTHON (src/main.py)                       │
│                                                                  │
│  1. EXTRAER (src/extracto/)                                     │
│     ├── GET /api/v1/landing/catalog (~3.650 vehículos)          │
│     └── GET /api/v1/landing/sale-prices (~470 ventas)           │
│                                                                  │
│  2. VALIDAR (src/calidad/)                                      │
│     ├── Aplicar R01-R14 a cada vehículo                         │
│     └── Generar veredicto: ok / advertencia / error             │
│                                                                  │
│  3. CALCULAR (src/metricas/)                                    │
│     ├── Agregados diarios (total, mediana, conteos)             │
│     ├── Presencia (nuevos, desaparecidos, ventas confirmadas)   │
│     ├── Cambios de precio (bajadas, subidas)                    │
│     └── Desglose por modelo (Corolla, 4Runner)                  │
│                                                                  │
│  4. ALMACENAR (src/almacenamiento/)                             │
│     ├── R2 privado: snapshots crudos (inmutables)               │
│     └── D1: métricas + presencia + ventas + cambios de precio   │
│                                                                  │
│  5. PUBLICAR (src/publicacion/)                                 │
│     ├── latest.json (reporte del día)                           │
│     ├── history.json (serie histórica)                          │
│     └── health.json (estado del pipeline)                       │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│         CLOUDFLARE R2 (Bucket público conduce-publico)           │
│         https://datosve.maryendigital.com/publico/               │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│        CLOUDFLARE WORKER (datos.maryendigital.com)               │
│              Web estática consume JSON vía fetch()               │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│              UPTIMEROBOT (Monitor keyword cada 5 min)            │
│              Alerta si health.json contiene "fallo"              │
└─────────────────────────────────────────────────────────────────┘
```

### Stack Tecnológico Detallado

| Capa | Tecnología | Propósito | Límite Gratuito | Uso Estimado |
|------|-----------|-----------|-----------------|--------------|
| **Orquestación** | GitHub Actions | Cron diario + workflow manual | 2.000 min/mes (repo privado) | ~60 min/mes |
| **Extracción** | Python 3.12 + urllib | Cliente HTTP con rate-limit | N/A | 2 peticiones/día |
| **Almacenamiento Crudo** | Cloudflare R2 | Snapshots inmutables (Bronze) | 10 GB | <1 GB/año |
| **Base de Datos** | Cloudflare D1 | Métricas + presencia (Silver/Gold) | 500 MB/DB, 100k writes/día | ~3.700 writes/día |
| **Publicación** | Cloudflare R2 | JSON estáticos para web | 10 GB | <1 MB |
| **Web** | Cloudflare Worker (`carro-data-web-ve`) | Sitio estático `datos.maryendigital.com` (repo `mcoderv/CARRO_DATA_WEB_VE`, ver `docs/WEB.md`) | Ilimitado | N/A |
| **Monitoreo** | UptimeRobot | Alertas de fallo | 50 monitores, 5 min | 1 monitor |
| **Dominio** | Cloudflare DNS | datosve.maryendigital.com | Gratuito | N/A |

### Modelo de Datos (Cloudflare D1)

**7 tablas diseñadas:**

1. **corridas** - Auditoría e idempotencia (1 fila por ejecución)
2. **reporte_diario** - Métricas del día (1 fila por día exitoso)
3. **metricas_modelo** - Desglose por modelo vigilado (Corolla, 4Runner)
4. **reglas_diarias** - Conteo por regla R01-R14 con ejemplos
5. **vehiculos_vistos** - Índice de presencia (1 fila por vehículo visto alguna vez)
6. **ventas_reales** - Archivo acumulativo de precios de cierre (slug como PK)
7. **cambios_precio** (OPCIONAL) - Eventos de bajadas/subidas de precio

**Crecimiento estimado:** ~50 MB/año → 10 años dentro del límite gratuito de 500 MB por base de datos.

---

## 6. METODOLOGÍA DE TRABAJO

### 6.1 Roles y Responsabilidades

| Rol | Responsable | Funciones |
|-----|-------------|-----------|
| **Administrador del Proyecto** | Usuario (Maryen Digital) | - Toma decisiones estratégicas y de alcance<br>- Administra quién escribe el código (Qwen3.8 u otra IA)<br>- Aprueba contratos y reglas antes de implementación<br>- Gestiona credenciales y secrets (nunca en el chat)<br>- Decide cuándo pasar a producción |
| **Ingeniero de Datos / Auditor** | Qwen3.8 | - Diseña arquitectura, contratos y reglas<br>- Revisa archivos y desarrollo del proyecto<br>- Propone mejores prácticas de ingeniería de datos<br>- Documenta decisiones técnicas con justificación<br>- Valida que el código cumple el diseño aprobado<br>- NO escribe código sin autorización explícita "haz código" |
| **Desarrollador** | Qwen3.8 u otra IA (según decisión del usuario) | - Implementa código según diseño aprobado<br>- Escribe pruebas unitarias y de integración<br>- Sigue el contrato de datos v1 y reglas v1<br>- Documenta el código con comentarios claros |

### 6.2 Flujo de Decisiones

```text
1. Usuario plantea necesidad o problema
   ↓
2. Qwen3.8 analiza y propone opciones técnicas (sin código)
   ↓
3. Usuario aprueba, ajusta o rechaza la propuesta
   ↓
4. Qwen3.8 documenta la decisión en docs/DECISIONES.md
   ↓
5. Si requiere código: usuario dice "haz código"
   ↓
6. Qwen3.8 u otra IA implementa según diseño aprobado
   ↓
7. Qwen3.8 audita el código contra el diseño
   ↓
8. Usuario prueba localmente (data/ snapshots)
   ↓
9. Usuario aprueba y hace commit a GitHub
   ↓
10. Despliegue a producción (GitHub Actions)
```

### 6.3 Principios de Ingeniería de Datos

Todos los diseños y implementaciones deben cumplir:

1. **Idempotencia:** Re-ejecutar el mismo día reemplaza el reporte, nunca duplica
2. **Trazabilidad:** Cada snapshot crudo tiene SHA-256 y metadata de captura
3. **Evolución Aditiva:** El contrato de datos v1 solo añade campos, nunca renombra ni elimina
4. **Separación de Capas:** Bronze (crudos) → Silver (validados) → Gold (métricas)
5. **Inmutabilidad:** Los crudos en R2 nunca se modifican; si cambian las reglas, se reprocesa
6. **Honestidad de Datos:** Los días fallidos no generan reporte; el hueco es visible
7. **Versionado:** Reglas de calidad y contrato de datos tienen versión explícita
8. **Reprocesamiento:** Cualquier métrica histórica puede recalcularse desde los crudos

### 6.4 Versionado de Contratos y Reglas

| Artefacto | Versión Actual | Estrategia de Cambio | Reprocesamiento |
|-----------|----------------|----------------------|-----------------|
| **Contrato de Datos** | v1 | Aditivo: añadir campos sí, renombrar/eliminar no | N/A (no afecta histórico) |
| **Reglas de Calidad** | `rules_v2` (R01-R14) | Nueva versión (`rules_v3`) si cambian umbrales o lógica | ✅ Desde crudos en R2 |
| **Esquema D1** | v1 | Migraciones SQL versionadas | ✅ Desde crudos en R2 |
| **Workflow Actions** | v1 | Cambios en YAML con prueba manual primero | N/A |

**Proceso para cambiar reglas de calidad:**
1. Proponer cambio con justificación (ej: ajustar umbral R10)
2. Documentar en DECISIONES.md con fecha y motivo
3. Incrementar versión: rules_v2 → rules_v3
4. Implementar cambio en código
5. Opcional: reprocesar histórico desde R2 con nueva versión
6. Publicar con nueva versión; la web muestra ambas si es necesario

---

## 7. ROADMAP DE FASES

### FASE 1: Documentación y Estructura ✅ (Cerrada y verificada)
**Objetivo:** Establecer la memoria técnica del proyecto y la estructura de carpetas.

**Entregables:**
- ✅ Estructura de carpetas creada (docs/, src/, tests/, data/, scripts/, .github/)
- ✅ README.md (punto de entrada del proyecto)
- ✅ docs/PLAN.md (este documento)
- ✅ docs/DECISIONES.md (log de decisiones técnicas)
- ✅ docs/ARQUITECTURA.md (diagrama detallado y flujo de datos)
- ✅ docs/CONTRATO-DATOS.md (especificación v1 de latest/history/health.json)
- ✅ docs/REGLAS-CALIDAD.md (catálogo R01-R14 con ejemplos reales)
- ✅ .gitignore (excluir .venv, data/, secrets)

**Criterio de éxito:** Todos los documentos aprobados por el usuario y estructura de carpetas validada.

**Estado actual:** Cerrada y verificada por `scripts/verificar_coherencia.py` (56 comprobaciones).

---

### FASE 2: Implementación del Pipeline Python ⏳ (Pendiente)
**Objetivo:** Construir los módulos del pipeline según el diseño aprobado.

**Entregables:**
- ✅ src/config.py - Constantes: endpoints, umbrales, modelos vigilados, timezone (+ `src/entorno.py`, D-034)
- ✅ src/utilidades.py - Funciones puras compartidas
- ✅ src/extracto/cliente_api.py - Cliente HTTP con rate-limit y reintentos
- ✅ src/extracto/fuentes.py - Funciones catalogo() y ventas()
- ✅ src/calidad/reglas.py - R01-R14 como funciones puras
- ✅ src/calidad/evaluador.py - Aplica reglas y genera veredicto por vehículo
- ✅ src/metricas/diarias.py - Total, mediana, conteos binarios, base_mediana
- ✅ src/metricas/presencia.py - Nuevos, desaparecidos, ventas confirmadas
- ✅ src/metricas/cambios_precio.py - Bajadas y subidas de precio (hecho el 2026-12-10, D-020)
- ✅ src/almacenamiento/r2.py - Upload de crudos y JSON públicos (S3 API, sin boto3) — pieza 10
- ✅ src/almacenamiento/d1.py - Lectura/escritura en D1 (REST API con urllib, sin requests) — pieza 11
- ✅ src/publicacion/reporte.py - Arma los 3 JSON del contrato v1 (puro, sin red) — pieza 12
- ✅ src/main.py - Orquestador idempotente: 14 pasos, idempotente por fecha, publica los 3 JSON y escribe health.json siempre — pieza 13
- ✅ .github/workflows/reporte-diario.yml - Cron diario a las 02:30 VET + reejecucion manual (D-050) — pieza 15
- 🚧 tests/ - 295 tests en 14 ficheros, sin red y sin credenciales, dentro del gate

**Dependencias:**
- Fase 1 completada (documentación aprobada)
- Usuario dice "haz código"

**Criterio de éxito:**
- Pipeline ejecuta localmente sin errores
- Genera snapshots crudos en data/
- Genera latest.json, history.json, health.json válidos
- Todas las pruebas pasan
- Código auditado por Qwen3.8 contra el diseño

**Estimación:** 5-10 sesiones de trabajo (según complejidad y revisiones)

---

### FASE 3: Workflow de GitHub Actions ⏳ (Pendiente)
**Objetivo:** Automatizar la ejecución diaria del pipeline en la nube.

**Entregables:**
- ⏳ .github/workflows/reporte-diario.yml - Cron 02:30 VET + workflow_dispatch
- ⏳ Configuración de 5 secrets en GitHub:
  - R2_ACCESS_KEY_ID
  - R2_SECRET_ACCESS_KEY
  - CF_ACCOUNT_ID
  - CF_API_TOKEN
  - CF_D1_DATABASE_ID
- ⏳ Prueba manual del workflow (workflow_dispatch)
- ⏳ Validación de idempotencia (ejecutar 2 veces el mismo día)

**Dependencias:**
- Fase 2 completada (pipeline funcional localmente)
- Usuario crea buckets R2 y base de datos D1 en Cloudflare
- Usuario genera credenciales y las carga como secrets en GitHub

**Criterio de éxito:**
- Workflow ejecuta manualmente sin errores
- Genera reporte en D1 y publica JSON en R2
- Segunda ejecución del mismo día reemplaza (idempotencia)
- Notificación por email en caso de fallo

**Estimación:** 2-3 sesiones de trabajo

---

### FASE 4: Integración Web ✅ (Hecha 2026-12-16)
**Objetivo:** Conectar la web nueva (`datos.maryendigital.com`) con los JSON publicados. El detalle está en `docs/WEB.md`.

**Entregables:**
- ✅ Página estática en `public/index.html` con métricas del día
- ✅ Fetch de latest.json, history.json y health.json
- ✅ Formato de números con locale es-VE (separador de miles)
- ✅ Banner de "datos desactualizados" si fecha_reporte >48h
- ✅ Manejo de null en medianas (mostrar "—")
- ✅ Idioma español (MVP; el bilingüe ES/EN no está decidido en D-051)

**Dependencias:**
- ✅ Fase 3 completada (JSON publicados en producción)
- ✅ CORS del bucket ampliado con `https://datos.maryendigital.com` (aplicado el 2026-12-16, ver `docs/WEB.md`)

**Criterio de éxito:**
- `datos.maryendigital.com` muestra métricas del último día exitoso
- Números formateados correctamente
- Banner aparece si los datos tienen >48h
- No hay errores en la consola del navegador

**Estimación:** 1-2 sesiones de trabajo

---

### FASE 5: Monitoreo y Estabilización ⏳ (Pendiente)
**Objetivo:** Garantizar la operación confiable del pipeline en producción.

**Entregables:**
- ⏳ Configuración de UptimeRobot (monitor keyword sobre health.json)
- ⏳ Alerta por email cuando aparece "fallo"
- ⏳ Documentación de runbooks:
  - Qué hacer si el pipeline falla
  - Cómo reprocesar un día específico
  - Cómo actualizar reglas de calidad
  - Cómo añadir un nuevo modelo vigilado
- ⏳ Revisión de logs de GitHub Actions (primeros 7 días)
- ⏳ Validación de límites gratuitos (D1 writes, R2 storage, Actions minutes)

**Dependencias:**
- Fase 4 completada (web consumiendo JSON)
- Usuario configura UptimeRobot

**Criterio de éxito:**
- Pipeline opera 7 días consecutivos sin intervención manual
- Tasa de éxito ≥98%
- Alertas de UptimeRobot funcionan (prueba con fallo simulado)
- Runbooks documentados y aprobados

**Estimación:** 1 semana de observación + 1 sesión de ajustes

---

### FASE 6: Análisis y Contenido ⏳ (Futuro - Post-MVP)
**Objetivo:** Generar valor a partir del histórico acumulado.

**Entregables potenciales:**
- ⏳ Reporte semanal automatizado (tendencias de precios, modelos más vendidos)
- ⏳ Gráficas interactivas en la web (history.json)
- ⏳ Comparativa Corolla vs 4Runner (evolución de precios, días en mercado)
- ⏳ Detección de anomalías (precios fuera de rango, fichas con muchos errores)
- ⏳ Contenido para redes sociales basado en datos
- ⏳ Análisis de markup: precio pedido vs precio de cierre real

**Dependencias:**
- Fase 5 completada (pipeline estable)
- ≥30 días de histórico acumulado
- Decisión estratégica del usuario sobre monetización

**Criterio de éxito:** TBD (se definirá cuando se alcance esta fase)

**Estimación:** TBD

---

## 8. CRITERIOS DE ÉXITO POR FASE

| Fase | Criterio de Éxito | Validación |
|------|-------------------|------------|
| **1. Documentación** | Todos los docs aprobados y estructura validada | Usuario revisa y aprueba cada archivo |
| **2. Pipeline** | Ejecuta localmente, genera JSON válidos, pruebas pasan | `python -m src.main` sin errores + `python scripts\verificar_todo.py` |
| **3. Workflow** | Ejecuta en GitHub Actions, idempotencia confirmada | workflow_dispatch manual ×2 el mismo día |
| **4. Web** | `datos.maryendigital.com` muestra métricas del día | Navegador + inspección de consola |
| **5. Estabilización** | 7 días sin intervención, tasa de éxito ≥98% | Logs de GitHub Actions + UptimeRobot |
| **6. Análisis** | TBD | TBD |

---

## 9. RIESGOS Y MITIGACIONES

### 9.1 Riesgos Técnicos

| # | Riesgo | Probabilidad | Impacto | Mitigación |
|---|--------|--------------|---------|------------|
| 1 | **API de ConduceApp cambia o desaparece** | Media | Alto | - Pipeline no depende de un solo endpoint<br>- Snapshots crudos permiten análisis histórico<br>- Documentar endpoints alternativos (referrals/cars) |
| 2 | **Rate limit de la API es más restrictivo de lo esperado** | Baja | Medio | - Cliente HTTP con rate-limit y reintentos<br>- Solo 2 peticiones/día (margen amplio)<br>- Backoff exponencial ante 429 |
| 3 | **Límites gratuitos de Cloudflare se exceden** | Muy baja | Medio | - Uso estimado muy por debajo del límite<br>- Monitoreo mensual de consumo<br>- Plan de migración a pago si es necesario |
| 4 | **GitHub Actions cron no se dispara (silencioso)** | Media | Alto | - UptimeRobot detecta health.json viejo<br>- Workflow manual (workflow_dispatch) como respaldo<br>- Futuro: heartbeat externo (dead man's switch) |
| 5 | **D1 no tiene driver nativo de Python** | N/A (hecho) | Bajo | - Usar API REST de D1 con `urllib` (D-047)<br>- Escrituras por lotes para eficiencia<br>- Documentar el approach en ARQUITECTURA.md |
| 6 | **R2 público expone todos los objetos del bucket** | N/A (hecho) | Medio | - Dos buckets separados: conduce-raw (privado) y conduce-publico (público)<br>- Solo latest/history/health.json en el público |
| 7 | **Credenciales se filtran en el código o el chat** | Baja | Crítico | - Secrets solo en GitHub, nunca en el repo<br>- Usuario gestiona credenciales directamente<br>- Qwen3.8 nunca pide secrets en el chat |

### 9.2 Riesgos de Datos

| # | Riesgo | Probabilidad | Impacto | Mitigación |
|---|--------|--------------|---------|------------|
| 8 | **Reglas de calidad cambian y el histórico no es comparable** | Media | Medio | - Versionado de reglas (rules_v1, rules_v2)<br>- Cada reporte guarda version_reglas<br>- Reprocesamiento desde crudos en R2 |
| 9 | **Días fallidos generan huecos en el histórico** | Media | Bajo | - Hueco visible y honesto (no se inventan datos)<br>- fecha_comparacion declara el "ayer" real usado<br>- UptimeRobot alerta para reprocesar manualmente |
| 10 | **El feed de ventas tiene anomalías (Lancer $70, Tucson 1.4M km)** | Alta (ya existe) | Bajo | - Archivar verbatim en capa Bronze<br>- Filtrar en análisis (capa Silver/Gold)<br>- Reglas de calidad para ventas en v2 |
| 11 | **Vehículos duplicados "gemelos" inflan el conteo** | Media | Bajo | - Regla R12 detecta gemelos (misma marca/modelo/año/precio/ciudad)<br>- Se marca como ADVERTENCIA, no ERROR<br>- Análisis futuro: deduplicación probabilística |

### 9.3 Riesgos Operativos

| # | Riesgo | Probabilidad | Impacto | Mitigación |
|---|--------|--------------|---------|------------|
| 12 | **Usuario no tiene tiempo para revisar y aprobar diseños** | Media | Medio | - Sesiones cortas y enfocadas<br>- Documentos claros y concisos<br>- Priorización de decisiones críticas |
| 13 | **Cambio de IA desarrolladora pierde contexto** | Media | Medio | - Documentación completa en docs/<br>- DECISIONES.md con justificación de cada elección<br>- Contrato de datos y reglas versionados |
| 14 | **Proyecto se abandona antes de completar MVP** | Media | Alto | - Fases pequeñas con entregables concretos<br>- Victorias tempranas (Fase 2: pipeline local funcional)<br>- Recordatorio de visión y objetivos |

---

## 10. GOBERNANZA Y TOMA DE DECISIONES

### 10.1 Proceso de Aprobación

| Tipo de Cambio | Quién Propone | Quién Aprueba | Documentación |
|----------------|---------------|---------------|---------------|
| **Alcance del proyecto** | Usuario | Usuario | PLAN.md |
| **Arquitectura y stack** | Qwen3.8 | Usuario | ARQUITECTURA.md + DECISIONES.md |
| **Contrato de datos** | Qwen3.8 | Usuario | CONTRATO-DATOS.md + DECISIONES.md |
| **Reglas de calidad** | Qwen3.8 | Usuario | REGLAS-CALIDAD.md + DECISIONES.md |
| **Implementación de código** | Qwen3.8 u otra IA | Usuario (prueba local) | Código + tests |
| **Despliegue a producción** | Usuario | Usuario | GitHub Actions |
| **Cambios en producción** | Usuario | Usuario | DECISIONES.md |

### 10.2 Registro de Decisiones

Todas las decisiones técnicas se documentan en `docs/DECISIONES.md` con:
- Fecha de la decisión
- Contexto y problema
- Opciones consideradas
- Decisión tomada
- Justificación
- Consecuencias e implicaciones
- Versión afectada (contrato, reglas, esquema)

**Ejemplo de entrada en DECISIONES.md:**

```markdown
## D-001: Usar dos buckets R2 separados (privado y público)
**Fecha:** 2026-12-01  
**Contexto:** R2 no tiene permisos por objeto; un bucket público expone todo su contenido.  
**Opciones:**  
1. Un solo bucket con todos los archivos (crudos + JSON públicos)  
2. Dos buckets: conduce-raw (privado) y conduce-publico (público)  
**Decisión:** Opción 2  
**Justificación:** Los snapshots crudos no deben ser públicos. La separación garantiza seguridad sin complejidad adicional.  
**Consecuencias:** Necesario crear dos buckets en Cloudflare. El workflow escribe en ambos.  
**Versión afectada:** ARQUITECTURA.md v1  
```

### 10.3 Revisión y Auditoría

**Qwen3.8 como auditor revisa:**
- ✅ Que el código cumple el diseño aprobado
- ✅ Que el contrato de datos v1 se respeta (evolución aditiva)
- ✅ Que las reglas de calidad v1 se implementan correctamente
- ✅ Que la idempotencia está garantizada
- ✅ Que la trazabilidad (SHA-256, metadata) está presente
- ✅ Que los límites gratuitos no se excederán
- ✅ Que las mejores prácticas de ingeniería de datos se siguen

**Frecuencia de auditoría:**
- Antes de cada commit a GitHub
- Después de cada cambio en el contrato o reglas
- Mensualmente: revisión de límites y métricas de éxito

---

## 11. MANTENIMIENTO Y EVOLUCIÓN

### 11.1 Mantenimiento Rutinario

| Tarea | Frecuencia | Responsable |
|-------|------------|-------------|
| Revisar logs de GitHub Actions | Semanal | Usuario |
| Verificar tasa de éxito de corridas | Mensual | Usuario + Qwen3.8 |
| Monitorear consumo de límites gratuitos | Mensual | Usuario |
| Actualizar dependencias de Python | Trimestral | Qwen3.8 u otra IA |
| Revisar y actualizar reglas de calidad | Semestral | Qwen3.8 + Usuario |
| Backup de la base de datos D1 | Mensual | Usuario (export SQL) |

### 11.2 Evolución del Proyecto

**Principios de evolución:**
1. **Aditivo:** Nuevas funcionalidades no rompen lo existente
2. **Versionado:** Contratos y reglas tienen versión explícita
3. **Reprocesable:** El histórico puede recalcularse desde los crudos
4. **Modular:** Cada módulo tiene una responsabilidad clara y puede reemplazarse
5. **Documentado:** Todo cambio se registra en DECISIONES.md

**Roadmap de evolución (post-MVP):**
- Añadir fuentes de datos: `/referrals/cars`, fichas individuales
- Añadir métricas: días en mercado, tasa de venta, markup
- Añadir modelos vigilados: configuración dinámica en config.py
- Añadir validación: reglas para el feed de ventas, validación de imágenes
- Añadir web: dashboard interactivo, comparativas, alertas personalizadas
- Añadir monetización: reportes premium, publicidad, afiliados

### 11.3 Plan de Contingencia

**Escenario 1: API de ConduceApp cambia o desaparece**
- Impacto: Pipeline deja de funcionar
- Acción: 
  1. Revisar si hay endpoints alternativos (referrals/cars, ticker)
  2. Evaluar otros portales automotrices venezolanos
  3. Decidir si pivotar o pausar el proyecto
- Tiempo de respuesta: 1-2 semanas

**Escenario 2: Límites gratuitos se exceden**
- Impacto: Pipeline falla o se degrada
- Acción:
  1. Identificar qué límite se excedió (D1 writes, R2 storage, Actions minutes)
  2. Optimizar (batch writes, compresión, menos corridas)
  3. Si no es suficiente: migrar a plan de pago (~$5-10/mes)
- Tiempo de respuesta: 1-3 días

**Escenario 3: Fallo crítico en producción (datos corruptos)**
- Impacto: Web muestra datos incorrectos
- Acción:
  1. Identificar la corrida afectada (fecha_reporte)
  2. Reprocesar desde el snapshot crudo en R2
  3. Publicar JSON corregido
  4. Documentar la causa raíz en DECISIONES.md
- Tiempo de respuesta: 1-2 horas

---

## 12. REFERENCIAS

### Documentación del Proyecto
- README.md - Punto de entrada del proyecto
- docs/DECISIONES.md - Log de decisiones técnicas
- docs/ARQUITECTURA.md - Diagrama detallado y flujo de datos
- docs/CONTRATO-DATOS.md - Especificación v1 de latest/history/health.json
- docs/REGLAS-CALIDAD.md - Catálogo R01-R14 con ejemplos reales

### APIs y Servicios
- ConduceApp API: `https://conduceapp.com/api/v1/`
  - `/landing/catalog` - Catálogo completo
  - `/landing/sale-prices` - Precios de cierre reales
  - `/landing/listing/{slug}` - Ficha individual (futuro)
  - `/referrals/cars` - Vehículos con recompensa (futuro)
  - `/referrals/ticker` - Directorio de vendedores (futuro)
- Cloudflare R2: https://developers.cloudflare.com/r2/
- Cloudflare D1: https://developers.cloudflare.com/d1/
- GitHub Actions: https://docs.github.com/en/actions
- UptimeRobot: https://uptimerobot.com/

### Límites Gratuitos Verificados (2026-12-01)
- **Cloudflare D1:** 5 GB totales, 500 MB por DB, 100k writes/día, 5M reads/día
- **Cloudflare R2:** 10 GB storage, 1M escrituras/mes, 10M lecturas/mes, egress gratis
- **GitHub Actions:** 2.000 min/mes (repo privado), ilimitado (repo público)
- **UptimeRobot:** 50 monitores, intervalo 5 min, monitores HTTP/keyword/ping/port

### Herramientas de Desarrollo
- Python 3.12 (entorno virtual .venv)
- VS Code (editor)
- CMD (terminal de Windows)
- Git + GitHub (control de versiones)

---

## 13. GLOSARIO

| Término | Definición |
|---------|------------|
| **Bronze / Silver / Gold** | Modelo de capas de datos: crudo / validado / métricas |
| **Idempotencia** | Re-ejecutar una operación múltiples veces produce el mismo resultado |
| **Snapshot crudo** | Copia inmutable de la respuesta de la API en un momento dado |
| **Testigo externo** | Fuente de datos independiente para validar métricas (sale-prices) |
| **Contrato de datos** | Especificación de los campos y tipos de los JSON publicados |
| **Reglas de calidad** | Validaciones aplicadas a cada vehículo (R01-R14) |
| **ERROR** | Dato imposible o corrupto (cuenta como "ficha con error") |
| **ADVERTENCIA** | Dato faltante o sospechoso (no cuenta como error) |
| **Presencia** | Índice de vehículos vistos alguna vez (first_seen, last_seen) |
| **Reprocesamiento** | Recalcular métricas históricas desde los snapshots crudos |
| **Evolución aditiva** | Añadir campos nuevos sin renombrar ni eliminar existentes |
| **SHA-256** | Hash criptográfico para garantizar integridad de archivos |
| **Rate limit** | Límite de peticiones por ventana de tiempo impuesto por la API |
| **Workflow** | Automatización en GitHub Actions (YAML) |
| **Secret** | Credencial sensible almacenada de forma segura en GitHub |
| **CORS** | Cross-Origin Resource Sharing: control de acceso desde el navegador |
| **VET** | Venezuela Time (UTC-4) |
| **UTC** | Coordinated Universal Time (hora de referencia mundial) |

---

## 14. CONTROL DE VERSIONES DEL PLAN

| Versión | Fecha | Cambio | Autor |
|---------|-------|--------|-------|
| 1.0 | 2026-12-01 | Creación inicial del plan | Qwen3.8 |

---

**Fin del documento PLAN.md**  
**Próximo paso:** las 16 piezas están cerradas y la web está activa en `https://datos.maryendigital.com/` (pieza 16, 2026-12-16). D-055 (reproceso con `python -m src.reproceso`, ejecutado sobre 2026-12-11 a 2026-12-15) está ejecutada y aceptada: la serie de 6 días cuadra y no tiene cifras viejas; P-002 es riesgo aceptado y P-001/P-005 quedan aparcadas. El detalle está en `docs/WEB.md` y el estado completo en `docs/PENDIENTE.md`.
