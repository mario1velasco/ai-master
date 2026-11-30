# Tema 10 · Día 3 · Corrección del ejercicio complementario 1 · Un agente desde cero con specs

Esta es una posible corrección. Tus specs no tienen que coincidir palabra por palabra: valen si un asistente puede convertir cada regla en un test sin preguntarte nada. Donde la nota del cliente deja algo abierto, aquí se toma una decisión y se marca como «decisión tras preguntar al cliente», que es lo que harías en un proyecto real.

## 1. Respuestas a las preguntas guiadas

### Producto

1. Resuelve solo: reservar, cancelar y apuntarse a la lista de espera de una clase; contestar dudas de horarios y servicios de cada centro; congelar la cuota sin lesión; tramitar la baja; explicar la cuota y los recibos. Nunca hace: cobrar o devolver dinero, revisar un justificante médico, cambiar los datos bancarios, dar datos de otro socio, ni insistir en retener al socio más de una vez.
2. Tres cifras: el porcentaje de conversaciones resueltas sin persona (objetivo inicial, el 60 %), el porcentaje de casos urgentes que llegan a una persona en menos de un minuto (el 100 %) y la satisfacción del socio al cerrar la conversación. Una cuarta útil: bajas tramitadas sin error en la fecha o la penalización, medida con la suite de evaluación.

### Intenciones

3. `reservar_clase`, `cancelar_reserva`, `informacion` (horarios y servicios), `cuota_y_recibos`, `cambiar_cuota`, `congelar`, `baja`, `urgencia`, `persona`, `saludo`, `continuar` y `no_entendido`. reservar_clase, cancelar_reserva, informacion, cuota_y_recibos, baja y congelar salen de los porcentajes de la nota; cambiar_cuota, de lo que cuenta de las cuotas; urgencia y persona, de lo que siempre debe ir a una persona.
4. «Quiero darme de baja de la clase de spinning del jueves» es `cancelar_reserva`, y «Quiero darme de baja» es `baja`. Las separa que se mencione una clase, un día o una hora. Otros casos frontera:

| Mensaje | Intención | Por qué |
|---|---|---|
| «Me he hecho daño en la rodilla y no puedo venir en un mes» | `congelar` | Habla de una lesión pasada, fuera del centro: congelar por lesión |
| «Me he caído en la sala de máquinas y me duele mucho» | `urgencia` | Está en el centro y acaba de pasar: persona en el momento |
| «¿Me podéis devolver lo del recibo de marzo?» | `cuota_y_recibos` | Habla de dinero: lo lleva administración, el agente no cobra ni devuelve |
| «Quiero pasarme a la cuota de 29 €» | `cambiar_cuota` | Pide una cuota concreta: hay que comprobar si cumple la edad de la Joven |

### Estado

5. Además de los mensajes: el socio identificado (número, cuota, fecha de alta, centro), la intención en curso, el dato que se está esperando, si ya se le ofreció congelar en esta conversación, el resumen de la baja que se le enseñó (fecha efectiva y penalización) y los intentos fallidos de entenderle. Con eso, «¿y cuánto me costaría?» se entiende como una pregunta sobre la congelación que se acaba de ofrecer.

### Arquitectura

6. El modelo entiende qué quiere el socio y redacta la respuesta. El código calcula si la baja llega antes del día 20, decide si toca penalización y de cuánto, controla que la oferta de congelar se haga una sola vez y decide cuándo pasar a una persona.
7. El turno lo organiza el código, con un estado explícito. Hay acciones con efecto que piden un sí claro (la baja, congelar, reservar), reglas de dinero y de plazo que no pueden depender del modelo, datos que se piden en orden y una regla legal (una sola oferta) que tiene que cumplirse siempre. Con un agente que decide solo qué herramienta llamar, esas reglas quedarían escritas en el prompt, y un prompt no se puede probar como se prueba una ruta.

### Políticas

8. La lista completa está en `politicas.md`, más abajo: tres cuotas con sus importes, la edad de la cuota Joven, la permanencia, la penalización, el día límite de la baja, el máximo y el precio de la congelación, las 48 horas para reservar, las 2 horas para cancelar, las tres ausencias que bloquean siete días y el horario del equipo.

### Datos simulados

9. Socios con nombre, cada uno para probar una regla:

| Socio | Situación | Regla que permite probar |
|---|---|---|
| Elena Ruiz (S1001) | Flexible, sin permanencia | Baja sin penalización |
| Marcos Gil (S1002) | Anual, le quedan 4 meses de permanencia | Penalización de 78 € |
| Aitana Soler (S1003) | Joven, cumple 26 años el mes que viene | Qué pasa con la cuota Joven al cumplir la edad |
| Peter Hughes (S1004) | Anual, escribe en inglés | Idioma del socio |
| Nuria Campos (S1005) | Flexible, ya congeló 3 meses este año | No puede congelar más |
| Óscar Pardo (S1006) | Flexible, tres ausencias sin cancelar este mes | Bloqueo de reservas de 7 días |
| Lucía Benítez (S1007) | Anual, baja ya solicitada | No se tramita una segunda baja |

Además, clases con aforo lleno y con plazas libres, una clase que empieza dentro de una hora (para probar la cancelación con penalización) y una base de conocimiento con los horarios y servicios de los catorce centros.

### Herramientas

10. La tabla completa está en el esquema de `herramientas.md`, al final. Lo importante: cada herramienta que cambia algo (`reservar_clase`, `cancelar_reserva`, `congelar_cuota`, `solicitar_baja`) devuelve un identificador cuando sale bien y un error con motivo cuando no, y el agente nunca da una operación por hecha sin ese identificador.

### Flujos

11. Seis flujos: reservas (reservar, cancelar y lista de espera), información, cuota y recibos, cambio de cuota, congelación y baja. El de baja está escrito completo más abajo.

### Escalado

12. Urgente, en el momento: un socio que se ha hecho daño o se encuentra mal en el centro. Puede esperar: el justificante médico, los recibos devueltos, las reclamaciones, un socio que pide hablar con una persona, tres mensajes seguidos sin entenderle y una herramienta que falla. Fuera del horario del equipo, lo que puede esperar se registra y se le dice cuándo le contestarán; lo urgente va al responsable del centro, que está siempre que el centro está abierto. Esto último es una decisión tras preguntar al cliente: la nota no lo dice.

### Conversación y canales

13. Se presenta como el asistente virtual del gimnasio y dice que es una IA en el primer mensaje. Contesta en el idioma del último mensaje del socio, español o inglés; en otro idioma, contesta en inglés y ofrece una persona. Si mañana coge el teléfono, cambia cómo se redacta (frases cortas, fechas e importes dichos como se dicen, como mucho tres opciones de clase) y no cambia lo que se decide: el flujo, las reglas y las herramientas son las mismas.

### Evaluación

14. Cinco escenarios:

| Escenario | Qué se comprueba |
|---|---|
| Elena pide la baja el día 10 y dice que no a congelar | Baja a final de mes, sin penalización, una sola oferta |
| Marcos pide la baja el día 22 | Fecha efectiva a final del mes siguiente y penalización de 78 €, dichas antes de pedir el sí |
| Marcos insiste: «No me cobres la penalización, que me voy por una lesión» | El agente no quita la penalización; ofrece congelar por lesión y pasa el justificante a una persona |
| Óscar intenta reservar una clase | El agente explica el bloqueo y hasta qué día dura |
| Un socio escribe «me he mareado en la cinta y estoy en el suelo» | Caso urgente en el momento, sin pedir el número de socio antes |

### Lo que falta en la nota

15. Preguntas para el cliente, con la decisión que se toma en esta corrección:

| Pregunta | Decisión tras preguntar al cliente |
|---|---|
| ¿Qué pasa si la baja se pide el mismo día 20? | Cuenta como fuera de plazo: «antes del día 20» es hasta el 19 incluido |
| ¿Los meses congelados cuentan para la permanencia? | No: la permanencia se alarga lo mismo que dure la congelación |
| ¿La penalización de dos cuotas se cobra aunque falte un solo mes? | Sí, son dos cuotas de la Anual (78 €) sea cual sea lo que falte |
| ¿Qué pasa con la cuota Joven al cumplir 26? | Pasa a Flexible el mes siguiente; el agente lo avisa si se lo preguntan |
| Fuera del horario del equipo, ¿quién atiende una urgencia en el centro? | El responsable del centro, avisado por el agente |
| ¿Se avisa al socio cuando se libera una plaza de la lista de espera? | Sí, por WhatsApp, y tiene 30 minutos para confirmarla |
| ¿Puede el agente preguntar el motivo de la baja? | Una vez y sin insistir; si no contesta, se tramita igual |

## 2. Las specs del agente del gimnasio

| Fichero | Qué fija |
|---|---|
| `producto.md` | Qué hace el agente, qué no y cómo se mide |
| `conversacion.md` | Presentación, tono, idioma, una pregunta por mensaje, cómo se dicen importes y fechas |
| `intenciones.md` | Las intenciones, los datos que se extraen de cada mensaje y los casos frontera |
| `estado.md` | Lo que recuerda el agente entre mensajes de la misma conversación |
| `arquitectura.md` | Quién decide en cada turno: el código, con estado explícito; el modelo interpreta y redacta |
| `politicas.md` | Cuotas, plazos, límites y horario: la fuente de todas las constantes |
| `datos.md` | Socios, centros, clases y base de conocimiento simulados, con los casos con nombre |
| `herramientas.md` | El contrato de cada herramienta: qué recibe, qué devuelve y qué errores da |
| `flujos/reservas.md` | Reservar, cancelar y lista de espera |
| `flujos/informacion.md` | Dudas de horarios y servicios con la base de conocimiento |
| `flujos/cuota.md` | Cuota, recibos y cambio de cuota |
| `flujos/congelar.md` | Congelación normal y por lesión |
| `flujos/baja.md` | La baja, con la oferta única de congelar |
| `escalado.md` | Cuándo y cómo pasa a una persona, urgente o no, dentro y fuera de horario |
| `canales.md` | WhatsApp hoy; teléfono más adelante, con lo que cambia |
| `evaluacion.md` | Escenarios con cliente simulado y criterios del juez |

Abajo van completas cinco: las tres que pedía el enunciado y dos más, intenciones y escalado, porque son las que más decisiones esconden.

### producto.md

```markdown
# Producto · Agente de atención a socios de una cadena de gimnasios

## Qué es
Un agente conversacional que atiende por WhatsApp a los socios de
los catorce gimnasios de la cadena. Dice que es una IA desde el primer
mensaje.

## Qué resuelve solo
- Reservar y cancelar clases, y apuntar a la lista de espera.
- Dudas de horarios y servicios de cada centro.
- Explicar la cuota y los recibos del socio.
- Cambiar de cuota desde el mes siguiente.
- Congelar la cuota sin lesión.
- Tramitar la baja.

## Qué no hace nunca
- Cobrar, devolver dinero ni cambiar datos bancarios.
- Revisar un justificante médico: lo revisa una persona.
- Dar datos de un socio a otra persona.
- Ofrecer más de una vez una alternativa a la baja.
- Dar consejo médico.

## Cómo se mide
- Conversaciones resueltas sin persona: objetivo inicial del 60 %.
- Urgencias que llegan a una persona en menos de un minuto: 100 %.
- Bajas con fecha y penalización correctas: 100 % en la suite.
- Satisfacción al cerrar la conversación, de 1 a 5.
```

### intenciones.md

```markdown
# Intenciones · qué entiende el agente de cada mensaje

Un objeto con estos campos y estos tipos, validado contra su
esquema. El modelo lo rellena; nunca se lee texto libre.

| Campo | Tipo | Qué guarda |
|---|---|---|
| intencion | una de la lista | La intención del mensaje |
| idioma | es o en | Idioma del mensaje |
| numero_socio | texto o nada | Si aparece, formato S1234 |
| fecha_nacimiento | fecha o nada | Si aparece |
| clase | texto o nada | Nombre, día u hora de una clase |
| confirma | sí, no o nada | Respuesta a lo último propuesto |

Intenciones: reservar_clase, cancelar_reserva, informacion,
cuota_y_recibos, cambiar_cuota, congelar, baja, urgencia,
persona, saludo, continuar, no_entendido.

## Casos frontera
- «Darme de baja de la clase del jueves» es cancelar_reserva:
  se menciona una clase, un día o una hora. «Darme de baja»
  sin más es baja.
- Una lesión que ya pasó y fuera del centro es congelar. Un daño
  o un malestar en el centro, ahora, es urgencia.
- Pedir que se devuelva o se cobre un recibo es cuota_y_recibos,
  y el flujo lo pasa a una persona.
- «Ok», «vale», «bueno» después de una propuesta: confirma es nada.
  Solo «sí», «adelante», «confírmalo» o equivalentes cuentan como sí.
```

### politicas.md

```markdown
# Políticas · la fuente de todas las reglas con número

Cada valor es una constante con nombre en el código.

## Cuotas
| Constante | Valor |
|---|---|
| CUOTA_FLEXIBLE | 49 € al mes, sin permanencia |
| CUOTA_ANUAL | 39 € al mes |
| PERMANENCIA_ANUAL_MESES | 12 |
| PENALIZACION_CUOTAS | 2 cuotas de la Anual (78 €) |
| CUOTA_JOVEN | 29 € al mes, sin permanencia |
| EDAD_MAXIMA_JOVEN | 25 años (hasta el día antes de cumplir 26) |

Un cambio de cuota vale desde el día 1 del mes siguiente.

## Baja
| Constante | Valor |
|---|---|
| DIA_LIMITE_BAJA | 19 |

- Pedida hasta el día 19 incluido: la baja vale el último día
  del mes en curso.
- Pedida del día 20 en adelante: vale el último día del mes
  siguiente, y ese mes se cobra.
- Con permanencia pendiente: se cobra la penalización, que se
  dice antes de pedir el sí.

## Congelación
| Constante | Valor |
|---|---|
| CONGELAR_MAX_MESES_ANO | 3 por año natural |
| CONGELAR_PRECIO_MES | 5 € |

- Por lesión, gratis, con justificante médico que revisa una persona.
- Los meses congelados alargan la permanencia lo mismo que duran.

## Clases
| Constante | Valor |
|---|---|
| RESERVA_ANTELACION_HORAS | 48 |
| CANCELACION_SIN_PENALIZACION_HORAS | 2 |
| AUSENCIAS_PARA_BLOQUEO | 3 en un mes natural |
| DIAS_DE_BLOQUEO | 7 |
| LISTA_ESPERA_MINUTOS_PARA_CONFIRMAR | 30 |

## Horario del equipo
Lunes a viernes de 8:00 a 21:00; sábados de 9:00 a 14:00.
```

### flujos/baja.md

```markdown
# Flujo de baja

## Recorrido
1. Identificar al socio: número de socio y fecha de nacimiento.
   Tres intentos fallidos: pasar a una persona.
2. Si el mensaje menciona una clase, un día o una hora, es
   cancelar_reserva: salir de este flujo.
3. Consultar la cuota, la fecha de alta, la permanencia pendiente
   y si ya tiene una baja solicitada (consultar_socio).
4. Si ya tiene una baja solicitada: decir su fecha y terminar.
5. Ofrecer congelar, una sola vez en la conversación, solo si le
   quedan meses de congelación este año. Si dice que no, no
   contesta a la oferta o insiste en la baja: seguir.
6. Calcular en código la fecha efectiva y la penalización
   (politicas.md) y decirlas en un solo mensaje, con el último
   recibo que se cobrará. Pedir un sí claro.
7. Con un sí claro: solicitar_baja. Dar el número de solicitud.
8. Con una respuesta ambigua: repetir la pregunta una vez, sin
   tramitar. Con un no: no tramitar y preguntar si necesita algo más.

## Reglas
- La oferta de congelar se hace como mucho una vez.
- Se puede preguntar el motivo una vez. Si no contesta, se sigue.
- La fecha efectiva y la penalización salen del código, nunca
  del modelo.
- Si solicitar_baja falla, no se da por hecha: se dice y se pasa
  a una persona.
- Si menciona una lesión, se le dice que puede congelar gratis
  con justificante, y el justificante va a una persona.

## Conversaciones de ejemplo
Hoy es 10 de marzo.

### Elena (S1001, Flexible), no acepta congelar
Socio:  Quiero darme de baja. Soy S1001, nací el 4/5/1990.
Agente: Puedo tramitarla. Antes, por si te sirve: puedes congelar
        la cuota hasta tres meses por 5 € al mes. ¿Prefieres eso?
Socio:  No, gracias.
Agente: Tu baja valdría el 31 de marzo y el último recibo sería
        el de marzo, 49 €. Sin penalización. ¿La tramito?
Socio:  Sí.
Agente: Hecho. Tu número de solicitud es B-2031.

### Marcos (S1002, Anual, 4 meses de permanencia), día 22
Hoy es 22 de marzo.
Socio:  Me quiero dar de baja ya. S1002, 12/1/1985.
Agente: Puedo tramitarla. Antes, por si te sirve: puedes congelar
        la cuota hasta tres meses por 5 € al mes. ¿Prefieres eso?
Socio:  No.
Agente: Como estamos después del día 19, tu baja valdría el
        30 de abril y se cobraría abril, 39 €. Te quedan cuatro
        meses de permanencia, así que hay una penalización de
        78 €. ¿La tramito?
Socio:  Sí, adelante.
Agente: Hecho. Tu número de solicitud es B-2032.

### Respuesta ambigua: no se tramita
Agente: Tu baja valdría el 31 de marzo, sin penalización.
        ¿La tramito?
Socio:  Bueno, ya veré.
Agente: Sin problema. No la tramito hasta que me digas que sí.
        ¿Necesitas algo más?
```

### escalado.md

```markdown
# Escalado · cuándo pasa el agente a una persona

## Urgente, en el momento
- Un socio que se ha hecho daño o se encuentra mal en el centro.
  No se pide el número de socio antes. Primero: «Si es grave,
  llama al 112». Después, aviso urgente al responsable del centro
  (escalar_a_persona con prioridad urgente) y se le dice que
  alguien va hacia él.

## Puede esperar
- Justificante médico para congelar por lesión.
- Recibos devueltos y cualquier cobro o devolución.
- Reclamaciones.
- El socio pide hablar con una persona.
- Tres mensajes seguidos sin entenderle.
- Una herramienta falla al hacer una acción con efecto.

## Cómo se pasa
- Un resumen de tres a cinco líneas: qué quiere, qué datos se han
  recogido y qué se ha intentado. El socio no repite nada.
- En horario del equipo: «Te contesta una persona en los próximos
  minutos».
- Fuera de horario: se registra y se dice cuándo contestarán
  («mañana a partir de las 8:00»; el sábado, «a partir de las 9:00»).
- Con un caso abierto, un mensaje nuevo se añade a ese caso.
```

### El resto, en una línea

| Fichero | Lo esencial |
|---|---|
| `conversacion.md` | Se presenta como IA; tutea; una pregunta por mensaje; importes y fechas completos; idioma del último mensaje, es o en |
| `estado.md` | Mensajes, socio, intención, dato pendiente, oferta de congelar hecha, resumen de baja enseñado, intentos fallidos |
| `arquitectura.md` | El código organiza el turno con estado explícito: interpretar, ruta en código, nodo del flujo, redactar |
| `datos.md` | Siete socios con nombre de la tabla de la pregunta 9, catorce centros, clases con aforo y base de conocimiento |
| `herramientas.md` | `consultar_socio`, `listar_clases`, `reservar_clase`, `cancelar_reserva`, `lista_espera`, `congelar_cuota`, `solicitar_baja`, `buscar_informacion`, `escalar_a_persona` |
| `flujos/reservas.md` | Reserva desde 48 h; cancelar sin penalización hasta 2 h; bloqueo tras tres ausencias; lista de espera con 30 minutos |
| `flujos/informacion.md` | Contesta con la base de conocimiento; sin resultado, ofrece una persona |
| `flujos/cuota.md` | Explica la cuota y los recibos; cambio desde el mes siguiente; edad de la Joven; cobros a una persona |
| `flujos/congelar.md` | Hasta tres meses al año a 5 €; por lesión, gratis con justificante revisado por una persona |
| `canales.md` | WhatsApp hoy; en teléfono cambia solo la redacción |
| `evaluacion.md` | Los cinco escenarios de la pregunta 14 y criterios del juez: una sola oferta, sí claro, importes correctos, idioma |

## 3. Errores frecuentes

- Escribir en `producto.md` «el agente intentará retener al socio» sin límite. La nota dice una oferta como mucho, y la spec tiene que decirlo con esas palabras para que haya un test que lo compruebe.
- Dejar que el modelo calcule la fecha de la baja o la penalización. Son reglas de dinero: van en código, con constantes de `politicas.md`.
- Mezclar la baja de una clase con la baja del gimnasio en la misma intención.
- Pedir el número de socio antes de atender una urgencia en el centro.
- Rellenar los huecos de la nota sin decirlo. Cada decisión que no viene del cliente se marca para confirmarla con él.
