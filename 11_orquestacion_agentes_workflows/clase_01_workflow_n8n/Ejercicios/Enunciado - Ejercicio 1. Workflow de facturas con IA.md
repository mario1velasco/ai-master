# Ejercicio 1: Workflow de facturas con IA

## Contexto

El departamento de contabilidad recibe facturas como texto libre: el cuerpo de un email, el contenido de un PDF o un mensaje de un proveedor. En este ejercicio construirás un workflow que recibe ese texto, extrae sus datos con un modelo de lenguaje, decide qué hacer con la factura, la registra en EBIS Facturas API y avisa a contabilidad.

El workflow combina un esqueleto determinista (reglas fijas de validación y clasificación) con un único paso de IA acotado: el LLM solo convierte texto libre en un JSON con un esquema fijo. Todas las decisiones posteriores las toman nodos con reglas explícitas.

Trabajarás sobre el entorno del Ejercicio 0: n8n, Mailpit, Postgres y EBIS Facturas API desplegados con Docker, y las credenciales **SMTP Mailpit** y **EBIS API key** ya creadas.

## Objetivos

Al terminar el ejercicio serás capaz de:

- Exponer un workflow como servicio HTTP con un nodo Webhook y responder al sistema que lo llama.
- Distinguir la URL de prueba y la URL de producción de un webhook, y publicar un workflow.
- Extraer datos estructurados de un texto libre con el nodo Information Extractor y un modelo de chat.
- Validar y clasificar items con los nodos IF y Switch, incluida la salida por defecto (fallback) del Switch.
- Consultar una API externa en mitad del flujo y tratar sus respuestas de error sin detener el workflow.
- Leer datos de un nodo anterior con la sintaxis `$('Nombre del nodo')`.
- Comprobar el comportamiento del workflow con varios casos de prueba y revisar el historial de ejecuciones.

## Material inicial

Usarás las mismas carpetas del Ejercicio 0:

```
ebis-sesion-1/
├── ebis-facturas/          # API de facturas
└── ebis-n8n/
    ├── docker-compose.yml
    └── scripts/
        └── factura.sh      # Envía facturas de prueba al webhook
```

El script `factura.sh` envía al webhook un texto de factura de ejemplo. Recibe tres argumentos: el tipo de factura (`ok`, `revisar`, `rechazar` o `no-homologado`), la palabra `test` si quieres usar la URL de prueba (o `""` para la de producción) y la ruta del webhook.

## Preparación del entorno

### 1. Comprobar que el entorno está en marcha

```bash
cd ebis-sesion-1/ebis-n8n
docker compose ps
```

Los cuatro servicios deben estar en estado `running`. Si no lo están, arráncalos con `docker compose up -d`.

### 2. Credencial del modelo de lenguaje

Necesitas una clave de API de OpenAI o de un proveedor compatible con su API, como OpenRouter. En **Overview → Credentials → Create credential**, elige el tipo **OpenAI**:

| Proveedor | API Key | Base URL |
|---|---|---|
| OpenAI | Tu clave (sk-…) | https://api.openai.com/v1 (valor por defecto) |
| OpenRouter | Tu clave de OpenRouter | https://openrouter.ai/api/v1 |

<!-- imagen: credencial de OpenAI -->
*Figura 1. Credencial de OpenAI. Con OpenRouter, cambia también la Base URL.*

Guárdala con el nombre **OpenAI account**. n8n comprueba la clave al guardar. No compartas la clave ni la incluyas en capturas o en el JSON exportado.

## Cómo funciona el workflow

<!-- imagen: workflow completo tras procesar una factura correcta -->
*Figura 2. Workflow completo después de procesar una factura correcta.*

El recorrido de una factura es el siguiente:

<!-- original: segundo_lector.txt -->
1. **Recibir factura** (Webhook) recibe un POST con un JSON del tipo `{"texto": "FACTURA F-001 · …"}`.
2. **Extraer datos (IA)** (Information Extractor) convierte el texto en un objeto con siete campos: número, proveedor, CIF, fecha, base, IVA y total.
3. **Validar** (IF) comprueba que la factura tiene un total positivo y un CIF. Si no lo cumple, la factura se marca como rechazar.
4. **Consultar proveedor** (HTTP Request) busca el CIF en el maestro de proveedores de la API y obtiene si el proveedor está homologado.
5. **Clasificar** (Switch) envía la factura a OK si el total es menor de 1.000 € y el proveedor está homologado. En cualquier otro caso, a revisar.
6. Tres nodos **Estado** (Edit Fields) añaden el campo `estado` con el valor correspondiente.
7. **Registrar en la API** (HTTP Request) guarda la factura con su estado en EBIS Facturas API.
8. **Notificar** (Send Email) avisa a contabilidad.
9. **Responder** (Respond to Webhook) devuelve el resultado al sistema que envió la factura.
<!-- /original -->

Las reglas de decisión, resumidas:

| Estado | Condición |
|---|---|
| rechazar | El total no es mayor que 0, o falta el CIF |
| OK | Total menor de 1.000 € y proveedor homologado |
| revisar | Total de 1.000 € o más, proveedor no homologado o proveedor no dado de alta en la API |

## Parte 1: recibir la factura

### <!-- original: segundo_lector.txt -->1. Crear el workflow y el nodo Webhook<!-- /original -->

Crea un workflow llamado **Ejercicio 1 · Facturas con IA**. Como disparador, elige **On webhook call** y renombra el nodo a **Recibir factura**:

| Parámetro | Valor |
|---|---|
| HTTP Method | POST |
| Path | `ejercicio-facturas` |
| Authentication | None |
| Respond | Using 'Respond to Webhook' Node |

Con **Respond = Using 'Respond to Webhook' Node**, n8n no contesta nada más recibir la petición, sino cuando el flujo llega al nodo **Responder**. Así el sistema que llama recibe el resultado del proceso.

El nodo tiene dos URL. La **Test URL** (`/webhook-test/…`) solo funciona mientras el editor está escuchando un evento de prueba. La **Production URL** (`/webhook/…`) solo funciona cuando el workflow está publicado.

### <!-- original: segundo_lector.txt -->2. Recibir una factura de prueba<!-- /original -->

Pulsa **Listen for test event** y, desde la carpeta `ebis-n8n`, envía una factura a la URL de prueba:

```bash
./scripts/factura.sh ok test ejercicio-facturas
```

Si no tienes una terminal con bash, el equivalente con curl es:

```bash
curl -X POST http://localhost:5678/webhook-test/ejercicio-facturas \
  -H "Content-Type: application/json" \
  -d '{"texto": "FACTURA F-001 · Suministros Levante SL · CIF B12345678 · Fecha 26/11/2026 · Base 400,00 € · IVA 84,00 € · Total 484,00 €"}'
```

El panel OUTPUT muestra la petición recibida: cabeceras, parámetros y el cuerpo. El texto de la factura está en `body.texto`.

<!-- imagen: nodo Recibir factura con la petición -->
*Figura 3. Nodo Recibir factura con la petición de prueba.*

Mientras construyes el resto del workflow, puedes **fijar** (*pin*) esta salida con el icono de la chincheta del panel OUTPUT. Los nodos siguientes trabajarán con ese dato sin tener que enviar una factura cada vez.

## Parte 2: extraer los datos con IA

### 1. Nodo Information Extractor

Añade un nodo **Information Extractor** (categoría AI) y llámalo **Extraer datos (IA)**. Su parámetro **Text** es una expresión con el texto que llega del webhook:

```
{{ $json.body.texto }}
```

En **Schema Type**, elige **From Attribute Descriptions** y añade estos siete atributos, todos con **Required** activado:

| Name | Type | Description |
|---|---|---|
| numero | String | Número de la factura |
| proveedor | String | Nombre o razón social del proveedor |
| cif | String | CIF/NIF del proveedor |
| fecha | String | Fecha de emisión (dd/mm/aaaa) |
| base | Number | Base imponible en euros |
| iva | Number | Cuota de IVA en euros |
| total | Number | Importe total en euros |

Las descripciones forman parte del prompt que recibe el modelo: cuanto más precisas sean, mejor será la extracción. Los tipos obligan al modelo a devolver números en `base`, `iva` y `total`, aunque en el texto aparezcan con coma decimal y el símbolo del euro.

### 2. Conectar el modelo

El Information Extractor necesita un modelo de chat. Pulsa el conector **Model** que aparece bajo el nodo y añade **OpenAI Chat Model**:

<!-- original: segundo_lector.txt -->
| Parámetro | Valor |
|---|---|
| Credential | OpenAI account |
| Model | gpt-4o-mini (con OpenRouter, openai/gpt-4o-mini) |
<!-- /original -->

<!-- imagen: sub-nodo OpenAI Chat Model -->
*Figura 4. Parámetros del sub-nodo OpenAI Chat Model.*

Pulsa **Execute step** en **Extraer datos (IA)**. El resultado aparece dentro de un objeto `output`:

<!-- imagen: extracción del texto libre al objeto output -->
*Figura 5. Extracción de datos: el texto libre de la izquierda se convierte en el objeto output de la derecha.*

A partir de aquí, los datos de la factura se leen como `$json.output.total`, `$json.output.cif`, etc. Fija también esta salida para no llamar al modelo en cada prueba.

## Parte 3: validar y consultar el proveedor

### 1. Nodo IF: Validar

Añade un nodo **If** llamado **Validar** con dos condiciones unidas por **AND**:

| Valor | Operador | Comparar con |
|---|---|---|
| `{{ $json.output.total }}` | Number → is greater than | 0 |
| `{{ $json.output.cif }}` | String → is not empty | (nada) |

<!-- imagen: nodo Validar -->
*Figura 6. Nodo Validar. La factura de prueba sale por la rama true.*

La salida **true** continúa hacia la consulta del proveedor. La salida **false** irá directamente al nodo **Estado: rechazar**, que crearás en la Parte 4.

### 2. Nodo HTTP Request: Consultar proveedor

Conecta a la salida true un nodo **HTTP Request** llamado **Consultar proveedor**. Consulta la ruta `/proveedores/{cif}` de la API, que devuelve los datos del proveedor y el campo `homologado`:

| Parámetro | Valor |
|---|---|
| Method | GET |
| URL | `http://api:8000/proveedores/{{ $json.output.cif }}` |
| Authentication | Generic Credential Type → Header Auth |
| Header Auth | EBIS API key |
| Options → Response → Never Error | Activado |

Si el CIF no está dado de alta, la API responde con un error 404. Por defecto, un error HTTP detiene el workflow. Con **Never Error** activado, el nodo entrega la respuesta de error como un item normal (`{"detail": "Proveedor … no dado de alta"}`), sin el campo `homologado`, y el Switch la enviará a revisar.

<!-- imagen: Consultar proveedor con Never Error -->
*Figura 7. Consultar proveedor: la opción Never Error y la respuesta de la API.*

## Parte 4: clasificar y marcar el estado

### 1. Nodo Switch: Clasificar

Añade un nodo **Switch** llamado **Clasificar**, en modo **Rules**. Crea una regla con dos condiciones unidas por **AND**:

<!-- original: segundo_lector.txt -->
| Valor | Operador | Comparar con |
|---|---|---|
| `{{ $('Extraer datos (IA)').item.json.output.total }}` | Number → is less than | 1000 |
| `{{ $json.homologado }}` | Boolean → is true | (nada) |
<!-- /original -->

Activa **Rename Output** y llama a la salida **OK**. En **Options**, añade **Fallback Output** con el valor **Extra Output** y, en **Rename Fallback Output**, escribe **revisar**. Todo lo que no cumpla la regla OK saldrá por la salida revisar.

Fíjate en la primera condición. El item que llega al Switch es la respuesta de **Consultar proveedor**, así que `$json` ya no contiene la factura. Para leer el total, la expresión vuelve al nodo que lo produjo con `$('Extraer datos (IA)').item`. n8n sabe qué item de ese nodo corresponde al actual, porque cada item conserva su relación con los items de los nodos anteriores.

<!-- imagen: nodo Clasificar -->
*Figura 8. Nodo Clasificar con la regla OK y la salida por defecto revisar.*

### 2. Nodos Edit Fields: el estado

Crea tres nodos **Edit Fields** llamados **Estado: OK**, **Estado: revisar** y **Estado: rechazar**. Cada uno añade un único campo, `estado` (String), con el valor `OK`, `revisar` o `rechazar`. Conéctalos así:

| Salida | Nodo destino |
|---|---|
| Clasificar → OK | Estado: OK |
| Clasificar → revisar | Estado: revisar |
| Validar → false | Estado: rechazar |

<!-- imagen: nodo Estado: OK -->
*Figura 9. Nodo Estado: OK.*

## Parte 5: registrar, notificar y responder

### 1. Registrar en la API

Añade un nodo **HTTP Request** llamado **Registrar en la API** y conecta a su entrada los tres nodos **Estado**. Las tres ramas confluyen en el mismo paso:

| Parámetro | Valor |
|---|---|
| Method | POST |
| URL | `http://api:8000/facturas` |
| Authentication | Generic Credential Type → Header Auth |
| Header Auth | EBIS API key |
| Send Body | Activado |
| <!-- original: segundo_lector.txt -->Body Content Type / Specify Body<!-- /original --> | JSON / Using JSON |

En el campo **JSON**, escribe esta expresión. Combina los datos extraídos por la IA con el estado decidido por el workflow:

```
{{ JSON.stringify({ ...$('Extraer datos (IA)').item.json.output, estado: $json.estado }) }}
```

La sintaxis `...objeto` (*spread*) copia todos los campos de `output` en el nuevo objeto, al que después se añade `estado`. La API valida el cuerpo: acepta la fecha en formato dd/mm/aaaa y devuelve la factura guardada con su fecha de registro.

<!-- imagen: Registrar en la API con el cuerpo y la factura guardada -->
*Figura 10. Registrar en la API: cuerpo de la petición y factura guardada.*

### 2. Notificar

Añade un nodo **Send Email** llamado **Notificar**:

| Parámetro | Valor |
|---|---|
| Credential | SMTP Mailpit |
| From Email | facturas@ebis.example |
| To Email | contabilidad@ebis.example |
| Subject | Factura `{{ $json.numero }}` de `{{ $json.proveedor }}`: `{{ $json.estado }}` |
| Email Format | HTML |
| Options → Append n8n Attribution | Desactivado |

En el campo **HTML**:

<!-- original: segundo_lector.txt -->
```html
<p>Hola equipo,</p>
<p>Se ha registrado la factura <b>{{ $json.numero }}</b> de <b>{{ $json.proveedor }}</b> (CIF
{{ $json.cif || '—' }}).</p>
<ul>
<li>Fecha: {{ $json.fecha }}</li>
<li>Base: {{ $json.base }} €</li>
<li>IVA: {{ $json.iva }} €</li>
<li>Total: <b>{{ $json.total }} €</b></li>
</ul>
<p>Estado: <b>{{ $json.estado }}</b></p>

```
<!-- /original -->

<!-- original: segundo_lector.txt -->
Aquí `$json` es la respuesta de la API, que contiene todos los campos de la factura. La expresión `$json.cif || '—'` muestra un guion cuando el CIF está vacío.

<!-- imagen: nodo Notificar -->
*Figura 11. Nodo Notificar.*

### 3. Responder

Termina con un nodo **Respond to Webhook** llamado **Responder**, con **Respond With = JSON** y este **Response Body**:
<!-- /original -->

<!-- original: segundo_lector.txt -->
```
{{ { "ok": true, "numero": $('Registrar en la API').item.json.numero, "estado": $('Registrar en la API').item.json.estado } }}
```
<!-- /original -->

<!-- imagen: nodo Responder -->
*Figura 12. Nodo Responder.*

Guarda el workflow y repite la prueba de la Parte 1 con **Execute workflow** y `factura.sh ok test ejercicio-facturas`. La terminal debe mostrar `{"ok":true,"numero":"F-001","estado":"OK"}`.

## Parte 6: publicar

Para usar la URL de producción, pulsa **Publish** en la esquina superior derecha. Ponle un nombre a la versión y describe los cambios:

<!-- imagen: publicación del workflow -->
*Figura 13. Publicación del workflow.*

En n8n, **guardar y publicar son acciones distintas**. **Save** conserva los cambios del editor; **Publish** pone en servicio una versión. Si editas el workflow después de publicarlo, los cambios no afectan a la versión publicada hasta que vuelvas a publicar.

## Comprobación guiada

Con el workflow publicado, envía las cuatro facturas de prueba a la URL de producción. El segundo argumento vacío (`""`) indica que no se usa la URL de prueba:

```bash
./scripts/factura.sh ok "" ejercicio-facturas
./scripts/factura.sh revisar "" ejercicio-facturas
./scripts/factura.sh no-homologado "" ejercicio-facturas
./scripts/factura.sh rechazar "" ejercicio-facturas
```

<!-- original: segundo_lector.txt -->
| Caso | Factura | Respuesta esperada |
|---|---|---|
| ok | F-001 · Suministros Levante SL · 484 € | estado: OK |
| revisar | F-002 · Servicios Cloud Iberia SA · 5.000 € | estado: revisar (importe) |
| no-homologado | F-004 · Consultoría Norte SL · 242 € | estado: revisar (proveedor no homologado) |
| rechazar | F-003 · Consultoría Norte SL · sin CIF | estado: rechazar |
<!-- /original -->

Comprueba después:

- **Mailpit** (http://localhost:8025): un email por factura, con el estado en el asunto.
- **Executions** (pestaña superior del editor): una ejecución correcta por factura. Abre cualquiera para recorrer los datos nodo a nodo.
- **EBIS Facturas API** (http://localhost:8000/docs, `GET /facturas`): las cuatro facturas con su estado.

<!-- imagen: avisos en Mailpit -->
*Figura 14. Avisos recibidos en Mailpit.*

<!-- imagen: historial de ejecuciones -->
*Figura 15. Historial de ejecuciones del workflow publicado.*

Como prueba adicional, envía con curl una factura de un proveedor que no esté en el maestro de la API, por ejemplo con el CIF B55554444. La consulta del proveedor devolverá 404 y la factura debe acabar en revisar.

## Problemas frecuentes

- **404 en `/webhook-test/…`**: el editor no está escuchando. Pulsa **Listen for test event** (o **Execute workflow**) justo antes de enviar la factura; escucha una sola petición.
- **404 en `/webhook/…`**: el workflow no está publicado, o la ruta no coincide con el Path del nodo Webhook.
- **Error en Extraer datos (IA)**: revisa la clave, el saldo de la cuenta y el nombre del modelo. Con OpenRouter, comprueba la Base URL y usa el nombre completo del modelo (`openai/gpt-4o-mini`).
- **Todas las facturas acaban en revisar**: comprueba en la ejecución que **Consultar proveedor** devuelve `homologado: true` para la F-001, y que la condición del Switch usa el operador **Boolean → is true**.
- **Referenced node doesn't exist o Can't get data for expression**: el nombre dentro de `$('…')` debe coincidir exactamente con el nombre del nodo, incluidos los paréntesis de **Extraer datos (IA)**.
- **La API devuelve 422**: algún campo no tiene el formato esperado (por ejemplo, una fecha que no es dd/mm/aaaa ni aaaa-mm-dd). Revisa la salida del Information Extractor y la descripción del atributo.
- **La API devuelve 401**: falta la credencial EBIS API key en uno de los dos nodos HTTP Request.
