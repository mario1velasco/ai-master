# Ejercicio 0: Desplegar el entorno de n8n y crear un primer workflow

## Contexto

En este ejercicio desplegarás en Docker un entorno de automatización completo y construirás sobre él un primer workflow sencillo. El entorno está formado por cuatro servicios:

- **EBIS Facturas API**: una API REST que simula el sistema de gestión de facturas de una empresa, como el que ofrecería un ERP del tipo de Odoo o SAP. Permite registrar facturas, consultarlas y consultar el maestro de proveedores.
- **n8n**: la plataforma de workflows en la que construirás las automatizaciones.
- **Mailpit**: un servidor de correo de pruebas. Recibe los emails que envían los workflows y los muestra en una interfaz web, sin entregarlos a ningún destinatario real.
- **Postgres**: una base de datos relacional disponible para los workflows que necesiten guardar datos.

El workflow que construirás no utiliza ningún modelo de lenguaje: registra una factura en la API y envía un aviso por email. El objetivo es dominar el despliegue, las credenciales y la mecánica básica del editor.

## Objetivos

Al terminar el ejercicio serás capaz de:

- Construir la imagen Docker de una API y levantar un entorno de varios servicios con Docker Compose.
- Comprobar que cada servicio responde y consultar la documentación interactiva de la API.
- Crear la cuenta de propietario de una instancia autoalojada de n8n.
- Crear credenciales en n8n y entender por qué se usan los nombres de servicio de Docker y no localhost.
- Construir y ejecutar un workflow con un disparador manual, un nodo Edit Fields, un nodo HTTP Request y un nodo Send Email.
- Usar expresiones `{{ … }}` para pasar datos de un nodo al siguiente.

## Material inicial

El material del ejercicio contiene dos carpetas hermanas:

```
ebis-sesion-1/
├── ebis-facturas/          # API de facturas (FastAPI) y su Dockerfile
└── ebis-n8n/               # Entorno Docker de n8n
    ├── docker-compose.yml
    ├── init/               # SQL que crea la tabla de facturas en Postgres
    └── scripts/            # Scripts de apoyo (envío de facturas de prueba, reinicio)
```

Las dos carpetas deben permanecer al mismo nivel. No necesitas modificar el código de la API ni el `docker-compose.yml`.

## Preparación del entorno

Necesitas:

- Docker con el plugin Compose v2 (comando `docker compose`). En Windows, Docker Desktop con el backend de WSL 2; en macOS, Docker Desktop; en Linux, Docker Engine.
- Un navegador web.
- Los puertos 5678, 8025, 1025, 5432 y 8000 libres en tu equipo.

En Windows, ejecuta todos los comandos desde una terminal de WSL y trabaja con las carpetas dentro del sistema de archivos de Linux (por ejemplo, en tu carpeta personal de WSL).

## Parte 1: desplegar el entorno

### 1. Construir la imagen de la API

El servicio `api` del `docker-compose.yml` usa una imagen local llamada `ebis-facturas-api`. Docker no puede descargarla de ningún registro: hay que construirla antes a partir del Dockerfile de `ebis-facturas`.

```bash
cd ebis-sesion-1/ebis-facturas
docker build -t ebis-facturas-api .
```

La primera vez tarda uno o dos minutos, porque descarga la imagen base de Python e instala las dependencias. Solo tendrás que repetir este paso si cambias el código de la API.

### 2. Levantar los servicios

Desde la carpeta `ebis-n8n`, arranca los cuatro servicios en segundo plano:

```bash
cd ../ebis-n8n
docker compose up -d
```

Compose descarga las imágenes de n8n, Postgres y Mailpit, crea una red interna para los cuatro contenedores y los volúmenes donde se guardan los datos. Comprueba el estado:

```bash
docker compose ps
```

Los cuatro servicios (`n8n`, `postgres`, `mailpit` y `api`) deben aparecer con estado `running`. Si alguno no arranca, consulta sus mensajes con <!-- original: segundo_lector.txt -->docker compose logs <servicio>.<!-- /original -->

### 3. Comprobar cada servicio

Abre en el navegador las direcciones de la tabla:

| Servicio | Dirección | Qué deberías ver |
|---|---|---|
| n8n | http://localhost:5678 | La pantalla de creación de la cuenta de propietario |
| Mailpit | http://localhost:8025 | La bandeja de entrada de pruebas, vacía |
| EBIS Facturas API | http://localhost:8000/docs | La documentación interactiva de la API |

<!-- imagen: documentación interactiva de la API -->
*Figura 1. Documentación interactiva de EBIS Facturas API.*

Todas las rutas de la API, salvo `/health`, exigen la cabecera `X-API-Key` con el valor `ebis-demo-2026`. Para probarlas desde esta página, pulsa **Authorize**, escribe la clave y confirma. Con esa clave, n8n se autenticará contra la API en la Parte 3.

## Parte 2: crear la cuenta de propietario

La primera vez que abres una instancia autoalojada, n8n pide crear la cuenta de propietario (*owner*), el usuario administrador de la instancia. La cuenta vive en tu propia instalación, no en los servidores de n8n. La contraseña debe tener al menos 8 caracteres, un número y una mayúscula.

<!-- imagen: formulario de la cuenta de propietario -->
*Figura 2. Formulario de creación de la cuenta de propietario.*

Tras pulsar **Next**, n8n puede ofrecer el asistente de IA; pulsa **Set up later in Settings** para continuar. Llegarás a la pantalla de inicio.

<!-- imagen: pantalla de inicio -->
*Figura 3. Pantalla de inicio de una instancia nueva.*

## Parte 3: credenciales

Una credencial guarda los datos de acceso a un servicio: un usuario y una contraseña, una clave de API o un token. n8n las almacena cifradas, aparte de los workflows. Los nodos solo guardan una referencia a la credencial, de modo que al exportar un workflow a JSON las claves no se incluyen.

Hay un detalle importante del entorno. n8n se ejecuta dentro de un contenedor, y dentro de un contenedor `localhost` es el propio contenedor. Para llegar a los demás servicios se usa su nombre de servicio de Docker Compose: `mailpit`, `api` o `postgres`. Desde tu navegador, en cambio, se usa `localhost`, porque los puertos están publicados en tu equipo.

### 1. Abrir la lista de credenciales

En la barra lateral, abre **Overview** y selecciona la pestaña **Credentials**. Pulsa **Create credential**.

<!-- imagen: pestaña Credentials vacía -->
*Figura 4. Pestaña Credentials del Overview, todavía vacía.*

### 2. Credencial SMTP para Mailpit

En el buscador escribe **SMTP**, selecciónalo y pulsa **Continue**.

<!-- imagen: selección del tipo de credencial -->
*Figura 5. Selección del tipo de credencial.*

Haz clic en el nombre de la credencial, en la parte superior, y cámbialo por **SMTP Mailpit**. Rellena los campos:

| Campo | Valor |
|---|---|
| User / Password | (vacíos: Mailpit no pide autenticación) |
| Host | `mailpit` |
| Port | `1025` |
| SSL/TLS | Desactivado |

<!-- imagen: credencial SMTP Mailpit -->
*Figura 6. Credencial SMTP Mailpit antes de guardar.*

Pulsa **Save**. n8n prueba la conexión al guardar y debe mostrar **Connection tested successfully**.

<!-- imagen: prueba de conexión correcta -->
*Figura 7. La prueba de conexión confirma que n8n llega a Mailpit.*

### 3. Credencial para EBIS Facturas API

Crea otra credencial de tipo **Header Auth**, que añade una cabecera HTTP a cada petición. Llámala **EBIS API key**:

| Campo | Valor |
|---|---|
| Name | `X-API-Key` |
| Value | `ebis-demo-2026` |

<!-- imagen: credencial Header Auth -->
*Figura 8. Credencial Header Auth con la clave de la API.*

Guárdala. Las credenciales de tipo Header Auth no tienen prueba de conexión: comprobarás que funciona al ejecutar el workflow. La pestaña Credentials debe mostrar las dos credenciales.

<!-- imagen: las dos credenciales -->
*Figura 9. Credenciales creadas.*

> **Nota:** el mismo procedimiento sirve para Postgres, con el tipo Postgres, host `postgres`, base de datos `ebis`, usuario `ebis` y contraseña `ebis`. Este ejercicio no la necesita.

## Parte 4: un primer workflow

Construirás un workflow de cuatro nodos que registra una factura en la API y avisa por email al departamento de contabilidad:

<!-- imagen: workflow Ejecutar a mano → Datos de la factura → Registrar en la API → Avisar por email -->
*Figura 10. Workflow terminado y ejecutado.*

### 1. Crear el workflow y su disparador

Desde el Overview, pulsa **Create workflow**. Haz clic en el nombre provisional (*My workflow*) y cámbialo por **Ejercicio 0 · Registrar una factura**. Pulsa **Add first step** en el centro del canvas y elige **Trigger manually**: el workflow se ejecutará cuando pulses el botón **Execute workflow**.

<!-- imagen: panel de selección del disparador -->
*Figura 11. Panel de selección del disparador.*

Si quieres darle un nombre más descriptivo, haz clic derecho sobre el nodo, elige **Rename** y llámalo **Ejecutar a mano**.

### 2. Datos de la factura: nodo Edit Fields

Pulsa el **+** a la derecha del disparador, busca **Edit Fields (Set)** y añádelo. Este nodo crea los campos de la factura que se va a registrar. Renómbralo a **Datos de la factura**, deja el modo **Manual Mapping** y añade, con **Add Field**, estos ocho campos:

<!-- imagen: panel What happens next? -->
*Figura 12. Añadir un nodo desde el panel What happens next?*

| Nombre | Tipo | Valor |
|---|---|---|
| numero | String | F-2026-0100 |
| proveedor | String | Papelería Central SL |
| cif | String | B87654321 |
| fecha | String | 2026-12-01 |
| base | Number | 50 |
| iva | Number | 10.5 |
| total | Number | 60.5 |
| estado | String | OK |

Pulsa **Execute step** para comprobar el resultado: el panel OUTPUT muestra un item con los ocho campos.

<!-- imagen: nodo Datos de la factura con su resultado -->
*Figura 13. Nodo Datos de la factura: parámetros a la izquierda del centro y resultado a la derecha.*

### 3. Registrar la factura: nodo HTTP Request

Añade un nodo **HTTP Request** detrás de **Datos de la factura** y llámalo **Registrar en la API**. Configúralo así:

| Parámetro | Valor |
|---|---|
| Method | POST |
| URL | `http://api:8000/facturas` |
| Authentication | Generic Credential Type |
| Generic Auth Type | Header Auth |
| Header Auth | EBIS API key |
| Send Body | Activado |
| Body Content Type | JSON |
| Specify Body | Using JSON |
| JSON | `{{ JSON.stringify($json) }}` |

El valor de JSON es una expresión: lo que va entre llaves dobles se calcula durante la ejecución. `$json` es el item que llega al nodo, es decir, los ocho campos del paso anterior, y `JSON.stringify` lo convierte en el texto JSON que espera la API. Para escribir una expresión, pasa el campo a modo **Expression** o empieza a escribir `{{`.

<!-- imagen: nodo Registrar en la API con la respuesta -->
*Figura 14. Nodo Registrar en la API. La respuesta de la API incluye la factura guardada y su fecha de registro (creado).*

Observa que la URL usa `api` y no `localhost`: n8n llega a la API por su nombre de servicio dentro de la red de Docker.

### 4. Avisar por email: nodo Send Email

Añade un nodo **Send Email** al final y llámalo **Avisar por email**:

| Parámetro | Valor |
|---|---|
| Credential | SMTP Mailpit |
| From Email | facturas@ebis.example |
| To Email | contabilidad@ebis.example |
| Subject | Factura `{{ $json.numero }}` registrada |
| Email Format | Text |
| Options → Append n8n Attribution | Desactivado |

En el campo **Text** escribe:

```
Se ha registrado la factura {{ $json.numero }} de {{ $json.proveedor }}.
Total: {{ $json.total }} €
Estado: {{ $json.estado }}
Registrada el: {{ $json.creado }}
```

Ahora `$json` es la respuesta de la API, el item que sale de **Registrar en la API**. Por eso el email puede incluir el campo `creado`, que no existía en los datos de partida.

<!-- imagen: nodo Avisar por email -->
*Figura 15. Nodo Avisar por email. Debajo de cada expresión, n8n muestra el valor calculado.*

### 5. Guardar y ejecutar

Guarda con **Ctrl+S** (o **Cmd+S** en macOS) y pulsa **Execute workflow**. Cada nodo se marca en verde y, entre nodo y nodo, n8n indica cuántos items han pasado.

## Comprobación guiada

Comprueba el resultado en los dos sistemas de destino.

### 1. El email en Mailpit

Abre http://localhost:8025. Debe haber un mensaje con el asunto **Factura F-2026-0100 registrada**:

<!-- imagen: aviso en Mailpit -->
*Figura 16. El aviso recibido en Mailpit.*

### 2. La factura en la API

En http://localhost:8000/docs, pulsa **Authorize** e introduce la clave. Despliega **GET /facturas**, pulsa **Try it out** y después **Execute**. La respuesta debe contener la factura F-2026-0100 con estado OK:

<!-- imagen: GET /facturas en la documentación -->
*Figura 17. Consulta de las facturas registradas desde la documentación de la API.*

Si ejecutas el workflow otra vez, la API actualiza la factura en lugar de duplicarla, porque el número de factura es su identificador. Cambia el número en **Datos de la factura** para registrar una factura nueva.

## Parar y reiniciar el entorno

```bash
docker compose stop      # detiene los servicios y conserva los datos
docker compose start     # los vuelve a arrancar
docker compose down      # elimina los contenedores; los volúmenes (datos) se conservan
docker compose down -v   # elimina también los volúmenes: se pierden cuenta, credenciales y workflows
```

## Problemas frecuentes

- **pull access denied for ebis-facturas-api**: no se ha construido la imagen de la API. Ejecuta el paso 1 de la Parte 1 antes de `docker compose up -d`.
- **port is already allocated**: otro programa usa ese puerto. Detenlo, o cambia el número de la izquierda en la línea `ports` del servicio en `docker-compose.yml` (por ejemplo, `"5679:5678"`).
- **Couldn't connect with these settings** en la credencial SMTP: revisa que el host sea `mailpit` y no `localhost`, que el puerto sea `1025` y que SSL/TLS esté desactivado.
- **El nodo HTTP Request devuelve 401**: la credencial EBIS API key no está seleccionada, o el nombre o el valor de la cabecera no son exactamente `X-API-Key` y `ebis-demo-2026`.
- **El nodo HTTP Request devuelve 422**: el cuerpo no cumple el formato que espera la API. Revisa los nombres de los campos y que `base`, `iva` y `total` sean de tipo Number.
- **ECONNREFUSED o ENOTFOUND al llamar a la API**: la URL debe ser `http://api:8000/facturas`. Comprueba con `docker compose ps` que el servicio `api` está en marcha.
- **En Windows, el comando docker no existe en WSL**: activa la integración con tu distribución en Docker Desktop, en **Settings → Resources → WSL integration**.
