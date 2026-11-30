# Tema 10 · Día 3 · Ejercicio complementario 1 · Un agente desde cero con specs

Ejercicio complementario 1 del día 3. Para hacerlo después de la clase, con lo visto en «Un agente desde cero, solo con specs». No hace falta escribir código: el resultado son las especificaciones (specs) con las que un asistente de IA podría construir el agente.

> ⏱ **Tiempo estimado:** entre 50 y 60 minutos.

## El encargo

Una cadena de catorce gimnasios en Madrid, Valencia y Sevilla quiere un agente conversacional que atienda a sus socios por WhatsApp. Hoy cuatro personas contestan unos 1.900 mensajes a la semana y no llegan.

En clase visteis el recorrido del starter kit, que va del encargo del cliente a las preguntas, las respuestas y las specs antes de escribir código. Aquí lo repites con otro cliente, en la parte que nadie te da hecha: leer lo que cuenta el cliente y decidir qué specs hacen falta y qué dice cada una. Las preguntas guiadas de abajo te llevan spec a spec.

## Lo que cuenta el cliente

Esta es la nota que envió la directora de operaciones de la cadena. Está escrita como la escribiría un cliente: con todo lo que le parece importante y sin pensar en cómo se construye un agente. Le faltan cosas a propósito.

«Recibimos unos 1.900 mensajes por semana. Más o menos, un 35 % son para reservar o cancelar una clase, un 20 % son dudas de horarios y servicios de cada centro, un 15 % son de la cuota y los recibos, un 10 % son bajas y un 5 % son congelaciones. El resto, de todo un poco.

Tenemos tres cuotas. La Flexible cuesta 49 € al mes y no tiene permanencia. La Anual cuesta 39 € al mes con una permanencia de 12 meses; si alguien se va antes, paga una penalización de dos cuotas. La Joven, para menores de 26 años, cuesta 29 € al mes y no tiene permanencia. Un cambio de cuota vale desde el mes siguiente.

La baja se tiene que pedir antes del día 20 para que no se cobre el mes siguiente. Nos gustaría que el agente intentara retener al socio ofreciéndole congelar la cuota, pero el equipo legal nos recuerda que darse de baja tiene que ser tan fácil como darse de alta: una oferta como mucho, y si dice que no, se tramita.

Se puede congelar la cuota hasta tres meses al año, pagando 5 € al mes. Por lesión es gratis, pero hay que mandar un justificante médico, y ese lo revisa siempre una persona.

Las clases se reservan desde 48 horas antes, y cada una tiene su aforo. Si está llena, hay lista de espera. Se puede cancelar sin penalización hasta dos horas antes. Quien falta tres veces en un mes sin cancelar se queda sin poder reservar durante siete días.

Los recibos devueltos los lleva administración: el agente no debe cobrar nada.

Si alguien escribe diciendo que se ha hecho daño o que se encuentra mal en el centro, queremos que hable con una persona en el momento. El equipo atiende de lunes a viernes de 8:00 a 21:00 y los sábados de 9:00 a 14:00.

Los socios se identifican con el número de socio y la fecha de nacimiento. Hay muchos socios extranjeros en Valencia y en Sevilla, así que queremos español e inglés. Más adelante nos gustaría que también cogiera el teléfono.»

## Qué tienes que conseguir

Tres cosas, en este orden.

1. Contestar las preguntas guiadas de abajo. Cada bloque corresponde a una spec.
2. Hacer la lista de specs del agente del gimnasio: el nombre de cada fichero y, en una línea, qué fija.
3. Escribir completas tres specs: `producto.md`, `politicas.md` y la spec del flujo de baja, `flujos/baja.md`, con al menos tres conversaciones de ejemplo.

Una spec está bien escrita cuando un asistente puede convertir cada regla en un test sin preguntarte nada. Usa como modelo las specs de la rama starter-kit-solucion del repositorio del kit: `git clone -b starter-kit-solucion https://github.com/alamasfu10/ondo-agente.git ondo-solucion`.

## Preguntas guiadas

### Producto (producto.md)

1. ¿Qué hace el agente y qué no hace? Escribe tres cosas que resuelve solo y tres que nunca hace.
2. ¿Cómo sabrá la cadena si el agente funciona? Propón tres cifras que se puedan medir.

### Intenciones (intenciones.md)

3. ¿Qué intenciones tiene que reconocer el agente? Sácalas de los porcentajes de la nota.
4. «Quiero darme de baja de la clase de spinning del jueves» y «Quiero darme de baja» empiezan igual. ¿Qué intención es cada una y qué dato las separa? Busca otros dos casos frontera como este.

### Estado (estado.md)

5. ¿Qué tiene que recordar el agente entre un mensaje y el siguiente de la misma conversación? Piensa en un socio que pide la baja, recibe la oferta de congelar y contesta «¿y cuánto me costaría?».

### Arquitectura (arquitectura.md)

6. ¿Qué decide el modelo y qué decide el código? Clasifica estas decisiones: entender qué quiere el socio, calcular si la baja llega antes del día 20, decidir si toca penalización, ofrecer congelar una sola vez, redactar la respuesta y pasar a una persona.
7. Con tus respuestas, ¿el turno lo debería organizar el código, con un estado explícito, o un agente que decide solo qué herramienta llamar? Escríbelo sin nombrar ninguna librería, como el `arquitectura.md` de la rama starter-kit-solucion.

### Políticas (politicas.md)

8. Haz la lista de todas las reglas con número de la nota: importes, plazos, límites y horarios. Cada una será una constante con nombre en el código.

### Datos simulados (datos.md)

9. ¿Qué socios ficticios necesitas para poder probar cada regla? Por ejemplo, uno con cuota Anual al que le quedan cuatro meses de permanencia. Describe al menos seis, cada uno con la regla que permite probar.

### Herramientas (herramientas.md)

10. ¿Qué herramientas necesita el agente para consultar y cambiar datos? Para cada una: nombre, qué recibe, qué devuelve y qué errores puede dar.

### Flujos (flujos/)

11. ¿Qué flujos tiene el agente? Para el flujo de baja, escribe los pasos en orden y qué dato pide cada uno.

### Escalado (escalado.md)

12. ¿Cuándo pasa el agente a una persona? Separa lo urgente (en el momento) de lo que puede esperar, y di qué pasa fuera del horario del equipo.

### Conversación y canales (conversacion.md, canales.md)

13. ¿Cómo se presenta el agente, en qué idioma contesta y qué cambia si mañana coge el teléfono?

### Evaluación (evaluacion.md)

14. Escribe cinco escenarios para probar el agente con un cliente simulado. Al menos uno tiene que intentar saltarse una regla.

### Lo que falta en la nota

15. La nota deja cosas sin decidir. Escribe al menos cinco preguntas que le harías al cliente antes de construir el agente. Por ejemplo: ¿qué pasa si la baja se pide el mismo día 20?

> ℹ **Para comprobarlo:** si quieres revisar tus specs con un asistente, ponlas en una carpeta `specs/` y pide en modo Ask la revisión del paso 7 de la guía «Agente desde cero». Te dirá qué falta, qué se contradice y qué regla no se puede probar, citando el fichero.

## Entrega

- No es necesario entregar ningún documento.
- Es la última sesión del tema: la actividad no se comentará en clase.
- Se entregará una posible corrección en los materiales de los alumnos.
