---
name: skill-cloudflare
description: >-
  Procedimiento paso a paso para montar y verificar la infraestructura Cloudflare de un pipeline
  de datos: buckets R2 (crudo privado + publicado), CORS, base D1, credenciales (API token de
  cuenta frente a token R2 estilo S3), secrets en GitHub Actions, dominio y Worker. Incluye las
  trampas realmente medidas (node: .env: not found, code 10042 / 10000 / 6111, formato de CORS,
  confirmacion con --force) y las reglas de aislamiento para no tocar los recursos de otros
  proyectos que comparten cuenta. Usalo cuando haya que crear buckets, bases, credenciales o
  publicar datos en Cloudflare, o cuando wrangler devuelva errores de autenticacion o de
  recursos.
---

# Infraestructura Cloudflare para un pipeline de datos

Guia para montar, desde cero y con el menor numero de rodeos, la parte de Cloudflare que necesita
un pipeline que extrae datos, los guarda, los publica y los sirve en una web.

La Montana esta medida: cada paso incluye el comando exacto, el resultado esperado y el sintoma
cuando algo falla.

---

## 1 · Que se monta y para que

Un pipeline de datos que publica en la nube necesita cuatro cosas:

1. **Guardar** lo crudo de cada extraccion (privado, nadie lo lee desde fuera).
2. **Publicar** los ficheros ya transformados (lo que consume la web).
3. **Guardar el historico** de forma consultable (una base de datos, no solo JSON).
4. **Ejecutarse solo** cada dia (credenciales en el CI, no en un PC).

Cloudflare da las cuatro con dos servicios: **R2** (object storage) y **D1** (SQLite serverless).
Opcionalmente **Workers** para servir la web.

---

## 2 · Antes de tocar nada: el mapa de la cuenta

Una persona puede tener **varias cuentas de Cloudflare**, y cada una puede tener recursos de
**varios proyectos**. Esto es el origen de la mitad de los errores de esta guia.

- `wrangler login` elige una cuenta por defecto. **Puede no ser la que tiene R2.**
- El ID que sale de `wrangler login` **no es fi** hasta que lo confirmes.
- La cuenta buena se identifica asi: panel -> selector de cuenta arriba a la izquierda, y
  `wrangler r2 bucket list` debe listar buckets. Si lista vacio en R2, esa cuenta **no tiene R2**.

**Regla**: antes de crear nada, mira que hay en la cuenta destino (`r2 bucket list`, `d1 list`)
para saber que recursos ajenos existen y no tocarlos.

---

## 3 · Doctrina de seguridad (esto es lo que mas caro sale)

1. **Los buckets de otros proyectos son intocables.** Nunca `bucket delete`, nunca `object
   delete --all`, nunca un script que liste y borre en lote.siempre con nombre explicito.
2. **Permisos acotados por bucket** para lo que mueve objetos. Nunca "All buckets", nunca permiso
   de administrador (puede borrar buckets ajenos).
3. **Los secretos no van al chat, ni al repo, ni a un commit.** Directo a los secrets del CI.
4. **Nada de `r2.dev`** en produccion: es la URL de desarrollo.
5. **Presupuesto cero por defecto.** Ver section 7.

---

## 4 · Las dos credenciales (no se sustituyen)

| Credencial | Que permite | Como se llama | Donde va |
|---|---|---|---|
| API token de cuenta (`cfut_`/`cfat_`) | **Administrar**: crear buckets, ejecutar SQL en D1, desplegar el Worker | `CF_API_TOKEN` | secret del CI |
| API token de R2 (estilo S3) | **Mover objetos**: subir y bajar ficheros | `R2_ACCESS_KEY_ID` + `R2_SECRET_ACCESS_KEY` | secret del CI |

La primera no da acceso a objetos. La segunda no da acceso a la administracion. Se usan juntas.

**Precedencia de autenticacion en wrangler**:
`CLOUDFLARE_API_TOKEN` > API key/email > sesion OAuth de `wrangler login`.

---

## 5 · Los 11 pasos

### 0 · Preparacion

    node --version
    npm install -g wrangler
    wrangler --version

### 1 · Sesion OAuth (solo para explorar)

    wrangler login

Anota la cuenta que elige. **No confies en ella**: el paso 2 lo sustituye.

### 2 · API token de cuenta (dashboard)

Ruta: *Perfil -> API Tokens -> Create Custom Token -> Start from scratch*.

- **Account Policy** (no Zone Policy, no User Policy): R2 y D1 son recursos de cuenta.
- Permisos, exactamente 4 filas:
  - `Account | Workers R2 Storage | Edit`
  - `Account | D1 | Edit`
  - `Account | Workers Scripts | Edit`
  - `Account | Account Settings | Read`
- **Account Resources**: *Include* -> **una cuenta especifica** (la buena).
- **Client IP Filtering**: vacio. Las maquinas de CI tienen IP dinamica.
- **TTL**: *No expiration*. Un token que caduca rompe el pipeline en silencio.
- Nombre: el del proyecto, p. ej. `<proyecto>-infra`.

> En el resumen, `Edit` ya implica `Leer`: veras las dos lineas por grupo. No es un error.
> El aviso "Are you missing the User->User Details->Read permission?" es cosmetico (solo afecta a
> que wrangler muestre el email).

### 3 · `.env` local (raiz del repo)

Debe existir `.env` **exactamente** asi, en la raiz del repo, y estar en `.gitignore`:

    CLOUDFLARE_API_TOKEN=cfut_...
    CLOUDFLARE_ACCOUNT_ID=<account id de la cuenta buena>

Crearlo en una sola linea desde CMD (evita el Bloc de notas, que anade `.txt`):

    (echo CLOUDFLARE_API_TOKEN=cfut_...& echo CLOUDFLARE_ACCOUNT_ID=<ACCOUNT_ID>) > .env

Corregir solo el Account ID sin reescribir el token:

    (findstr /b /c:"CLOUDFLARE_API_TOKEN" .env & echo CLOUDFLARE_ACCOUNT_ID=<ACCOUNT_ID>) > .env.tmp && move /y .env.tmp .env

### 4 · Primera prueba

    wrangler r2 bucket list --env-file .env

Debe listar los buckets de la cuenta. Si no lista nada y da `code: 10042`, la cuenta no tiene R2:
el token se creo contra la cuenta equivocada.

### 5 · Buckets (dos, con un proposito claro)

    wrangler r2 bucket create <proyecto>-raw --env-file .env
    wrangler r2 bucket create <proyecto>-publico --env-file .env
    wrangler r2 bucket list --env-file .env

- `<proyecto>-raw`: **privado**, sin acceso publico. El crudo de cada dia.
- `<proyecto>-publico`: lo que lee la web. Sin `r2.dev`; el acceso publico se monta despues.

Opciones utiles: `--location wnam|weur|apac|eeur|oc` (hint de ubicacion, **solo se aplica la primera
vez que se crea ese nombre**) y `--storage-class`.

### 6 · CORS del bucket publicado

**Solo si el navegador pide los ficheros directamente al bucket.** Si la web los sirve desde un
Worker, el CORS no hace falta.

El formato que espera wrangler es el de la **API de Workers** (no el de la API S3):

```json
{
  "rules": [
    {
      "allowed": {
        "origins": ["https://<tu-dominio>", "https://www.<tu-dominio>"],
        "methods": ["GET", "HEAD"]
      }
    }
  ]
}
```

Generarlo sin errores de formato (Python del venv):

    python -c "import json,pathlib; pathlib.Path('cors.json').write_text(json.dumps({'rules':[{'allowed':{'origins':['https://<tu-dominio>'],'methods':['GET','HEAD']}}]}, indent=2), encoding='utf-8')"

Aplicar y verificar:

    wrangler r2 bucket cors set <proyecto>-publico --file cors.json --env-file .env --force
    wrangler r2 bucket cors list <proyecto>-publico --env-file .env

Solo `GET` y `HEAD`: la web nunca escribe en el bucket.

### 7 · Base de datos

    wrangler d1 list --env-file .env
    wrangler d1 create <proyecto> --env-file .env

El comando imprime el `database_id` (UUID): ese es el valor del secret `CF_D1_DATABASE_ID`.
La base se crea en una region (ENAM/EU/US) que no se elige: es de Cloudflare.

### 8 · Verificacion

    wrangler r2 bucket list --env-file .env
    wrangler r2 bucket cors list <proyecto>-publico --env-file .env
    wrangler d1 list --env-file .env

### 9 · Credenciales R2 (dashboard)

Ruta: panel -> **R2 -> Overview -> Account Details -> "Gestionar tokens de la API"** ->
**Create Account API token**.

- Permiso: **"Lectura y escritura de objetos"** (Object Read and Write).
  **No** el de administrador: ese permite crear y **eliminar buckets**.
- Alcance: **"Se aplica solo a buckets especificos"** -> marca solo los tuyos.
- TTL: **forever**.
- Filtro de IP: **vacio**.

Da **Access Key ID** y **Secret Access Key** (el secret, una sola vez). Copialos directo a los
secrets del CI. Si se pierden: *Manage R2 API Tokens -> Manage -> Roll*.

Endpoint S3 (derivado del Account ID):

    https://<ACCOUNT_ID>.r2.cloudflarestorage.com

### 10 · Secrets en GitHub (Actions)

Repo -> *Settings -> Secrets and variables -> Actions -> New repository secret*.

| Nombre | Valor |
|---|---|
| `CF_ACCOUNT_ID` | Account ID de la cuenta buena |
| `CF_API_TOKEN` | token del paso 2 |
| `CF_D1_DATABASE_ID` | UUID del paso 7 |
| `R2_ACCESS_KEY_ID` | Access Key ID del paso 9 |
| `R2_SECRET_ACCESS_KEY` | Secret Access Key del paso 9 |

Si tienes `gh` instalado, `gh secret set <NOMBRE>` pregunta el valor sin mostrarlo.

### 11 · Dominio y Worker

- Custom domain del bucket: `wrangler r2 bucket domain get <BUCKET> --domain <DOMINIO>`.
- Ruta en un Worker: el Worker hace `fetch()` al bucket desde el servidor (entonces el CORS es
  opcional) y sirve el JSON con su propio origen.
- **Comprueba en que cuenta esta el Worker y la zona** antes de tocar nada:
  `wrangler deployments list --name <worker> --env-file .env`. Si no lo encuentra, esta en otra
  cuenta y habra que moverlo o desplegar uno nuevo apuntando al dominio desde la zona.

---

## 6 · Trampas medidas (sintoma -> causa -> arreglo)

| Sintoma | Causa | Arreglo |
|---|---|---|
| `node: .env: not found` (exit code 9) | Lo dice **NODE**, no wrangler: su cargador de `--env-file` no encuentra el archivo | `dir /a /b` + `type .env`: nombre equivocado (`.env.txt`) o directorio equivocado |
| `code: 10042` "Please enable R2 through the Cloudflare Dashboard" | La cuenta no tiene R2 (o la sesion OAuth no lleva el scope de R2) | Crear el token contra la cuenta que si tiene R2 |
| `code: 10000` al pedir `/accounts/<otro_id>/r2/buckets` | El token no tiene esa cuenta | Cambiar `CLOUDFLARE_ACCOUNT_ID`; el bloque `resources` del payload JSON del token dice a que cuenta llega |
| `code: 6111` "Invalid format for Authorization header" | Token pegado enmascarado (`cfut_abc123...` con puntos) | Pegar el valor real. Sanity check del tamano: `for %A in (.env) do @echo %~zA` |
| CORS: "must contain a 'rules' array" | Se uso el formato de la API S3 (array con `AllowedOrigins`) | Usar el formato `{"rules":[{"allowed":{...}}]}` de la API de Workers |
| `Set cancelled.` | `r2 bucket cors set` pide confirmacion y el default es NO | `--force` (alias `--y`) o responder `y` |
| `Assertion failed: !(handle->flags & UV_HANDLE_CLOSING)` | Crash cosmetico de wrangler al cerrar en Windows, despues de un error | Ignorarlo; comprueba el resultado con el comando de listado |
| La sesion OAuth y el token apuntan a cuentas distintas | Dos identidades de Cloudflare en la misma maquina | Trabajar siempre con `--env-file .env`; `wrangler logout` cuando el token cubra todo |

---

## 7 · Presupuesto: por defecto se paga $0

Free tier de R2, mensual: **10 GB-mes** de almacenamiento, **1 millon** de operaciones de Clase A
(escrituras), **10 millones** de Clase B (lecturas) y **egress gratis**.

Un pipeline diario de volumen normal esta muy por debajo: ~30 escrituras al mes contra un millon.
Lo unico que puede descontrolar el consumo es **guardar el crudo sin retencion**. Politica
recomendada: **crudo con gzip y retencion de ~90 dias**, **publicado integro e indefinido** (es el
producto). Si algun dia se pasa de 10 GB, lo antiguo se mueve a **Infrequent Access** ($0,01/GB-mes,
la mitad) — ojo: el free tier **no** aplica a Infrequent Access.

Aviso de precios: el almacenamiento Standard sube de $0,015 a $0,0185 por GB-mes en 2027 para
suscripciones nuevas (desde 1-ene-2027) y existentes (desde 15-mar-2027). No afecta al free tier.
El egress sigue gratis, que es lo que hace viable servir la web desde R2.

---

## 8 · Decisiones de diseno (y por que)

- **Dos buckets, no uno.** El crudo no se expone. Si cohabitan, cualquier politica de acceso
  aplicada al publico se lleva por delante la privacy del crudo.
- **CORS solo GET/HEAD.** La web lee; no escribe.
- **gzip en el crudo, retencion corta.** El historico publicado es el producto; el crudo es
  materia prima regenerable.
- **Un secret por concepto, no un mega-token.** `CF_API_TOKEN` administra, las claves R2 mueven.
- **Todo con nombre explicito en los comandos.** Nunca "operar sobre todos los buckets".

---

## 9 · Checklist final

    wrangler r2 bucket list --env-file .env
    wrangler r2 bucket cors list <proyecto>-publico --env-file .env
    wrangler d1 list --env-file .env

En GitHub: 5 secrets creados y con nombre exacto.
En el codigo: el pipeline lee los 5 nombres de entorno y el endpoint S3.
Prueba real: subir un objeto de prueba y descargarlo con las claves R2, y comprobar que la web lo
sirve. Sin prueba real, la infraestructura no esta verificada.

---

## 10 · Referencia de valores (esta cuenta concreta)

Estos valores son de la cuenta donde se valido esta guia. **Cambialos al reutilizarla.**

    Account ID (cuenta con R2)     6fd99b0d3e543957292d87d199d7453f
    Buckets                        conduce-raw (privado), conduce-publico
    Base D1                        carro-data-ve
    D1 database_id                 c22f52c7-a092-4cb9-b07a-3a4037c854d0
    Endpoint S3                    https://6fd99b0d3e543957292d87d199d7453f.r2.cloudflarestorage.com
    Origenes CORS                  https://maryendigital.com, https://www.maryendigital.com

La cuenta `3506909ba296f2783216d35b8b7022fa` (la que elige `wrangler login`) **no tiene R2**:
es la causa del `code: 10042`.
