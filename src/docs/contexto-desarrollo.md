# Contexto de desarrollo de Netbot

Notas internas consolidadas para mantener pocos archivos. Reutilizar este documento y las guias existentes antes de crear otro Markdown. La estructura final de entrega academica sigue pendiente; no se reorganizan las carpetas existentes.

- [Contexto y procedencia](#contexto)
- [Integraciones de red](#integraciones)
- [Decisiones y continuidad](#continuidad)
- [Gestion de SSID por chat](#ssid)
- [Matriz de evidencia](#evidencias)
- [Organizacion documental](#organizacion)


<a id="contexto"></a>

## Contexto y procedencia

Revisión documental y estática: 29 de octubre de 2026. Referencia consultada: repositorio independiente `diktya-atlas`, commit `6403ab0e1cb72141a3df6b51091a560f89254fd7` (13 de agosto de 2026). Base académica revisada: Netbot en `81c1dfe`, más la propuesta documental de gestión de SSID. No se ejecutó Atlas, no se instalaron sus dependencias ni se consultaron equipos o servicios reales.

### Propósito y separación de desarrollos

Netbot es el desarrollo académico para un caso real. `diktya-atlas` es otro desarrollo del autor para el cliente. Se conserva el conocimiento de interoperabilidad y las lecciones observadas para permitir una implementación propia en Python, sin portar, traducir o incorporar código, pruebas, migraciones, prompts, interfaz o documentos completos del otro producto.

No se trasladan direcciones, dominios operativos, IDs reales, inventarios del cliente, contactos, planos, respaldos ni credenciales. No se abren archivos `.env`, bases, volúmenes o carpetas externas de entrega para completar esta guía. Los nombres de endpoints y campos son referencias de interoperabilidad observadas en el snapshot; no certifican compatibilidad con una versión actual del fabricante.

El contexto documental del otro repositorio no impone reglas a este. La instrucción vigente del usuario es revisar y documentar; no conectar infraestructura ni implementar cambios en esta revisión. Las decisiones e instrucciones de Netbot prevalecen.

### Lectura sugerida

1. [Arquitectura vigente de Netbot](arquitectura-modular.md): qué existe en este repositorio.
2. [Contratos y particularidades de integración](contexto-desarrollo.md#integraciones): UniFi, OPNsense y fuentes intermediarias.
3. [Decisiones y continuidad](contexto-desarrollo.md#continuidad): alcance aceptado, riesgos de diseño y siguiente implementación.
4. [Matriz de evidencia](contexto-desarrollo.md#evidencias): archivos, símbolos y grado de certeza de cada hallazgo.
5. [Gestión de SSID por chat](contexto-desarrollo.md#ssid): comportamiento objetivo, todavía sin ejecutor real.

### Hallazgos que cambian las decisiones

| Asunto | Resultado de la revisión | Implicación para Netbot |
|---|---|---|
| Arquitectura de la referencia | TypeScript/Fastify, Prisma/PostgreSQL, Redis/BullMQ y React/Vite. | Mantener FastAPI/SQLAlchemy/Alembic y módulos ES. No migrar el stack para reutilizar la referencia. |
| UniFi | Hay cliente Integration API de UniFi OS, directo o por Site Manager Connector. | Ya se conoce una familia de API relevante y sus diferencias de transporte; falta fijar la versión/capacidades del entorno académico. |
| Tipo de controlador | Las notas históricas identifican un gateway EFG con UniFi OS. | No asumir un controlador clásico ni inventar la versión de UniFi Network. No demuestra qué equipo/versiones se usarán hoy. |
| Escritura de Wi-Fi | El cliente real solo reasocia una WLAN existente a una red/VLAN existente y ajusta bandas; rechaza creaciones. | Crear SSID y seleccionar AP para nuevos despliegues sigue siendo desarrollo nuevo. |
| OPNsense | El cliente directo de referencia consulta estado y gateways; sus escrituras siguen sin implementar. | No inferir que existe aprovisionamiento del firewall listo para reutilizar. Netbot ya posee su propio monitoreo OPNsense. |
| Nueva decisión del usuario | Elegir VLAN existentes, sin crear VLAN nuevas en OPNsense. | El siguiente bloque crea/modifica SSID y selecciona AP; no incorpora creación de VLAN, DHCP o reglas del firewall. |
| Arquitectura histórica de producción | Las notas más recientes de la referencia prescriben consumir una plataforma intermediaria llamada ATLAS; la migración del código es parcial. | Separar esa topología del cliente del diseño académico; no introducir esa dependencia ni modificar Netbot para cumplirla automáticamente. |
| Aprobación de cambios | Existen UI, reservas y workers, pero las herramientas del modelo pueden encadenar reserva y aplicación. | Mantener una confirmación humana comprobada por API, vinculada al actor y contenido exacto del plan. |
| Pruebas | El flujo de creación desde CSV usa un proveedor simulado que admite más operaciones que el cliente real. | Una prueba verde con mock no prueba creación de SSID en hardware. |
| Invitados | WhatsApp y vouchers se describen como diseño no implementado. | No confundirlos con el QR y recuperación por contacto que sí existen en Netbot. |

### Cómo interpretar estas guías

- **Código observado**: se siguió un símbolo y sus llamadores en el commit indicado. No implica que el camino se ejecute en el despliegue del cliente.
- **Prueba inspeccionada**: se leyó su cobertura y si usa mocks. No se ejecutó la suite de Atlas en esta revisión.
- **Validación histórica declarada**: las notas o comentarios dicen haber probado un caso real. No se reprodujo y no acredita el estado actual.
- **Decisión de Netbot**: procede de la conversación del usuario y del contrato vigente de este repositorio.
- **Recomendación**: requisito o criterio propuesto para una implementación independiente; no es funcionalidad terminada.

Las discrepancias entre README, comentarios antiguos, notas de arquitectura y código se conservan en la matriz. No elegir la afirmación más optimista como inventario funcional ni tratar una restricción escrita en un MD como un bloqueo técnico ya implementado.

### Estado del desarrollo académico

Netbot ya tiene autenticación y roles, asignaciones por red, chat privado persistente, monitoreo OPNsense/mock, tickets, reservas locales CSV y atención temporal sin cuenta con QR y recuperación por contactos administrables. La recuperación requiere la migración `006_network_recipients`; compara un correo o teléfono registrado, sin OTP. La sesión temporal no otorga un rol de usuario.

UniFi, creación/modificación real de SSID, selección aplicada de AP, trabajos durables y compensación siguen pendientes. Esta revisión actualiza documentación, no esas capacidades. No cambiar prompts para que anuncien escrituras antes de implementar y verificar el ejecutor.


<a id="integraciones"></a>

## Integraciones de red

Síntesis propia de la revisión identificada en [conocimiento técnico](contexto-desarrollo.md#contexto). La procedencia y los límites de cada observación están en [la matriz de evidencia](contexto-desarrollo.md#evidencias). No contiene configuración operativa del cliente ni código portado. Todo contrato de fabricante debe contrastarse con la documentación oficial y un laboratorio de la versión objetivo antes de programar escrituras.

### 1. Separar los identificadores

Un sitio de UniFi, una red de UniFi, un Wi-Fi Broadcast, un AP y una VLAN de OPNsense son recursos distintos. El nombre visible del SSID no identifica por sí solo una red ni una WLAN entre sitios. El tag VLAN tampoco identifica por sí solo una interfaz o red entre proveedores.

En UniFi OS el sitio tiene UUID y referencia interna; el cliente de referencia resuelve esa referencia antes de consultar recursos. La red de UniFi tiene su propio ID y etiqueta VLAN. El broadcast referencia la red por ID; el AP se referencia por ID del dispositivo. En Netbot la VLAN OPNsense se identifica actualmente por interfaz padre y tag.

Para un plan propio se requiere una correspondencia explícita: ámbito académico/sitio/evento, sitio del controlador, red UniFi y su VLAN, interfaz padre/tag OPNsense y conjunto de AP. Conservar IDs estables y nombres como etiquetas de presentación. No derivar permisos de un nombre ni asumir que el mismo número en dos sitios representa el mismo recurso. La referencia contiene métodos cuyo argumento de sitio se usa como etiqueta mientras la consulta utiliza el sitio configurado: no reutilizar ese comportamiento como solución multi-sitio.

### 2. Familias de API UniFi

#### Integration API de UniFi OS

La referencia usa autenticación por API key en un encabezado, separada de la sesión clásica por cookie. El camino directo observado tiene prefijo `/proxy/network/integration/v1`. Los sufijos siguientes son relativos a ese prefijo; describen lo visto en el código, no una garantía universal:

| Método y recurso | Uso observado |
|---|---|
| `GET /sites` | Descubrir el sitio y resolver la referencia interna a UUID. |
| `GET /sites/{siteId}/devices` | Inventario de equipos adoptados. |
| `GET /sites/{siteId}/clients` | Clientes y referencia al dispositivo de enlace. |
| `GET /sites/{siteId}/devices/{deviceId}/statistics/latest` | Uptime/heartbeat cuando están disponibles. |
| `GET /sites/{siteId}/networks` | Redes, IDs y etiquetas VLAN. |
| `GET /sites/{siteId}/wifi/broadcasts` | WLAN/SSID y referencias de red/difusión. |
| `GET /sites/{siteId}/wifi/broadcasts/{broadcastId}` | Configuración detallada de un broadcast. |
| `PUT /sites/{siteId}/wifi/broadcasts/{broadcastId}` | Modificar un broadcast existente. |
| `POST /sites/{siteId}/devices/{deviceId}/actions` | Acción de reinicio; no implica que el equipo se recuperó. |
| `GET /pending-devices` | Pendientes de adopción; no están aún dentro del recurso de un sitio. |
| `POST /sites/{siteId}/devices` | Adopción por MAC en el cliente de referencia; no validada físicamente en esta revisión. |

La referencia **no implementa POST para crear broadcast ni crear Network**. Que un fabricante exponga esas operaciones en alguna versión no implica que el desarrollo revisado las implemente. El diseño nuevo de Netbot debe comprobar la superficie de creación, requisitos de seguridad y capacidad de seleccionar AP en el entorno objetivo.

#### Acceso directo y Site Manager Connector

El cliente directo construye rutas bajo el host de la consola y el prefijo anterior. El transporte cloud observado usa la base pública de Site Manager `https://api.ui.com/v1/connector/consoles/{consoleId}` y el sufijo `/network/integration/v1/...`: el conector ya incorpora el proxy y duplicarlo produce rutas incorrectas.

La API key de la consola, la API key de Site Manager y las credenciales de otros productos UniFi son configuraciones de distinto ámbito. No son intercambiables ni se seleccionan automáticamente tras un error. El conector cloud requiere WAN; no cumple por sí solo una operación local sin Internet. Separar transporte, autenticación y modelo de dominio al diseñar un adaptador propio; no copiar el cliente TypeScript.

#### API clásica y otros productos

La referencia conserva un camino clásico de login/cookie para alarmas, con rutas `/api/s/{site}/...`; sus notas advierten que no fue validado contra la misma consola UniFi OS. Un 404 no se arregla automáticamente creando una cuenta ni usando otra key: puede ser ruta, transporte o versión incorrecta. No introducir un fallback automático de autenticación o escrituras a la API clásica.

UniFi Mobility es otro producto y cliente de la referencia, con dispositivos/workspaces y credenciales propios. No sirve como reemplazo de las operaciones Network AP/SSID/VLAN. La API intermediaria ATLAS tampoco es la Integration API del fabricante.

### 3. Formas de respuesta y errores que deben probarse

Los listados observados usan un envoltorio con `data` y metadatos de paginación. Recursos individuales como detalle de broadcast, estadísticas y respuesta PUT se consumen como objetos directos. No aplicar el mismo desempaquetado a todos los endpoints. Las acciones pueden responder sin cuerpo: no intentar parsear JSON de manera incondicional.

La implementación de referencia recorre listados de dispositivos/clientes/redes/broadcasts con `offset`, `limit` y `totalCount`; pide páginas de 200 y corta con página vacía o total alcanzado. Eso es una observación de su contrato, no un límite fijo para toda versión. El listado de sitios no pasa por el mismo paginador. Netbot debe verificar la paginación de **todos** los listados, limitar páginas/elementos y detectar respuestas incoherentes para no ciclar ni truncar silenciosamente.

Probar por separado errores de autenticación, permiso, ruta no disponible, límite de frecuencia, servidor, timeout, TLS, JSON inválido y contenido no conforme. Mantener los errores tipados del cliente Python existente. No seguir redirecciones hacia hosts arbitrarios ni volcar cabeceras/cuerpos con secretos en logs.

### 4. SSID, VLAN, bandas y AP

El overview de un broadcast puede omitir `network` cuando utiliza la red nativa. La referencia acepta tanto ausencia como `NATIVE` y resuelve la VLAN desde la Network por defecto; `SPECIFIC` lleva un `networkId`. Para Netbot, una referencia específica que no aparece en el inventario debe producir estado no resoluble/conflicto, **no** asignarse silenciosamente a la red por defecto. No asumir que la VLAN nativa siempre es 1.

Las frecuencias observadas son valores numéricos como 2.4, 5 y 6, distintos de las etiquetas de presentación. Preservar bandas desconocidas como no soportadas en vez de convertir cualquier número distinto de 2.4/5 a 6. Algunos tipos de broadcast no incluyen la lista de frecuencias.

El filtro de difusión observado distingue:

- Sin filtro o filtro nulo: todos los equipos capaces de actuar como AP.
- `DEVICES`: lista explícita de IDs de dispositivo.
- `DEVICE_TAGS`: requiere resolver tags/grupos. La referencia no lo resuelve y no puede dar una lista completa de AP en ese caso.

Un conjunto de AP no resuelto no equivale a difusión vacía ni autoriza a difundir en todos. Netbot debe mostrar selección explícita, rechazar recursos fuera de ámbito y verificar el conjunto exacto tras ejecutar. No ampliar automáticamente un plan que no especifica AP. Asociar un AP a un punto de un plano tampoco configura difusión en el controlador.

### 5. Escrituras y conservación de seguridad

La reasignación real observada busca un broadcast y una Network existentes, lee el detalle completo y realiza un PUT conservando la configuración de seguridad y el resto de atributos, cambiando solo referencia de red y bandas. En ese contrato PUT no se trata como PATCH.

Lecciones para una implementación independiente:

- Preparar el cambio a partir del esquema soportado de la versión objetivo. Confirmar qué campos son de solo lectura y qué devuelve el controlador censurado; no reenviar indiscriminadamente todo un JSON ni sustituir una clave por una máscara.
- No convertir un SSID protegido en abierto para suplir datos faltantes. Para nuevas WLAN definir perfil de seguridad y referencia a secretos mediante formulario protegido.
- No enviar detalle completo de seguridad al LLM, al historial o a la auditoría. El adaptador usa secretos en el servidor; el resto recibe DTO mínimos.
- Distinguir éxito de escritura, configuración releída, despliegue a AP y prueba de conectividad. Son evidencias diferentes.
- Reconciliar un timeout de escritura antes de repetirlo; no crear duplicados ni deshacer un cambio de otro actor.

El worker de referencia relee VLAN/bandas y ensaya restaurar la configuración anterior. Su comprobación no cubre la selección de AP, toda la seguridad ni el camino de conectividad; para nuevas creaciones tampoco tiene un estado anterior al cual volver. Netbot necesita su propia definición de verificación y compensación por operación.

### 6. Inventario y telemetría

La referencia combina equipos, clientes por `uplinkDeviceId`, broadcasts y estadísticas por equipo. Una consulta de estadísticas fallida no invalida todo el inventario. Hay un costo N+1 que debe limitarse y cachearse según antigüedad tolerable.

No todos los equipos exponen features suficientes para clasificar su tipo; las notas señalan excepciones de gateways y UPS. Clasificación incierta debe quedar desconocida, sin habilitar acciones peligrosas por inferencia del modelo. No todos los endpoints exponen señal/RSSI. La ausencia no se representa como 0 dBm.

No usar la hora de consulta como si fuera el último heartbeat del equipo. Conservar `checked_at`, observación remota, fuente, antigüedad, incidencias y si los datos son simulados. Si un proveedor no expone clientes por AP o sus SSID, entregar desconocido/no soportado en vez de cero/lista vacía con apariencia de dato medido.

### 7. OPNsense

La autenticación directa observada usa HTTP Basic con API key y API secret; no usa la API key ni el login de UniFi. Los métodos directos del snapshot consultan:

- `/api/diagnostics/system/systeminformation` para información del sistema.
- `/api/routes/gateway/status` para estados de gateways y alertas derivadas.

Netbot usa su propio adaptador y una variante `/api/diagnostics/system/system_information`, además de recursos, interfaces, VLAN, DHCP y firewall. La diferencia de nombres se registra como compatibilidad a verificar, no como autorización para reemplazar rutas sin probar la versión. Conservar la recolección parcial y clasificación 401/403/404/timeout/TLS existente en Python. El cliente directo de la referencia no configura timeout en su petición OPNsense: no trasladar esa omisión.

La lógica de gateways de referencia trata `none` como saludable y ciertos valores de caída como críticos; las notas dicen haber observado en vivo el caso sano, no todos los degradados. Un estado no reconocido no se debe interpretar como sano ni una indisponibilidad de la API como caída física confirmada.

El cliente OPNsense de referencia reutiliza una interfaz orientada a WLAN y deja escrituras sin implementar. Netbot debe mantener contratos específicos: monitoreo, inventario VLAN y aprovisionamiento Wi-Fi no son una sola interfaz. El alcance confirmado es **usar VLAN existentes**. No agregar endpoints de creación de VLAN, DHCP, NAT o firewall en este bloque.

Una pareja HA no se certifica consultando solo un miembro, ni una segunda URL acredita redundancia si termina en el mismo backend. Sincronización CARP/configuración, transporte de administración y operación de una app son planos distintos. No inventar instrucciones de dual-write ni de recuperación para la infraestructura del cliente.

### 8. Plataforma intermediaria de referencia

Las notas de agosto describen una plataforma distinta llamada ATLAS y el repositorio de aplicación renombrado conceptualmente a ARGOS. No confundir esos nombres con Netbot académico. El código monitoriza inventario y estado de los firewalls por el cliente intermediario; otros caminos aún usan UniFi directamente. La prescripción documental de no consultar equipos directamente no está aplicada uniformemente en el snapshot.

El cliente intermediario agrupa salud/versiones, estado de componentes, inventario, eventos/alertas/historial, telemetría/RF, energía, clientes, tráfico y búsqueda. No hay escritura de infraestructura en ese cliente. No se dispone aquí del contrato externo completo referido por sus notas y no se buscó fuera del repositorio.

Lecciones generales, sin adoptar ese servicio como dependencia:

- Validar semántica del cuerpo: HTTP 200 con `ok:false` no es dato sano.
- Separar degradación parcial de ausencia completa. No perder los fallos por componente.
- Asignar timeouts según operación: la referencia distingue consultas rápidas de energía o virtualización lentas. Son presupuestos históricos, no SLO universales.
- No usar nombres renombrables como IDs de equipos. El intermediario revisado no aporta una identidad inmutable completa y el normalizador documenta duplicados tras renombrar.
- No usar un recuento agregado como prueba de coherencia HA; validar el indicador/contrato correspondiente y las versiones históricas de los detalles.
- Preservar cero, falso, ausencia y vacío como valores diferentes. Un default por verdad/falsedad puede ocultar el peor estado.
- Una respuesta truncada sin cursor de eventos no representa necesariamente toda la ventana histórica; mostrar los límites y la cobertura temporal.
- No importar el HTTP sin autenticación de ese segmento privado como política para el sistema académico.

La decisión de proveedor para Netbot debe quedar en un ADR propio, con seguridad, capacidades y laboratorio definidos. Esta revisión no conecta ni incorpora la API intermediaria del cliente.


<a id="continuidad"></a>

## Decisiones y continuidad

Decisiones y recomendaciones para implementar con diseño propio. Contexto y procedencia: [síntesis de la revisión](contexto-desarrollo.md#contexto), [contratos observados](contexto-desarrollo.md#integraciones) y [matriz de evidencia](contexto-desarrollo.md#evidencias). Este documento no habilita operaciones sobre infraestructura real.

### Decisiones ya tomadas para Netbot

Confirmación adicional del usuario el 29 de octubre de 2026: se utilizará la API oficial de UniFi con una API key generada desde su portal. Administrador y técnico deben poder **crear SSID nuevos tanto por carga CSV como por chat**, elegir AP específicos y asociar VLAN existentes. No limitar el alcance a modificar WLAN ya creadas por las limitaciones del cliente Atlas revisado. El formulario/lote y el chat deben compartir las mismas validaciones, confirmación y ejecución.

«Portal de UniFi» identifica dónde se administra/genera la clave, pero aún no fija si su ámbito es la consola Network local o Site Manager ni cuál es la URL de conexión. Confirmar ese ámbito y la versión/documentación del controlador antes de seleccionar transporte. No usar ni pedir la clave en conversación o Markdown.

1. Conservar el monolito modular Python/FastAPI, SQLAlchemy/Alembic y frontend ES. No migrar a TypeScript, React, Prisma o BullMQ para reproducir el producto de referencia.
2. Técnico/operador y administrador deben poder solicitar creación/modificación de SSID, elegir AP explícitos y asociar una **VLAN existente**. Crear VLAN nuevas, DHCP, NAT y reglas OPNsense queda fuera de este bloque.
3. Permisos más asignaciones por recurso, no solo rol. Hace falta definir ámbito de aprovisionamiento para nuevas redes, además de las asignaciones a redes ya existentes.
4. Chat consulta/prepara; API confirma el plan exacto; ejecutor durable aplica y verifica. Una herramienta del LLM no confirma ni encola por su cuenta una operación aprobada supuestamente «en la conversación».
5. Carga CSV y cambios posteriores deben compartir el mismo motor de planes, conservando la distinción entre reservas locales y despliegues. No alterar automáticamente el contrato CSV actual para adoptar las columnas del otro desarrollo.
6. Invitado mantiene sesión temporal sin cuenta y recuperación por correo o teléfono registrado, fuera del LLM. No recibe inventario técnico ni permiso de cambio por conocer el contacto. La comparación no es OTP, voucher ni credencial única de red.
7. La revisión de Atlas se limita a conocimiento y MD. No se conectan servicios reales, no se modifica el repositorio del cliente y no se incorporan dependencias hacia él.

### Qué ya está y qué debe construirse

| Área | Implementado en Netbot | Trabajo siguiente |
|---|---|---|
| Identidad y ámbitos | Roles, usuario activo, asignaciones por red y chat privado con historial del servidor. | Ámbito explícito sitio/evento/AP/VLAN para crear nuevas redes y reautorizar trabajos pendientes. |
| UniFi | Adaptador propio de solo lectura para inventario y alertas; sin validar contra equipos reales. | Contrato de aprovisionamiento, implementación de laboratorio y matriz de capacidades por versión. |
| OPNsense | Monitoreo e inventario VLAN con proveedor mock/real, errores tipados y datos parciales. | Correspondencia autorizada con Networks UniFi existentes; no crear VLAN ni reemplazar el cliente por el stub de referencia. |
| CSV | Validación, vistas previas privadas, confirmación y reservas locales, migración 005. | Preparar despliegues sobre filas/reservas elegidas, con seguridad/AP explícitos y resultados por operación. |
| Plan individual | Diseño en `contexto-desarrollo.md#ssid`. | Propuesta tipada, baseline completo, versión, vencimiento y confirmación vinculada al actor. |
| Trabajos | Sin ejecutor durable de aprovisionamiento. | Persistencia, idempotencia, control de concurrencia, recuperación tras reinicio y conciliación. |
| Wi-Fi de clientes | Referencias a secretos, acceso protegido, QR, registro de destinatarios y atención temporal; migración 006. | Conectar el resultado del futuro despliegue al inventario y referencia del secreto sin revelar claves al modelo. |
| Historial de disponibilidad | Métricas/cache/historial de tráfico del monitoreo vigente. | Si se agrega disponibilidad persistente, diferenciar periodos sin observación y falta de muestreo de caída confirmada. |

### ADR que falta antes del adaptador real

Registrar en un documento de decisión propio:

- Versión exacta de UniFi Network, tipo de consola y capacidades de su API para crear WLAN y seleccionar AP. El snapshot aclara que la referencia usó UniFi OS/EFG; no fija la versión del laboratorio o despliegue académico.
- API oficial UniFi con API key del portal, según confirmación del usuario. Precisar si corresponde a Network local o Site Manager y su URL base; no asumir una API intermediaria ATLAS ni trasladar las reglas de topología del cliente a Netbot.
- Autenticación con permisos mínimos, CA/TLS y transporte. Los secretos se suministran por un canal de entorno protegido; no se piden ni se guardan en MD.
- Identidad estable de sitios/AP/redes y correspondencia VLAN OPNsense↔Network UniFi. Cómo se asignan esos recursos a técnico/evento sin otorgar todo un sitio implícitamente.
- Perfil de seguridad soportado para nuevas WLAN y gestión del secreto en el servidor. No degradar a red abierta por faltar configuración.
- Evidencia necesaria para afirmar «configurado», «difundido por AP» y «conectividad verificada». Definir qué no puede observar el proveedor.

Registrar «no soportado/no disponible» cuando falte un contrato, no inventar endpoints. Validar con documentación oficial de la versión y respuestas de laboratorio anonimizadas; no reutilizar fixtures ni capturas privadas de Atlas.

### Ejecución propia: requisitos de aceptación

#### Plan y confirmación

El servidor prepara una representación inmutable o versionada de la operación, actor, ámbito, origen CSV opcional, recursos afectados, estado remoto previo y propuesta. La interfaz muestra diferencias y AP concretos. Cambiar SSID, red/VLAN, AP, seguridad o baseline invalida la aprobación anterior.

El backend verifica permiso y propiedad/ámbito al emitir el plan, confirmar y ejecutar, también después de esperas externas. No aceptar identidad/rol/historial del navegador o modelo como autorización. Invitados, clientes y visores reciben denegación aunque invoquen directamente la API.

#### Persistencia y concurrencia

El registro durable debe permitir distinguir preparado, confirmado, pendiente, ejecutando, completado, fallido y resultado incierto/pendiente de conciliación. No prometer una transacción atómica entre la base y los equipos. Vincular la confirmación a un ID de trabajo/idempotencia único para evitar duplicados cuando se reintenta una solicitud.

Serializar según todos los recursos que entren en conflicto: una exclusión por VLAN destino no protege dos operaciones concurrentes sobre el mismo SSID. Comprobar versión/baseline de los atributos relevantes, no solo tag VLAN. Al introducir múltiples sitios, diseñar claves e índices con sitio/identidad de recurso; no copiar una unicidad por todos los estados que impida conservar varias operaciones históricas.

Los límites de lock, reintentos y tiempo se dimensionan por operación. Perder el lock o recibir timeout tras enviar una escritura no permite repetir o revertir a ciegas. Conciliar el estado remoto y dejar trazabilidad. No convertir el muestreo en memoria de FastAPI en una cola «durable» por cambiarle el nombre.

#### Verificación y compensación

Releer los atributos afectados y verificar AP exactos, red/VLAN y seguridad soportada. Distinguir convergencia tardía de fallo definitivo con una espera acotada. La respuesta inmediata del PUT no es la única evidencia.

Si se modifica un recurso existente, conservar los datos necesarios para restaurarlo sin secretos en logs ni sobrescribir cambios ajenos. Si se crea uno nuevo, compensar únicamente lo creado por ese trabajo y cuando se pueda demostrar su propiedad/uso; no eliminar recursos preexistentes o compartidos. Resultado parcial o incierto debe producir un estado visible y una incidencia, no un éxito genérico.

### Pruebas que deben preceder a hardware real

- Contratos con listado/detalle/acción, paginación completa, nulos/ausentes, VLAN nativa y específica, filtros AP/tags y respuestas semánticamente fallidas.
- Configuración: booleans explícitos, HTTPS/CA, transporte directo/conector y credenciales de ámbito incorrecto. Conservar timeout y clasificación de errores del cliente Python.
- Accesos cruzados entre clientes/técnicos/sitios, modificación de IDs, revocación tras confirmación y después de esperas externas.
- El modelo intenta reservar/aplicar sin confirmación; la API y el ejecutor lo impiden. No simular la aprobación llamando directamente al worker y contar eso como prueba del gate humano.
- Cambios simultáneos al mismo SSID y VLAN; confirmaciones duplicadas; reinicio entre escritura y persistencia; timeout de resultado incierto; compensación fallida.
- Mock fiel a capacidades: si el proveedor real no crea WLAN, el mock no debe convertir esa ausencia en un caso de éxito operacional. Separar pruebas de dominio, contrato HTTP y laboratorio.
- Secretos ausentes del prompt, resultados, auditoría, historial y almacenamiento del navegador; seguridad existente preservada y ninguna conversión implícita a abierto.
- Cambios individuales después del CSV conservan filas y configuraciones ajenas. Los resultados del lote explican lo parcial.

Los servicios y credenciales de prueba deben estar aislados de producción. El setup de la referencia documenta una contaminación histórica de la base real antes de introducir un cambio de nombre de base e índice Redis. No ejecutar suites externas ni asumir que cambiar un sufijo convierte el host/credencial del cliente en un laboratorio seguro. En Netbot conservar las fixtures aisladas actuales y añadir infraestructura de pruebas propia cuando se incorporen colas/adaptadores.

### Lecciones operativas que conviene conservar sin copiar el producto

**Operación sin WAN.** Las funciones locales de consulta/recuperación no deberían caerse porque OpenRouter o un canal de notificación no responde. Preparar degradación explícita, datos con antigüedad visible y artefactos disponibles localmente. El conector cloud y el LLM externo son dependencias WAN distintas. No habilitar escrituras con inventario vencido por estar offline.

**Notificaciones.** Separar auditoría persistida de entrega externa. Un email stub, canal sin configurar o fallo parcial no significa «notificado». Si se implementan canales, registrar entrega/reintento y limitar datos al destinatario autorizado. Los detalles históricos de precios/proveedores de mensajería deben revisarse de nuevo antes de usarse; esta extracción no los adopta.

**Disponibilidad.** Una foto actual no prueba todo un periodo. Mantener línea de tiempo, cobertura de observación y estado desconocido. No rellenar silencios ilimitados como online por el último evento ni contar todo el tiempo previo al primer registro como offline.

**Planos.** Recinto, evento y zona tienen identidades y escalas independientes. Colocar un AP en un plano es planificación, no adopción ni configuración UniFi. Una estimación geométrica debe etiquetarse como estimación, sin presentarla como señal RF medida.

**Auto-remediación.** Queda fuera del bloque SSID solicitado. Si se diseña después, requerirá política explícita, equipos autorizados, límites, cooldown desde el intento y distinción entre recuperación espontánea y efecto del comando. No habilitar reinicios o readopción automática al incorporar un adaptador.

**Sesiones y tiempo real.** Mantener la renovación compartida y aislamiento de sesión existentes. No adoptar el historial cliente del otro producto. Si se agrega WebSocket, autenticar, filtrar por ámbito y revocar suscripciones; Redis pub/sub y botones ocultos no sustituyen autorización. Una migración futura a cookies requiere diseño propio de CSRF/CORS, no copiar solo una parte del flujo.

**Despliegue.** Respaldar base y archivos persistidos, y ensayar restauración en un entorno aislado. Un script/volumen existente no prueba recuperación. No ejecutar los scripts de despliegue de la referencia ni heredar sus hosts, DNS, overlays, identidades o reglas de rescate.

### Orden de continuación

1. Resolver el ADR de proveedor/laboratorio y capacidades por versión. La elección de VLAN **ya está resuelta**: existentes.
2. Diseñar autorización por ámbito y DTO mínimos de inventario. Agregar migraciones nuevas solo cuando se implemente el contrato.
3. Implementar plan/propuesta y su confirmación HTTP, compartidos por chat y filas CSV.
4. Implementar trabajos persistentes e idempotencia, primero con simulación etiquetada y pruebas de fallos.
5. Implementar adaptador propio de la API acordada y pruebas de contrato de laboratorio.
6. Conectar la selección AP/VLAN/seguridad en la interfaz y herramientas de consulta/propuesta; actualizar la política de chat al existir la capacidad.
7. Validar creación, modificación y compensación en laboratorio; después evaluar el despliegue real por su proceso separado.

No cambiar el estado «pendiente» de estas operaciones a «implementado» por completar solamente documentación, mocks, una herramienta de propuesta o una prueba de lectura.


<a id="ssid"></a>

## Gestion de SSID por chat

Estado: alcance solicitado y diseño de implementación; todavía no implementado. Fecha: 29 de octubre de 2026. Esta guía no convierte las reservas CSV actuales en despliegues reales.

Actualización tras revisar el otro desarrollo: consultar [contexto de integración](contexto-desarrollo.md#integraciones) y [continuidad](contexto-desarrollo.md#continuidad). El usuario confirmó **elegir VLAN existentes**; no crear VLAN nuevas en OPNsense. La referencia aporta un cliente UniFi OS/EFG histórico y reasignación de WLAN existentes, no una implementación de creación de SSID o selección aplicada de AP para portar.

### Comportamiento esperado

Técnicos, operadores y administradores deben poder solicitar nuevos SSID y modificar su distribución después de la carga inicial. La carga CSV no será un requisito para cada cambio posterior: las operaciones individuales usarán el mismo plan, autorización y mecanismo de ejecución que los lotes.

La carga CSV inicial también debe permitir **crear SSID nuevos** para administrador y técnico dentro de sus recursos autorizados. Es un objetivo pendiente: el contrato implementado de CSV continúa restringido a admin y a reservas locales hasta que se desarrollen y prueben los permisos por recurso y el aprovisionamiento común. No habilitarlo solamente cambiando un botón o una política de prompt.

Ejemplo: «Crea Feria-Clientes en los AP Hall y Sala Norte, usando la VLAN 120 del evento Feria». Netbot consulta el inventario autorizado, solicita los datos faltantes y muestra una propuesta con el sitio, evento, nombre del SSID, VLAN exacta, AP seleccionados y perfil de seguridad. El usuario confirma la propuesta desde la interfaz. La respuesta final distingue confirmación, ejecución y verificación.

También debe admitir cambiar los AP de un SSID existente o cambiar su asociación de VLAN, mostrando la configuración anterior y la propuesta. No debe cambiar contraseñas, otros SSID ni la configuración global del AP como efecto implícito.

### Roles y ámbito

| Perfil | Capacidad objetivo |
|---|---|
| Invitado | Orientación, recuperación de su QR y portal abierto; sin inventario técnico ni cambios. |
| Cliente | Soporte y acceso a sus redes asignadas; sin operaciones de infraestructura. |
| Visor | Consulta; sin propuestas ejecutables ni confirmación. |
| Técnico / operador | Consultar inventario y solicitar, confirmar y seguir cambios dentro de sus recursos autorizados. |
| Administrador | Operaciones técnicas en los ámbitos administrados y gestión de asignaciones. No recibe acceso a conversaciones privadas de terceros. |

No basta con añadir `changes:execute` al técnico. Antes de permitir nuevas redes se requiere una asignación explícita de ámbito de aprovisionamiento (sitio/evento) y los AP/VLAN autorizados. Las asignaciones actuales por red no otorgan automáticamente control sobre todo un sitio ni sobre todos los SSID de un AP compartido. La ausencia de una asignación deniega el recurso.

La política debe filtrar el inventario antes de enviarlo al modelo y comprobar actor activo, permisos y recursos al consultar, preparar, confirmar y ejecutar. Una revocación debe impedir un trabajo aún no ejecutado. Los nombres aportados en texto no son identificadores autorizados.

### Selección de recursos y datos del plan

- Tipo de operación: crear SSID o actualizar la asociación de VLAN/AP de uno existente.
- Sitio y evento autorizados, mediante IDs resueltos por el servidor.
- SSID nuevo o ID del SSID existente; nombres ambiguos requieren selección explícita.
- VLAN seleccionada por identidad de red del controlador, etiqueta y correspondencia con la interfaz/VLAN del firewall. El número de VLAN por sí solo no basta entre sitios.
- Lista explícita de AP. No usar «todos» como valor por defecto ni permitir AP de otro ámbito.
- Perfil de seguridad y referencia autorizada al secreto. Las contraseñas se reciben en un formulario protegido, nunca en chat, herramientas, historial ni auditoría.
- Motivo, relación opcional con una fila CSV/reserva confirmada y versión de la configuración de origen.
- Fuente del inventario, instante de lectura, vencimiento del plan y marca de simulación cuando corresponda.

El plan debe comprobar existencia de AP/red, compatibilidad de seguridad, límites del SSID, duplicados y conflictos con cambios pendientes. La conectividad VLAN entre AP, switches y gateway debe verificarse cuando exista telemetría suficiente. No asumirla por el mero hecho de que la VLAN figure en un inventario.

### Flujo compartido de cambios individuales y CSV

1. Consultar inventario y recursos permitidos en el controlador.
2. Preparar una propuesta tipada, sin escrituras de infraestructura ni commits desde herramientas del LLM.
3. Presentar el detalle y diferencias para revisión. Confirmar corresponde a una solicitud API explícita, vinculada al actor, la versión y el contenido exacto del plan.
4. Persistir un trabajo durable e idempotente con su plan aprobado y estado. Revalidar inventario y permisos; si cambió el plan o la configuración, pedir una nueva revisión.
5. Ejecutar mediante un adaptador de la versión de UniFi objetivo. Registrar identificadores externos y cada transición sin secretos.
6. Consultar al controlador y verificar la asociación SSID/red/VLAN y el conjunto exacto de AP. Una respuesta HTTP satisfactoria no equivale a verificación del despliegue ni prueba acceso a Internet.
7. Entregar un resultado verificable: completado, fallido, parcialmente aplicado o pendiente de conciliación. Si falla, compensar únicamente recursos creados por ese trabajo o restaurar la configuración anterior cuando sea seguro; no borrar redes preexistentes o compartidas.

Un reinicio del proceso no debe perder el trabajo ni repetir a ciegas una escritura cuyo resultado sea incierto. Las operaciones dudosas se concilian consultando el controlador antes de reintentar. Los trabajos sobre un mismo SSID o recurso incompatible deben tener control de concurrencia.

Las reservas CSV existentes se mantienen como antecedente local. Una reserva no se marca como «SSID desplegado». El resultado del aprovisionamiento se registra aparte y por operación, conservando los fallos parciales de un lote.

### Integración del chat y de la interfaz

Herramientas objetivo: consultar AP/VLAN/SSID autorizados, preparar creación o modificación y consultar el estado de trabajos propios/autorizados. No exponer herramientas de escritura directa al modelo.

La interfaz presenta una tarjeta de propuesta con AP, VLAN, seguridad y diferencias; permite confirmar o cancelar. Un panel conserva el seguimiento del trabajo después de recargar. La selección de AP y VLAN también debe estar disponible con controles del formulario para resolver ambigüedades del lenguaje natural. Las respuestas tardías de otra sesión o conversación se descartan.

La política del técnico y del administrador se actualizará cuando existan esas herramientas. Hasta entonces el asistente debe seguir indicando que la ejecución no está habilitada, evitando prometer una capacidad que no tiene.

### Decisiones de integración pendientes

1. Versión exacta de UniFi Network, tipo de controlador y API disponible. Con ello se fija el contrato del adaptador y se valida la selección individual/grupal de AP.
2. Correspondencia de inventario: identificar cómo se relacionan las VLAN existentes de OPNsense con las Networks UniFi del sitio. La elección de usar VLAN existentes ya está confirmada; creación de VLAN, DHCP, firewall y direccionamiento nuevo queda fuera de este bloque.

No se usarán claves ni se modificarán equipos reales para resolver estas decisiones. El proveedor simulado debe identificarse como simulación y no sustituye la validación contra el controlador objetivo.

### Criterios de aceptación

- Un técnico autorizado crea un plan de SSID sobre AP y VLAN de su ámbito y lo confirma; invitados, clientes y visores no pueden hacerlo ni manipulando la API.
- AP/VLAN/SSID ajenos son rechazados antes de cualquier escritura y no aparecen en el contexto del modelo.
- La selección de AP es exacta: no se amplía automáticamente a todo el sitio.
- Una modificación muestra y valida la versión anterior; un plan vencido o alterado no se ejecuta.
- Reintentar la confirmación o reiniciar un worker no duplica SSID ni repite escrituras inciertas.
- Revocar permisos o recursos bloquea los trabajos pendientes.
- Fallos parciales, verificación y compensación conservan la trazabilidad y los recursos preexistentes.
- Un cambio individual posterior al CSV no obliga a volver a cargar todo el archivo ni modifica filas ajenas.
- Los secretos nunca aparecen en prompts, historial, respuestas de herramientas, logs ni auditoría.

### Referencias

La guía oficial [Creating UniFi WiFi SSIDs](https://help.ui.com/hc/en-us/articles/26136823938583-Creating-UniFi-WiFi-SSIDs) describe asociar el SSID a una red y elegir AP específicos o grupos; también exige permitir la VLAN en los puertos entre los AP y el gateway. La [referencia de ajustes Wi-Fi](https://help.ui.com/hc/en-us/articles/32065480092951-UniFi-WiFi-SSID-and-AP-Settings-Overview) distingue difusión por todos los AP, selección específica y grupos. Estos conceptos funcionales no reemplazan el contrato de la API de la versión instalada.


<a id="evidencias"></a>

## Matriz de evidencia

Snapshot: `diktya-atlas@6403ab0e1cb72141a3df6b51091a560f89254fd7`. Las rutas de esta matriz son relativas a **ese repositorio**, no a Netbot. Son localizadores para revisar procedencia; Netbot no debe importar archivos de allí ni depender de que esté disponible al ejecutar o probar. Revisión estática del 29 de octubre de 2026. No se corrieron sus pruebas, workers, servidor, seeds, migraciones ni llamadas de red.

Clasificación: **C** código seguido hasta su llamador; **T** contenido de pruebas inspeccionado; **H** afirmación histórica de documentación/comentarios, no reproducida; **D** decisión explícita del usuario para Netbot; **R** recomendación derivada, no capacidad implementada.

### Integraciones y arquitectura

| ID | Evidencia y conclusión acotada | Tipo | Localizador en la referencia |
|---|---|---|---|
| E01 | Monorepo TypeScript: Fastify, Prisma, PostgreSQL, Redis/BullMQ; frontend React/Vite. Los manifiestos declaran paquetes, no demuestran despliegue sano. | C | `package.json`, `pnpm-workspace.yaml`, `apps/backend/package.json`, `apps/frontend/package.json` |
| E02 | Se distinguen Integration API, sesión clásica y transporte cloud. Construcción directa/conector y normalización de prefijo. | C/T | `apps/backend/src/integrations/unifiOs/client.ts`: `direct`, `viaConnector`, `resolvePath`, `stripProxyPrefix`; `apps/backend/test/unifiOsClient.connector.test.ts` |
| E03 | Operaciones de listado paginado; detalle y PUT directos; acciones sin cuerpo. El sitio tiene un camino de lectura diferente. | C | `apps/backend/src/integrations/unifiOs/client.ts`: `requestJson`, `request`, `requestVoid`, `requestAllPages`, `listSites` |
| E04 | El sitio configurado se resuelve por `internalReference`; el UUID queda cacheado. Pasar otro `sitio` a ciertos métodos no selecciona por sí mismo otro sitio remoto. | C/R | `apps/backend/src/integrations/unifiOs/client.ts`: `resolveSiteId`; `apps/backend/src/integrations/unifi/liveClient.ts`: `getIntegrationSiteId`, `listNodes`, `listWifiNetworks` |
| E05 | El cliente combina devices, clientes, broadcasts y estadísticas; tolera fallo de estadísticas por equipo. | C/T | `apps/backend/src/integrations/unifi/liveClient.ts`: `listNodes`; `apps/backend/test/unifiLiveClient.integrationApi.test.ts` |
| E06 | El enlace broadcast→Network resuelve la VLAN; red nativa puede omitir el campo. Features/estados/bandas requieren normalización. Hay defaults del origen que no conviene usar para datos no resolubles. | C/T/H | `apps/backend/src/integrations/unifi/normalize.ts`; `apps/backend/src/integrations/unifiOs/client.ts`: tipos de broadcast; `apps/backend/test/normalize.test.ts` |
| E07 | La difusión individual usa `DEVICES`; los tags no se resuelven. No hay operación para seleccionar nuevos AP en el contrato de escritura de alto nivel revisado. | C | `apps/backend/src/integrations/unifiOs/client.ts`: `UnifiOsBroadcastingDeviceFilter`; `apps/backend/src/integrations/unifi/liveClient.ts`: `listNodes`, `writeWifiNetwork`; `apps/backend/src/integrations/unifi/client.ts`: `WriteWifiNetworkInput` |
| E08 | Escritura real limitada a WLAN y Network existentes. Lee detalle completo y cambia red/bandas. Crear cualquiera de esos recursos produce rechazo explícito. | C/T | `apps/backend/src/integrations/unifi/liveClient.ts`: `writeWifiNetwork`; `apps/backend/src/integrations/unifi/client.ts`: error de operación no soportada; `apps/backend/test/unifiLiveClient.integrationApi.test.ts` |
| E09 | Reinicio usa acción por ID; adopción por MAC tiene implementación pero no se acredita conservación de configuración en hardware. | C/T/H | `apps/backend/src/integrations/unifiOs/client.ts`: `executeDeviceAction`, `adoptDevice`, `listPendingDevices`; `apps/backend/src/services/autoRemediation.service.ts`; pruebas del cliente Integration API |
| E10 | Alarmas siguen un camino clásico no validado según comentarios; no constituyen una integración universal probada. | C/H | `apps/backend/src/integrations/unifi/liveClient.ts`: `login`, `request`, `listAlerts` |
| E11 | OPNsense directo usa Basic key/secret y consulta sistema/gateways. Escrituras, Wi-Fi y reboot lanzan no implementado. La petición directa no configura timeout. | C | `apps/backend/src/integrations/opnsense/client.ts`; `apps/backend/src/integrations/opnsense/liveClient.ts`: `request`, `listNodes`, `listAlerts`, métodos no implementados |
| E12 | La fuente declara validación de lectura en una consola UniFi OS/EFG y un firewall, en fechas históricas. No se reproduce ni se establece la versión actual de Network. | H | `Atlas/OPNsense y UniFi.md`; `Atlas/Infraestructura Real.md`; comentarios de clientes live |
| E13 | La arquitectura posterior prescribe consumir ATLAS. Las notas también reconocen rutas directas aún pendientes de migrar; es una transición parcial. | H/C | `Atlas/ARGOS Arquitectura y Entrega 2026-08-10.md`; `Atlas/ATLAS — Rutas faltantes para ARGOS.md`; `apps/backend/src/workers/worker-monitor.ts`; `apps/backend/src/services/network.service.ts` |
| E14 | Inventario y estado del firewall consumen el intermediario; diagnóstico, listado Wi-Fi y otros flujos conservan dependencias directas UniFi. | C | `apps/backend/src/services/opnsense.service.ts`; `apps/backend/src/workers/worker-monitor.ts`; `apps/backend/src/services/network.service.ts`; `apps/backend/src/workers/remediation.logic.ts` |
| E15 | El cliente intermediario tiene lecturas por familias, headers inyectables y timeouts diferenciados; no controla infraestructura. | C/T | `apps/backend/src/integrations/atlas/client.ts`; `apps/backend/src/integrations/atlas/types.ts`; `apps/backend/test/atlasClient.test.ts` |
| E16 | HTTP 200 puede contener `ok:false`. HA y detalles históricos cambian de forma. Se requieren validación semántica y soporte de variantes documentadas. | C/T/H | `apps/backend/src/integrations/atlas/types.ts`; `apps/backend/src/integrations/atlas/normalize.ts`; `apps/backend/test/atlasNormalize.test.ts`; nota de arquitectura del 10 de agosto |
| E17 | El intermediario no ofrece identidad inmutable completa ni métricas por AP equivalentes; el normalizador usa nombre, cero/lista vacía y hora actual en algunos campos. | C/H/R | `apps/backend/src/integrations/atlas/normalize.ts`: `atlasEquipoToNetworkNode`; nota de arquitectura del 10 de agosto. Netbot debe representar explícitamente desconocido y diferenciar timestamps. |
| E18 | Existen clientes separados para Mobility, Site Manager y Proxmox. No implican permisos ni capacidades equivalentes a Network. | C | `apps/backend/src/integrations/mobility/client.ts`; `apps/backend/src/integrations/siteManager/client.ts`; `apps/backend/src/integrations/proxmox/client.ts` |

### Cambios, chat y seguridad

| ID | Evidencia y conclusión acotada | Tipo | Localizador en la referencia |
|---|---|---|---|
| E19 | El CSV de referencia tiene otro contrato; genera diff y planes temporales. La detección de «sin cambios» compara VLAN, no todos los atributos operativos. | C | `packages/shared/src/vlan.ts`; `apps/backend/src/services/csvIngestion.service.ts`; `apps/backend/src/services/planDiff.service.ts` |
| E20 | Reservas se persisten y la aplicación encola trabajos con reintentos. Existe snapshot del plan, pero eso por sí solo no prueba propiedad, aprobación o reautorización al ejecutar. | C/R | `apps/backend/src/services/vlanFlow.service.ts`; `apps/backend/src/services/vlanReservation.service.ts`; `apps/backend/src/workers/queues.ts`; `apps/backend/src/routes/vlan.ts` |
| E21 | Restricción única por VLAN/sitio/estado en Prisma, no un índice parcial solo de activos. No trasladarla a Netbot como solución de reservas históricas. | C/R | `apps/backend/prisma/schema.prisma`: `VlanReservation`; `apps/backend/src/services/vlanReservation.service.ts` |
| E22 | Lock distribuido por sitio/VLAN y baseline comparado antes de escribir. El baseline no compara todos los atributos y el lock no cubre por sí solo un mismo SSID movido a dos VLAN distintas. | C/R | `apps/backend/src/services/lock.service.ts`; `apps/backend/src/workers/remediation.logic.ts`: `processRemediation` |
| E23 | Relectura posterior compara SSID/VLAN/bandas y ensaya rollback; no cubre AP exactos ni toda la configuración de seguridad. Casos no soportados generan ticket en vez de reintento transitorio. | C | `apps/backend/src/services/writeVerification.service.ts`; `apps/backend/src/workers/remediation.logic.ts` |
| E24 | E2E crea un SSID con mock y llama al procesador directamente; no prueba creación real ni una aprobación humana emitida por la UI. | T | `apps/backend/test/e2e-csv-to-apply.test.ts`; `apps/backend/src/integrations/unifi/mockClient.ts` |
| E25 | El LLM recibe herramientas filtradas por rol y hay validación server-side; las herramientas incluyen reservar y encolar aplicación. | C/T | `packages/shared/src/tools.ts`; `apps/backend/src/llm/tools/registry.ts`; `apps/backend/src/llm/tools/executor.ts`; `apps/backend/test/toolRegistry.test.ts` |
| E26 | La propia nota identifica que el modelo puede encadenar propuesta/reserva/aplicación sin pasar por la tarjeta. El código no contiene en esa cadena una prueba de aprobación vinculada al plan. | H/C | `Atlas/LLM y tools.md`: gap de confirmación; `apps/backend/src/routes/chat.ts`; `apps/backend/src/llm/tools/executor.ts`; `apps/backend/src/routes/vlan.ts` |
| E27 | El chat de referencia acepta historial del navegador y devuelve resultados de herramientas; no es el modelo de historial privado persistente de Netbot. | C | `apps/backend/src/routes/chat.ts`; `apps/frontend/src/chat/ChatContext.tsx` |
| E28 | Roles de referencia son ADMIN/TECNICO/VISUALIZADOR; no equivalen al alcance por redes asignadas y al invitado académico. Los jobs revisados no transportan una aprobación por actor ni revalidan sus permisos al ejecutar. | C/R | `packages/shared/src/roles.ts`; `apps/backend/src/auth/middleware.ts`; `apps/backend/src/workers/queues.ts`: `RemediationJobData`; `apps/backend/src/workers/remediation.logic.ts` |
| E29 | Auth incluye sesiones y rotación; el frontend deduplica renovación. El fallback por headers de desarrollo se desactiva en producción. No incorporarlo como bypass en Netbot. | C/T | `apps/backend/src/auth/session.service.ts`; `apps/backend/src/auth/middleware.ts`; `apps/backend/src/config/env.ts`; `apps/frontend/src/auth/AuthContext.tsx`; `apps/frontend/src/lib/apiClient.ts`; pruebas de sesión/AuthContext |
| E30 | El hub redistribuye eventos globales y la ruta WebSocket revisada no autentica clientes. El checklist no equivale a haberlo corregido. | C/H | `apps/backend/src/app.ts`: registro de `/ws`; `apps/backend/src/realtime/hub.ts`; `SECURITY.md` |
| E31 | Configuración y notas de TLS/booleans tienen decisiones y comentarios históricos; el esquema coercitivo documenta el caso string `false`. No trasladar defaults inseguros. | C/H/R | `apps/backend/src/config/env.ts`; Netbot ya tiene configuración Pydantic, CA y errores TLS propios. |
| E32 | WhatsApp, entrega individual y vouchers figuran como diseño pausado, no implementación. Las afirmaciones de disponibilidad/costo de API del documento son históricas, no verificadas hoy. | H | `Atlas/WhatsApp y credenciales de invitados.md` |

### Operación y funciones adyacentes

| ID | Evidencia y conclusión acotada | Tipo | Localizador en la referencia |
|---|---|---|---|
| E33 | Sincronización persiste estado, emite eventos y registra cambios. Disponibilidad excluye el periodo sin datos en vez de considerarlo caída. | C/T | `apps/backend/src/services/nodeSync.service.ts`; `apps/backend/src/services/nodeAvailability.service.ts`; `apps/backend/test/nodeAvailability.service.test.ts` |
| E34 | Auto-remediación tiene límites por tipo, cooldown, relectura y escalamiento. Distingue recuperación espontánea de éxito de reset; readopción exige revisión de configuración. No es una función autorizada para incorporar ahora. | C/T/H/R | `apps/backend/src/services/autoRemediation.service.ts`; `apps/backend/src/services/nodeSync.service.ts`; `apps/backend/test/autoRemediation.service.test.ts`; `apps/backend/test/autoRemediation.eligibility.test.ts` |
| E35 | Recinto/evento/zona/plano/calibración/AP colocado forman un modelo independiente de la difusión real. Cobertura calculada es geométrica, no medición RF. | C/T/H | `apps/backend/src/services/coverage.service.ts`; `apps/backend/src/services/apPlacement.service.ts`; `apps/backend/src/services/eventZone.service.ts`; `apps/backend/test/coverage.service.test.ts`; `Atlas/Mapeo de planos y cobertura.md` |
| E36 | Archivos persistidos requieren volumen y backup independiente de la base; hay artefactos de backup en el último commit. No se ejecutaron ni se verificó una restauración. | C/H | `apps/backend/src/services/fileStorage.service.ts`; `docker-compose.prod.yml`; `deploy/backup.sh`; `DEPLOY.md` |
| E37 | Hay canales Telegram/Slack/webhook; email es stub. El servicio tolera fallos por canal y no equivale a prueba de entrega al destinatario. | C | `apps/backend/src/services/notification.service.ts` |
| E38 | La operación sin WAN es requisito histórico del despliegue de referencia; las notas reconocen pendientes. No se acredita cumplimiento con solo tener Compose o una VM. | H/C/R | `Atlas/ARGOS Arquitectura y Entrega 2026-08-10.md`; `Atlas/Despliegue a Producción.md`; `docker-compose.prod.yml`; timeouts de proveedores/notificaciones |
| E39 | No se identificó LICENSE/LICENCE/COPYING/NOTICE en los archivos versionados del snapshot. Los manifiestos marcan paquetes privados. No se deduce de ello autorización para portar el producto. | C | Inventario del árbol Git y manifiestos del snapshot. La revisión se limita a síntesis técnica por instrucción del autor. |
| E40 | Para Netbot se eligen VLAN existentes; no se crean VLAN nuevas en OPNsense en el siguiente bloque. | D | Respuesta explícita del usuario el 29 de octubre de 2026. |
| E41 | El setup de pruebas del origen documenta una contaminación previa de reportes por usar servicios reales. Cambia nombre de base e índice Redis, pero eso no crea por sí solo servicios de prueba independientes. No se ejecutó. | C/H/R | `apps/backend/test/setup.ts`; `apps/backend/test/e2e-csv-to-apply.test.ts`. Para Netbot usar servicios/credenciales y datos de laboratorio aislados. |

### Contradicciones que deben permanecer visibles

1. El README raíz conserva «OPNsense real pendiente», pero existe un cliente directo y luego se migró parte de la lectura al intermediario. Describir por componente y camino, no con un sí/no global.
2. Comentarios antiguos dicen que la Integration API no tiene WLAN; el cliente y las pruebas revisadas sí usan Wi-Fi Broadcasts. Una nota sobre alarmas no prueba que falten todos los endpoints Wi-Fi.
3. La arquitectura prescribe una sola fuente intermediaria; el grafo real mantiene dependencias directas. No convertir un «prohibido» documental en una garantía de que no puede ejecutarse.
4. El mock admite creación, el cliente real la rechaza. Un diff `crear` no acredita capacidad de ejecutar la creación.
5. La UI habla de confirmación, el bucle de herramientas puede evitarla. Netbot debe probar la barrera del servidor.
6. Comentarios de reinicio manual dicen que no hay worker llamador, mientras auto-remediación sí usa reinicio directo con sus propias condiciones.

Para actualizar el conocimiento en el futuro: registrar nuevo commit, inspeccionar el camino completo, distinguir prueba mock/laboratorio y modificar esta matriz antes de cambiar las conclusiones de las otras guías. No actualizar IPs o claves en este paquete documental.


<a id="organizacion"></a>

## Organizacion documental

Acuerdo de trabajo del 29 de octubre de 2026. El propósito es separar documentación de trabajo y entregables académicos, preservar su trazabilidad y evitar cambios accidentales en la estructura de entrega. La estructura exacta exigida por la institución está pendiente de incorporar; este documento no atribuye a la guía requisitos que no se hayan comprobado.

### Función de las ramas

| Rama | Responsabilidad |
|---|---|
| `feature/*` | Cambios de una tarea y sus verificaciones. Destino habitual de integración: `dev`. |
| `dev` | Integración del desarrollo y ubicación de mantenimiento de las guías internas, contexto y propuestas. |
| `main` | Versión de entrega revisada, con código, documentación técnica y evidencias exigidas por la institución. |

Mantener y actualizar las instrucciones internas en `dev` o en una rama de trabajo que se integre a `dev`. No crear commits directamente en `main` para actualizar instrucciones internas. Antes de promover una versión a `main`, revisar la clasificación de los archivos y el alcance de la entrega; no trasladar automáticamente todo el material de trabajo de `dev`.

### Clasificar por finalidad, no por extensión

| Documentación | Tratamiento |
|---|---|
| `AGENTS.md`, `CLAUDE.md` y contexto de trabajo para asistentes | Mantenimiento en el flujo de desarrollo de `dev`; revisar su presencia en una promoción a `main` conforme al manifiesto de entrega aprobado. |
| Síntesis externa, matrices de revisión y propuestas aún no implementadas | Material de trabajo de `dev`; conservar procedencia y límites. Si se necesita como evidencia académica, preparar la referencia o anexo correspondiente. |
| README, instalación, arquitectura implementada, contratos, seguridad y operación | Documentación técnica del producto. Debe acompañar a la versión entregada cuando corresponda. |
| Informes, evidencias individuales/grupales, atribuciones, licencias y declaración de herramientas/aportes que se exijan | Conservar según los requisitos institucionales y del proyecto. No excluirlos por ser documentación de desarrollo o mencionar herramientas. |

No prohibir globalmente archivos `*.md` en `main`. Tampoco usar la presencia de referencias a IA como criterio de eliminación: la clasificación depende de la función del documento y de los requisitos de la entrega.

### Situación actual y límites

`main` ya contiene `AGENTS.md`, `CLAUDE.md` y otras guías en su historial y árbol versionado. La política de mantenimiento en `dev` no borra esos archivos ni cambia retroactivamente los commits. Esta actualización no elimina archivos de ninguna rama, no reescribe historial y no modifica evidencias académicas.

Una rama de Git contiene un árbol completo. Un merge de `dev` a `main` puede llevar todos sus archivos versionados; Git no reconoce esta clasificación documental. `.gitignore` no afecta archivos ya versionados y no constituye un filtro por rama. Esta política es una instrucción de revisión, no una protección técnica instalada en GitHub.

La selección final de documentos de entrega requiere un manifiesto que enumere las rutas y su justificación institucional. No generar automáticamente una rama depurada, borrar documentos o añadir filtros de exportación hasta conocer ese manifiesto. Las referencias internas del README y demás documentos deben seguir funcionando en la versión que se entregue.

### Revisión antes de promover una entrega

1. Identificar la versión del código y la guía/rúbrica aplicable. Incorporar el apartado exacto de estructura cuando esté disponible.
2. Comparar los cambios de `dev` con `main`, incluyendo documentación, migraciones y archivos nuevos. Revisar el árbol resultante, no solo el nombre de los commits.
3. Elaborar y revisar el manifiesto de entrega: código, instalación, arquitectura, contratos, evidencias y documentación requerida. Separar el material interno por finalidad y conservarlo en desarrollo.
4. Comprobar enlaces de la documentación, instrucciones ejecutables y pruebas pertinentes a la versión del código. No dejar enlaces a archivos que no acompañen la entrega sin indicar dónde se conservan.
5. Revisar que no haya secretos, datos personales del cliente, entornos virtuales, caches o archivos temporales incorporados accidentalmente.
6. Integrar y publicar solo el alcance autorizado por el usuario. Conservar el historial y las declaraciones de procedencia/herramientas que correspondan.

### Requisitos aún por verificar

Se consultó el texto de las guías Word de definición de Fase 1, desarrollo de Fase 2 e informe final de Fase 2 presentes en el repositorio. No se localizó allí una especificación explícita de ramas o exclusión de Markdown. Puede existir en otro apartado, imagen, rúbrica o instrucción del docente. No reorganizar `Fase 1/`, `Fase 2/`, `Arquitectura/` o `src/` basándose en una estructura supuesta.


## Planes SSID por chat y CSV (rama chatbot)

Admin y técnico/operador pueden preparar creaciones de SSID sobre VLAN existentes, seleccionando AP explícitos. El administrador configura ámbitos por `POST /api/v1/changes/wifi-scopes` (consultar el prefijo vigente en `/docs`): sitio UniFi, evento, AP autorizados, correspondencias Network ID ↔ interfaz/tag OPNsense, perfiles de seguridad y usuarios autorizados. La concesión no deriva de la asignación a una red de soporte. El panel carga únicamente recursos autorizados presentes en ambos inventarios.

Las herramientas del chat consultan ámbitos/opciones y proponen; no escriben infraestructura ni confirman planes. El usuario prepara y confirma desde el panel. Los planes privados persisten con revisión, caducidad, filas seleccionadas y resultados. El CSV SSID conserva `parent_interface,tag,event_name,purpose,ssid`; AP y perfil se eligen explícitamente en el panel. Es independiente de la reserva CSV local previa, que continúa restringida a admin.

Aplicar `alembic upgrade head` (migración 007). Configuración en `.env.example`: `UNIFI_INVENTORY_MODE=mock` permite ensayar propuestas, nunca escribir. En modo `api`, configurar prefijo HTTPS completo, API key y CA si corresponde; inventario paginado y secretos solo en servidor. La ejecución requiere inventarios reales, `UNIFI_WRITE_ENABLED=true`, `UNIFI_API_CONTRACT=10.6.106` y perfiles WPA2 personales privados. El ejecutor verifica `/info` antes de crear y rechaza versiones diferentes; no se presupone la versión por la URL de Atlas. Contrato público: https://developer.ui.com/network/v10.6.106/createwifibroadcast .

Ejecutar explícitamente `python -m app.changes.cli` desde el backend con su entorno configurado. Confirmar registra aprobación; no inicia un worker en el proceso web. El ejecutor revalida permisos, ámbito, inventario y vigencia, reclama el plan y bloquea simultaneidad por sitio/SSID. Conserva identificador remoto y compara la configuración leída después de crear. `completed` indica configuración coincidente en el controlador: no demuestra difusión efectiva en AP ni conexión a Internet.

Un resultado ambiguo queda `uncertain` con bloqueo durable; una interrupción puede dejar `executing`. No reintentar ni eliminar automáticamente: requieren conciliación manual con el controlador. Aún no hay compensación automática, comando de conciliación, edición de SSID existentes ni validación en hardware real. No declarar cerrada la épica de ejecución/verificación completa por estas pruebas locales. La implementación es propia, basada en el contrato público; no incorpora código, direcciones ni secretos de Atlas.


### Despliegue local y pruebas previas de Atlas

El autor confirmó que Atlas se probó sobre infraestructura real y que se logró al menos reiniciar/resetear AP. Esta declaración acredita experiencia previa con conectividad y autenticación del producto de referencia; no es una prueba ejecutada ni reproducida en Netbot. Debe distinguirse reinicio de restablecimiento de fábrica antes de implementar una operación concreta: no asumir que ambos fueron validados. Control de AP, inventario y creación/configuración de SSID emplean operaciones y endpoints distintos, cuyos permisos y compatibilidad se validan por separado.

El objetivo de despliegue de Netbot es local: un equipo instalado en el mismo rack, con conectividad autorizada a la red de administración de UniFi y OPNsense. Mantener direcciones base configurables y credenciales/certificados en el entorno del servidor; no depender de una URL pública fija ni incorporar direcciones privadas de Atlas al repositorio. El portal desde el que se genera una API key no determina por sí solo el endpoint que consumirá el equipo local. Comprobar la ruta accesible, el contrato y la versión de cada integración en el entorno objetivo, conservando TLS/CA y permisos por operación.

La instalación local del backend no implica funcionamiento desconectado de Internet: el proveedor LLM configurado puede seguir siendo externo. El control local de red y la ubicación del proveedor de chat son decisiones independientes. No ejecutar cambios en infraestructura real únicamente por consultar Atlas o por integrar esta rama.


## Cierre técnico de autenticación (30-10-2026)

En `feature/epica-001-auth-login`, desde `dev` d5de65a: HU001/002/003 incorporan auditoría persistente de identidad y denegaciones, protección concurrente del último administrador, revocación efectiva de JWT por sesión y cambios de cuenta, errores por campo y expiración del navegador con retorno a login. Requiere migración 008; tokens previos sin sid deben volver a autenticarse. La API refresh permanece explícita, sin renovación silenciosa en UI. Se validó SQLite/PostgreSQL 16 y el flujo en navegador con datos ficticios. La definición y evidencia están en [épica 001](epica-001-autenticacion-roles.md). Es cierre técnico candidato a revisión: no acredita PR aprobado, integración en dev ni aceptación académica.


## Avance histórico monitoreo · 30-10-2026

Rama `feature/epica-002-monitoreo` actualizada desde `main` 9ac2a2e; se recuperan las guías internas de dev sin modificar main. Se consultaron los símbolos de `integrations/unifiOs/client.ts`, `integrations/unifi/liveClient.ts` y `integrations/opnsense/liveClient.ts` de Atlas para inventario, estadísticas, heartbeat y separación de APIs. Implementación Python independiente contrastada con OpenAPI UniFi 10.6.106 y Diagnostics de OPNsense. No se copiaron código/datos/secretos ni se contactó hardware real.

Nuevo: DTO de AP con estados explícitos, estadísticas opcionales acotadas, paginación y manejo tipado de fallas; retención de lecturas con antigüedad y bloqueo para cambios; vista por red autorizada para técnico con revalidación tras espera y panel independiente. Migración 009: vinculación explícita sitio/AP en soporte, sin permisos globales para técnico. Ver [contrato de monitoreo](epica-002-monitoreo.md#avance-hu004hu005--30-10-2026). HU006 (alertas/planos) permanece pendiente; las pruebas y las validaciones de Atlas no acreditan hardware real en Netbot.

Validación del bloque de monitoreo: 339 pruebas backend / 43 frontend, migración 009 en PostgreSQL 16 y revisión visual técnico/admin con falla simulada. Sin commit ni publicación de este avance hasta una instrucción posterior.

Interfaz por vistas (30-10-2026): separación de Resumen, Asistente, AP, Interfaces, Clientes, Firewall, Mi red, Tickets y Aprovisionamiento mediante navigation.mjs y wrappers exteriores. Conserva módulos, sesión e historial; prueba permisos, enlaces, Atrás/Adelante y limpieza Wi-Fi al cambiar de vista. Cambio preparado en la rama de monitoreo, sin commit/push.

Ajuste de interfaz solicitado: chat junto al dashboard en Resumen, no como vista aparte. El resto conserva vistas independientes y el enlace #chat se resuelve a #overview. La preparación desde el chat sigue abriendo Aprovisionamiento; la limpieza de acceso al salir de Mi red se conserva.


## Integración con Itamar · 02-11-2026

Rama `integration/itamar-monitoring-tickets`: integra `origin/dev` 8bb505d, que contiene monitoreo 481dbb7 y tickets 5685483. Se priorizan su inventario persistido, estados sin datos, colector con reintentos, alertas, disponibilidad, planos y seguimiento/notificaciones de tickets. No implica validación contra infraestructura real ni cierre académico automático.

Se conservan la autenticación/auditoría y los planes SSID que ya estaban en main, además de la retención acotada de lecturas anteriores, bloqueo de escrituras con inventario vencido, ámbito explícito por red y navegación. El adaptador Python anterior `monitoring/providers/unifi.py` se reemplaza por el paquete `monitoring/providers/unifi/` de Itamar. `providers/access_points.py` transforma su inventario normalizado a DTO mínimos para la vista por red; no crea otro cliente HTTP ni infiere CPU/RAM/heartbeat que no se recolectan. Las estadísticas opcionales del avance histórico del 30-10 ya no se consultan.

Configuración de lectura: `UNIFI_ENABLED`, `UNIFI_TRANSPORT`, `UNIFI_BASE_URL`, `UNIFI_SITE`, API key y TLS/CA según `.env.example`. Se retiran las variables `UNIFI_MONITORING_*` del prototipo. Sin configuración se informa indisponibilidad y no se sustituye por datos simulados. El aprovisionamiento SSID conserva su configuración independiente `UNIFI_INVENTORY_MODE` / `UNIFI_API_BASE_URL` y permanece deshabilitado por defecto.

Las migraciones publicadas conservan sus identificadores y padres. `010_merge_monitoring_tickets` une `009_network_monitoring_scope` y `008_ticket_incidents`; aplicar `alembic upgrade head`. No usar stamp ni borrar tablas para ocultar las dos líneas. Se prueba actualización desde ambos predecesores con datos conservados y arranque desde base vacía.

Resumen mantiene dashboard y chat juntos. Dispositivos, Alertas, SSID y VLAN y Planos tienen vistas separadas con los controles de Itamar. Puntos de acceso conserva la consulta global/por red autorizada; Mi red limpia credenciales al salir. Notificaciones abre Tickets mediante callback de navegación. La prueba de disponibilidad usa el mismo reloj simulado en recolección y lectura para no depender de la fecha del equipo.

Validación de integración: 399 pruebas backend y 68 frontend aprobadas; migraciones SQLite desde ambas historias con registros conservados; revisión visual de Resumen/chat, Dispositivos y Tickets en demo aislada con datos mock. Sin conexión a UniFi/OPNsense reales ni promoción a main.

### HU013 · Consulta de auditoría (05-11-2026)

Rama `feature/hu013-auditoria` desde `dev` 47fd278. Primera entrega: consulta de metadatos de identidad, soporte, tickets, reservas, CSV y planes SSID con filtros, paginación y exportación CSV; vista administrativa y permiso `audit:read`. Proyecciones SQL públicas de cada propietario, sin tablas nuevas ni JSON sensibles. El estado actual de los planes se etiqueta como instantánea, no como evento histórico. Se conserva el alcance pendiente de auditoría durable de ejecución/verificación/rollback. No modifica H010/H011 ni acredita cierre académico. Contrato en arquitectura modular.

Verificación de este bloque: 456 pruebas backend y 77 frontend aprobadas, incluidos permisos sin HTTP, denegación a visor/cliente/técnico/operador, fechas con zona horaria, paginación, metadatos sin secretos, neutralización CSV, límite de exportación, planes inciertos y descarte de respuestas entre sesiones/filtros. Revisión visual pendiente: el navegador conectado falló al abrir pestañas; no se acredita demo visual ni aceptación.

### Entrega de auditoría y planificación del 05-11-2026

Promoción a main solicitada por el usuario después de integrar HU013 en dev (44e9e86). Alcance revisado: módulo audit, proyecciones públicas de cada dominio, permiso administrativo, pantalla, filtros y CSV; pruebas y contratos técnicos asociados. La documentación académica actualizada comprende el Product Backlog, las dos copias existentes de la guía de Fase 1 con plan/Gantt y el seguimiento del plan de Fase 2. Se preservan criterios, 121 puntos, sprints, semanas originales, datos existentes e historial; los responsables de continuidad siguen el acta del 02/11. Las guías internas existentes acompañan esta promoción expresamente autorizada, sin borrados ni filtros de exportación. HU013 sigue parcial por su historial de ejecución/verificación/rollback y revisión visual pendientes; HU010/HU011 permanecen pendientes.

### Estado conversacional de invitados

En `feature/guest-conversation-state`, desde dev 09bf35b: la respuesta pública incluye `state` (`needs_information`, `answered`, `closed`) y conserva `needs_clarification`. El proveedor devuelve JSON con texto y clasificación; solo el servidor interpreta intención explícita de cierre del usuario. Preguntas y salidas sin clasificación continúan conservadoramente; un estado cerrado emitido por el modelo se rechaza. La interfaz ofrece resolución una vez por bloque, no tras errores, y vuelve a habilitarla al pedir más ayuda. La confirmación de borrado y el minuto de caducidad siguen vigentes.

Verificación: 467 pruebas backend y 81 frontend aprobadas. Prueba local con proveedor real, sin datos personales: saludo → needs_information; explicación de DHCP → answered; «Gracias, ya funciona» → closed. La revisión visual se interrumpió por control del usuario sobre el navegador; no se acredita demo visual. Sin cambios de infraestructura ni de historias HU010/HU011.


## Corrección documental del control del 02 de noviembre

Actualización 10-11-2026 en rama `docs/feedback-docente-hu-uml`, base `dev` `3a05bb9`. Se sincronizan backlog, planificación (incluida copia raíz), guía de avance e informe por las 19 HU. Se conserva el DoD sin modificaciones: 0 cierres integrales documentados, 5 en revisión funcional (23 puntos), 12 parciales (85), 2 pendientes (13). No son puntos aceptados. Revisión local: 467 pruebas backend y 81 frontend aprobadas; no se conectaron equipos ni SMTP.

El diseño reemplaza las imágenes históricas por vistas UML y una secuencia por HU; fuentes SVG y generador en `src/docs/Arquitectura/uml`. HU010/HU011 documentan el límite actual, sin inventar ejecución. Los textos del equipo en Observaciones al avance y Control de Acuerdos del acta 02/11 se preservan en anexo identificado; campos docentes quedan vacíos. Se conserva la fecha original del control, asistencia y firmas. La retroalimentación comunicada por el usuario no se transcribe como si el docente hubiera editado el acta.

Pendiente para cierre: evidencias de pares y aceptación, resolver la diferencia React frente a ES en HU005, validación de laboratorio y demás brechas individuales. Se conserva baseline de 18 semanas sin inventar fechas nuevas. El estado de conversación de invitados integrado en dev es avance transversal, sin sumar puntos al backlog.

Se crea acta independiente para el control del 09/11/2026, preparada el 10/11, con demo presencial y fecha, hora y sala por coordinar. Mantiene asistencia sin marcar y campos docentes vacíos; no reemplaza el acta del 02/11.


## Revisión de alineación y backlog del 12 de noviembre de 2026

Corte: dev e311e57 y main b917996, con árboles idénticos antes de esta revisión. 495 pruebas backend y 81 frontend aprobadas nuevamente; sin consultas a equipos físicos ni envío de correos. El acta ya estaba actualizada al 11/11; el backlog aún reflejaba 10/11 y fue sincronizado conservando criterios, DoD, responsables históricos, 121 puntos y sprints. Estado: 5 en revisión funcional (23 puntos), 13 parciales (93) y HU011 pendiente (5); sin cierres integrales acreditados.

HU010 tiene propuesta y confirmación HTTP y execute_vlan_change con bloqueo durable, relectura, reautorización y eventos started/completed/uncertain. app/changes/cli.py solo procesa SsidPlan, no SsidVlanChangePlan; faltan herramientas/panel de modificación VLAN y ejecución operativa conectada. No existe rollback automático. Su estado cambia de pendiente a parcial, sin acreditar laboratorio. La auditoría consume eventos HU010 mediante la proyección auth, pero no cubre todos los hitos ni rollback.

El README se corrige para separar implementación de validación física. Se conserva la discrepancia React del DoD frente a frontend ES, el alcance técnico por recurso y CSV sin contraseñas como decisiones pendientes de ratificar, no cierres por cambio documental. La arquitectura sigue siendo monolito modular; HU018 requiere orquestación, contratos/trazas y flujos completos. origin/feature/telegram-password-recovery contiene 1ff90f0 sin integrar y no se contabiliza; no se revisó su seguridad ni se ejecutó.

Prioridad propuesta: revisión y aceptación de HU001–HU003/HU014/HU016; después flujo HU007/HU009/HU010/HU012/HU013 con recuperación; laboratorio de monitoreo y correo de tickets; luego brechas CSV, reinicios y proveedores. No se inventan fechas de recuperación del plan. El árbol versionado no contiene .env, .venv, .db ni .pyc en la comprobación local; esto no es una auditoría de todo el historial.


### Corrección del documento de diseño del 12 de noviembre

Sobre los cuatro documentos renombrados por el usuario se conserva DoD, visión y backlog sin cambios de contenido. Documento 05 revisión 04 corrige multiplicidades del extremo en ER01–ER03, separa UniFi/OPNsense y auditoría/tickets en S01/S02, hace explícita la interrupción del CSV y la conciliación de reservas, ordena autorización antes del bloqueo del reinicio y añade S04 objetivo. El corte técnico pasa al 12/11 con HU010 parcial, SsidVlanChangePlan/WifiWriteLease y límites de chat/panel/CLI. La matriz referencia figuras concretas sin atribuir pruebas o aprobaciones nuevas. Fuentes corregidas y flujo de regeneración: Arquitectura/uml/corregir_diseno.py, secuencias_corregidas.json, diseno_actualizado/, renderizar_diseno.cjs y actualizar_diseno.py. Se corrige el enlace del README al backlog renombrado; no se habilitan operaciones ni se modifican secretos.

### Diseño como especificación previa al desarrollo

Por indicación del usuario, Documento 05 revisión 05 deja de mezclar diseño y seguimiento de implementación. Se retiran commits, ramas, resultados de pruebas, estados de HU, rutas de código, migraciones y secuencias del código observado. Se conservan los 19 CU/ACT, los flujos propuestos S01–S04 y los E-R corregidos. Se proponen clases de identidad/autorización y vistas de componentes y despliegue independientes del repositorio. La matriz enlaza únicamente elementos del diseño y la aceptación se formula como validación futura. La fecha de revisión documental se conserva sin inventar una fecha anterior de elaboración.

React queda en el diseño conforme al DoD de HU005; no se cambia la implementación ES ni se considera cerrada esa diferencia. El backlog, el DoD y la visión no se modifican. Los datos de avance permanecen en sus documentos de seguimiento y guías internas. Fuentes de las figuras de diseño: `src/docs/Arquitectura/uml/diseno_previo/`; regeneración y transformación de revisión 04 mediante `--previo` en los scripts existentes. No se cambian código operativo, configuración ni secretos.

### Backlog y Gantt de Netbot2 del 12 de noviembre

El usuario solicita actualizar el backlog Word y la presentación Netbot2 a partir del repositorio y de la revisión de coherencia. Documento 02 pasa a revisión 06, conservando literalmente las definiciones y criterios de aceptación, pesos, sprints, autoría histórica y estados: cinco HU en revisión funcional, trece parciales y HU011 pendiente, sin cierres integrales. Se amplían pendientes de cada HU y se incorporan condiciones D01 a D08: orquestación, recuperación de lotes/reinicios, plazos de incidentes, reservas inciertas, roles/canales, modelo de tickets, medición del 70% y referencias de auditoría. Las condiciones no son nuevas HU ni suman puntos. La priorización de continuidad no inventa fechas ni acredita acuerdos.

`Netbot2_actualizado.pptx` conserva las doce diapositivas y modifica únicamente las láminas 8 y 9 y sus notas: resumen editable de las seis épicas y Gantt editable por HU/sprint, conforme a la tabla de planificación del backlog. Se preservan exactamente las otras diez diapositivas, imágenes, tema y diseños del original `Netbot2.pptx`. La Gantt mantiene nueve sprints de dos semanas y distingue planificación de estado técnico. La continuidad FD/IC conserva la nota de ratificación académica pendiente y no sustituye la autoría original. README enlaza al nombre real del Word y a la presentación actualizada. El diseño previo, DoD y Product Vision no se modifican.

Verificación del corte local e311e57: frontend 81/81; backend inicialmente 494 aprobadas y una falla en `test_production_starts_on_migrated_schema_without_changing_tables`, porque el subproceso Alembic productivo hereda recuperación por correo desde `.env` y rechaza su URL local sin HTTPS. La prueba aislada y la suite completa pasan con `GUEST_EMAIL_RECOVERY_ENABLED=false` solo en el proceso de pruebas: 495/495. No se modifica `.env`, código operativo ni pruebas; no se contacta SMTP ni infraestructura. Queda registrado el aislamiento incompleto del entorno de esa prueba como pendiente de calidad. Render y revisión de Word y presentación se realizan localmente; sin commit, push ni merge.

### Claridad de Gantt y continuidad con Bastián del 12 de noviembre

En `docs/claridad-gantt-netbot2`, desde dev `33b98c4`, el usuario acepta aclarar la Gantt, resumir lo disponible y pendiente de cada HU y preparar continuidad con dependencias. Informa que Bastián volvió y que la semana académica actual sería la 13 o 14, sin recordar la entrega ni indicar disponibilidad semanal. Se propone retomar el liderazgo original por épicas: Francisco HU001–003/010–013, Itamar HU004–006/014–016 y Bastián HU007–009/017–019. Son 37/34/50 puntos de línea base, sin equivalencia en horas pendientes. El reparto necesita acuerdo del equipo y ratificación académica; los aportes previos y el reparto histórico FD61/IC60 permanecen como antecedentes.

`Netbot2_plan_y_avance.pptx` conserva las doce láminas anteriores y añade seis: las 10 a 13 explican las 19 HU, la 14 presenta reparto/dependencias y la 15 el calendario tentativo. La lámina 8 incorpora el reparto propuesto y la 9 muestra únicamente el plan original, sin columna de estado actual. Se sustituyen sus notas obsoletas. Las otras diez láminas, medios, diseños y tema permanecen iguales al archivo de entrada. `Netbot2.pptx` y `Netbot2_actualizado.pptx` se conservan como versiones anteriores. El Product Backlog pasa a revisión 07 y sincroniza equipo, dependencias y calendario, preservando literalmente las definiciones/criterios de las 19 HU, la tabla de pesos y los sprints. Se conserva el estado 5 en revisión, 13 parciales, HU011 pendiente y cero cierres integrales.

El calendario organiza objetivos del 12–15/11, 16–22/11, 23–29/11, 30/11–6/12 y 7–13/12. D01–D08 preceden a las tareas afectadas. Francisco/Bastián integran cambios con recuperación y auditoría, Itamar/Bastián monitoreo e incidentes, y HU018 acompaña ambos flujos desde el inicio. CSV, reinicios y proveedores respetan sus dependencias antes de la validación integral. La revisión de candidatas empieza en el primer bloque. Si el 9–15/11 es semana 14, el 7–13/12 sería semana 18; si es semana 13, la 18 sería el 14–20/12 como reserva posible. Se asumen bloques de lunes a domingo solo para esta correspondencia. El plazo oficial, la capacidad y el compromiso de completar las 19 HU no están confirmados. El diseño previo, la Visión, el DoD, el código y la configuración no cambian.

Verificación documental: Word renderizado y revisado completo en 31 páginas; presentación renderizada completa y revisada en 18 láminas. Tablas nativas editables en 8 a 15 y paquete PowerPoint íntegro, importable con Artifact Tool, sin errores de geometría. Se conserva el recorte decorativo de la portada original. Copias entregadas idénticas a los archivos validados. No se repiten pruebas de aplicación en este cambio documental. Cambios locales, sin commit, push ni merge.

### Semana 14 confirmada y disponibilidad variable

El usuario aclara que esta es la semana 14 de 18 y que el equipo no dispone de un número fijo de horas. Esta confirmación sustituye la incertidumbre 13/14 del apartado anterior. El calendario de continuidad queda limitado a las semanas 14 a 18, con cuatro semanas posteriores a la actual, sin reserva adicional del 14–20/12. Se conservan los objetivos y las dependencias y se revisan semanalmente según el avance demostrado y la disponibilidad real. No se exige fijar horas ni se convierten puntos en tiempo. Las fechas lunes-domingo de 2026 son referencias: semana 15, 16–22/11; 16, 23–29/11; 17, 30/11–6/12; 18, 7–13/12. La entrega oficial sigue por confirmar. Word, lámina 15 y notas, y README se sincronizan; estados, reparto propuesto, criterios y línea base permanecen iguales. Continúan siendo cambios locales sin commit, push ni merge.

### Burndown de aceptación del 13 de noviembre

Por petición posterior del usuario, el Word del backlog se restauró a HEAD `33b98c4` (revisión 06). No conserva los cambios locales de revisión 07 ni se vuelve a modificar en este bloque. La propuesta de reparto con Bastián y el calendario de continuidad siguen en la presentación como propuestas independientes del Word. Se corrigen las referencias de las notas y del README a la revisión vigente.

El usuario solicita sustituir la Gantt de `Netbot2_plan_y_avance.pptx`. La lámina 9 pasa a un burndown de aceptación nativo editable con hoja de datos incrustada. Eje temporal S14–S18, puntos pendientes de aceptación y corte documentado del 12/11/2026. El único dato real es 121 en S14, porque el backlog acredita cero cierres integrales; esto no mide cuánto código falta ni atribuye cero implementación. S15–S18 quedan sin medición real. La guía ideal teórica usa 121, 90,75, 60,5, 30,25 y 0, mediante interpolación uniforme entre cortes, sin estimar horas, velocidad ni capacidad. Se actualiza el dato real semanalmente con 121 menos los puntos completos de las HU aceptadas, incluso si el total no cambia. No se reconstruyen curvas históricas ni se descuentan fracciones de HU parciales. Los estados y los 121 puntos permanecen iguales y el calendario de semanas 14–18 sigue en la lámina 15. Las otras 17 láminas, tema y medios se conservan. Los archivos anteriores retienen la Gantt original. Sin cambios operativos, commit, push ni merge.

Verificación: gráfico nativo con hoja XLSX incrustada, valores y categorías contrastados con sus cachés, un único valor real y cinco puntos de guía teórica. Paquete íntegro, importación y geometría aprobadas. Render completo de 18 láminas, revisión visual de la 9 y comparación exacta de las otras 17 con los renders revisados. El hash del Word restaurado permanece `267e354de800c4f5a913123a2bec5e27f34d6fc02e443d34938879ee9ba78056`. No se ejecutan pruebas de aplicación por este cambio documental.

## Cierre técnico FinalSprint (14-11-2026)

Rama `FinalSprint`, desde `dev` 33b98c4. Objetivo pedido por el usuario: dejar el código listo para producción. Sin push ni merge; sin contacto con UniFi, OPNsense, SMTP ni proveedores LLM.

**Qué se integró.** Los once parches de la auditoría de seguridad del 02-11 (migraciones renumeradas a 015–017 para continuar después de HU010). Cambio de VLAN, reinicio confirmado, verificación, restauración/compensación y conciliación; reservas con vencimiento y asignación; alertas de SSID/VLAN inactivos y ventana de mantenimiento; orquestador, trazas y worker durable; proveedor LLM seleccionable con adaptador directo de Claude y health check; pantallas de cambios, usuarios, cuenta y estado del sistema; imagen, Compose de producción y validación en CI. Migraciones 018–020.

**Hallazgo que cambió la implementación.** El servicio de HU010 enviaba `PATCH` al Wi-Fi Broadcast. El OpenAPI público de UniFi Network 10.6.106 solo declara `GET`, `PUT` y `DELETE` para ese recurso: contra un controlador real la escritura habría fallado y dejado cada plan en estado incierto. Ahora se usa `PUT` con el detalle leído, sin `id` ni `metadata`, cambiando solo la red. El mismo documento confirma `POST …/devices/{id}/actions` con `{"action":"RESTART"}` y `DELETE` del broadcast, usados por el reinicio y la compensación. Queda por comprobar en laboratorio qué devuelve el detalle de seguridad (clave en claro o censurada) y si el `PUT` admite todos los campos que entrega el `GET`.

**Decisiones tomadas y por qué.**

- Rollback: se revierte solo lo que el trabajo aplicó. Si la red observada no es la original ni la solicitada, otro actor la cambió: no se sobrescribe y queda `uncertain`.
- Lote CSV: se detiene en la primera falla, compensa la fila afectada y conserva las verificadas. Es la política propuesta en S02 del diseño; revertir todo el lote requeriría acuerdo explícito (D02).
- Reinicio: no agregó un permiso para no alterar la huella de autorización de las conversaciones. Lo que no se acredita como AP se trata como crítico y exige administrador.
- «En línea» tras un reinicio solo acredita el reinicio si se observó la caída o un uptime menor; si no, se informa `online_restart_unconfirmed`.
- El worker es un proceso separado y opcional; el web no recibe la clave de escritura. Sin `UNIFI_WRITE_ENABLED` las aprobaciones esperan, no se descartan.
- Claude directo usa el SDK oficial (`anthropic`), `claude-opus-5-5` por defecto, esfuerzo `medium` y el reintento del lado del servidor ante rechazos, configurable. Los bloques de razonamiento se devuelven intactos entre rondas de herramientas.

**Verificación.** 649 pruebas backend y 104 frontend aprobadas; `alembic upgrade head`, `alembic check` (sin diferencias atribuibles a estas migraciones) y `downgrade` en SQLite; prueba de humo del servidor real en modo simulado (agentes, auditoría propia, rechazo de cambios con inventario simulado). No verificado: Docker, nginx y GitHub Actions (no disponibles en este equipo), PostgreSQL para las migraciones 018–020, revisión visual en navegador y todo lo que requiere hardware o credenciales reales.

**Pendiente para operar.** Laboratorio de UniFi/OPNsense con la versión objetivo; primera corrida de CI; certificados y `nginx -t` en el equipo; MFA (TOTP u OIDC); plazos de retención; acuerdo sobre datos que pueden salir al LLM; React frente a módulos ES (HU005); edición de SSID en lote. Las condiciones D01–D08 del backlog siguen requiriendo acuerdo del equipo: este trabajo implementa una interpretación razonable, no las da por ratificadas. Los documentos académicos no se modificaron.

### Integración local y revisión de FinalSprint del 14 de noviembre

Por solicitud del usuario se trae `origin/FinalSprint` hasta `a24687f` (seis commits sobre `33b98c4`) mediante avance directo en `integration/finalsprint-review`. `dev` y `main` conservan sus referencias; no se publica ni se integra a esas ramas. Se recuperan los cambios documentales locales, resolviendo README y este contexto para conservar tanto el seguimiento de la presentación como las secciones nuevas de Itamar. `Netbot2_plan_y_avance.pptx` y el Word restaurado conservan sus hashes anteriores. La revisión no modifica la implementación ni cierra HU por aceptación.

Verificación independiente: 649/649 pruebas backend en un entorno temporal con las dependencias de `requirements.lock`, sin dependencias rotas según `pip check`; 104/104 pruebas frontend. La primera ejecución del backend estaba contaminada por configuración local y por la desactivación global de notificaciones: sus siete fallos no se atribuyen al código. La ejecución definitiva usa directorio vacío y entorno filtrado, sin claves LLM ni SMTP, conservando los dobles de correo de las pruebas. Las pruebas de migración incluidas en la suite usan bases SQLite temporales. Docker está disponible y `docker compose config --quiet` pasa con los perfiles `tools` y `worker`, usando una copia temporal de la configuración y variables sintéticas, sin cargar `.env` ni `.env.worker`. Esto no acredita construcción de imagen, arranque de contenedores, `nginx -t`, PostgreSQL, GitHub Actions, revisión visual en navegador ni laboratorio físico.

Hallazgos reproducidos con SQLite en memoria y escritores simulados, pendientes de corrección antes de promover la rama:

1. **P1 — La cola puede dejar de avanzar.** `changes/queue.py:16–20` selecciona los veinte planes `confirmed` más antiguos sin excluir vencidos. `agents/worker.py:60–65` registra el rechazo, pero conserva su estado. Con veinte aprobaciones vencidas y una vigente del mismo tipo, dos ciclos producen cuarenta rechazos y vuelven a seleccionar exactamente las mismas veinte; la vigente nunca se atiende. Debe retirarse de la cola el trabajo definitivamente inválido, con estado terminal y auditoría, o seleccionarse trabajo ejecutable sin permitir que esos registros ocupen todo el lote.
2. **P1 — La conciliación puede liberar una exclusión todavía activa.** `changes/queue.py:23–27` calcula interrupción desde `confirmed_at`, y `agents/worker.py:79–82` concilia esos trabajos sin comprobar la vigencia del ejecutor. Una aprobación que esperó más de dos veces el timeout entra en esa selección apenas comienza a ejecutarse. Se reproduce con un reinicio activo, aprobación de 65 segundos y timeout de 30: la consulta lo considera interrumpido; la conciliación lo marca `completed` y elimina su `WifiWriteLease` mientras la tarea original sigue esperando. Un segundo worker o la conciliación manual pueden permitir otro cambio sobre el mismo recurso. Hace falta distinguir el inicio y la vigencia de la ejecución, reclamar la recuperación de forma atómica y no liberar el recurso de un ejecutor activo.

Las dos reproducciones adicionales fallan en las aserciones del comportamiento seguro esperado sobre `a24687f`; no pertenecen a las 649 pruebas existentes. Se conservan fuera del repositorio en `/tmp/netbot-finalsprint-review-20261114/`, junto con los registros de pruebas y el respaldo documental. No se ejecutan escrituras sobre infraestructura real ni se altera la configuración local.

### Integración en dev y propuesta de continuidad del 14 de noviembre

El usuario autoriza integrar primero el trabajo de Itamar y después los cambios documentales locales, y solicita una propuesta de plan para revisar a continuación. La secuencia en `dev` es un avance directo desde `33b98c4` hasta `a24687f` (los seis commits de `FinalSprint`), seguido del commit documental preparado en `integration/finalsprint-review`: README, este contexto y `Netbot2_plan_y_avance.pptx`. No se incluyen cambios operativos adicionales ni se corrigen todavía los dos P1; `main` conserva su referencia. El Word del backlog permanece en revisión 06 y la presentación conserva exactamente su archivo validado, con 18 láminas y el burndown de la 9. Sus estados corresponden al corte del 12/11, no a una nueva evaluación de aceptación del código del 14/11. README explicita esta diferencia.

La integración a `dev` no es una aprobación de producción ni acredita aceptación de HU. Las 649 pruebas backend y 104 frontend aprobadas corresponden al código `a24687f`; los cambios posteriores son documentales. Continúan pendientes los dos fallos reproducidos del worker y las validaciones de despliegue, hardware y correo de tickets. La recepción histórica del correo de recuperación Wi-Fi no valida ese último canal.

Propuesta de continuidad, organizada por entregables y dependencias, con disponibilidad variable y sin convertir puntos en horas. La semana 14 de 18 está confirmada por el usuario; las semanas siguientes son objetivos tentativos, no compromisos de capacidad ni una fecha oficial de entrega. El liderazgo se propone por las épicas originales y debe acordarlo el equipo; no redistribuye la autoría de los aportes existentes.

| Bloque | Objetivo propuesto | Liderazgo propuesto | Evidencia para darlo por cumplido |
|---|---|---|---|
| Semana 15 · estabilidad | Corregir la cola de aprobaciones vencidas y la recuperación de trabajos activos; revisar el estado de reinicio no acreditado y la navegación de Tickets del Supervisor. Precisar las decisiones de alcance D01–D08, incluidos React, CSV, reserva por ámbito y unidad de recuperación. | Francisco en cambios, Bastián en worker/contratos e Itamar en interfaz de tickets. | Pruebas de regresión de ambos P1, ejecución concurrente sin liberar bloqueos activos, resultado de reinicio coherente con el DoD y navegación de solo lectura del Supervisor. Decisiones registradas sin rebajar criterios unilateralmente. |
| Semana 16 · flujo de cambios | Completar reserva vinculada al cambio y ciclo de cancelación/fallo/asignación, edición de SSID en lote y recuperación acordada. Comprobar notificación/alerta y configuración de verificación exigidas por HU011/HU012. | Francisco y Bastián; Itamar en incidentes y notificaciones. | Flujo chat o CSV → reserva → confirmación → worker → verificación → recuperación o resultado; casos de colisión, caducidad, revocación y fallo, con auditoría y sin secretos. |
| Semana 17 · laboratorio e incidentes | Validar los contratos sobre equipos autorizados y el flujo detección → ticket → notificación → resolución. Probar correo real de tickets y sus reintentos; medir los plazos y la comparación manual/CSV. | Itamar en monitoreo/tickets, Francisco en cambios y Bastián en integración y mediciones. | Versión y entorno registrados, resultados reproducibles, destinatarios verificados y mediciones de 60 s, menos de 2 min y meta del 70 % según el criterio aplicable. La disponibilidad del laboratorio es una dependencia, no se presupone. |
| Semana 18 · entrega | Construir y arrancar el despliegue completo, validar PostgreSQL/migraciones y TLS/nginx, ejecutar CI y ensayo de demostración; cerrar trazabilidad y documentos de seguimiento. | Los tres, por sus módulos; Francisco coordina la entrega. | Instalación reproducible, evidencias por criterio, revisión de pares y PR aprobado, lista explícita de pendientes y aceptación documentada de las HU que cumplan todo el DoD. Promover a `main` requiere una instrucción de entrega posterior. |

La revisión de candidatas como HU001–HU003 y HU019 puede comenzar en paralelo desde la semana 15; no es necesario esperar al final para reunir evidencia y aprobación de pares. Si un bloque se retrasa, se revisan prioridades y alcance explícitamente; no se descuentan fracciones de HU ni se inventa un porcentaje de avance. MFA, Telegram y WebSocket no se añaden como requisitos de este cierre: el backlog permite polling y los otros dos no forman parte de las 19 HU. Los cambios operativos de este plan y las modificaciones del Word o de la presentación para reflejar un nuevo corte quedan para el siguiente trabajo, una vez revisada la propuesta.

**Cierre de feria e inicio de la siguiente, primera etapa de cambios.** Agregar al bloque de la semana 16, después de vincular reservas y planes, una vista previa de cierre por feria. El administrador revisa y confirma el listado exacto de propuestas, trabajos y reservas afectados. El cierre impide nuevas confirmaciones de esa feria, cancela el trabajo que aún no comienza y libera las reservas sin uso. Si hay un trabajo activo, espera su resultado. Si hay un resultado incierto, exige conciliación antes de liberar la reserva o dar por cerrado el ámbito. El proceso debe poder retomarse y conservar el historial y la auditoría. La feria siguiente inicia con su propio ámbito y sin propuestas ni reservas heredadas.

El reintento de un lote dentro de la misma feria conserva las filas verificadas y se retoma desde la primera pendiente después de conciliar cualquier resultado incierto. Si el lote no se puede retomar, el operador prepara un listado nuevo con las filas pendientes. En el cierre, inventariar por separado los SSID aplicados y cualquier configuración que deba retirarse de UniFi. Acordar qué recursos se retiran y cuáles se reutilizan antes de implementar su retiro como un plan confirmado y verificable. Mantener las VLAN existentes en este alcance.

En semana 17, ensayar el cierre y la apertura con una feria ficticia, incluyendo trabajo activo, resultados inciertos, repetición del cierre y aislamiento entre ferias. Validar en laboratorio cualquier retiro de configuración que se acuerde. En semana 18, incorporar el recorrido y su evidencia al ensayo de entrega.

Publicación verificada: `origin/dev` recibió la integración hasta `2ce2967`, con el árbol de trabajo limpio y `main` en `b917996`. La [primera ejecución de seguridad en GitHub Actions](https://github.com/FranciscoDiazPinto/Diktya/actions/runs/43630420016) terminó en fallo sin iniciar pasos en los jobs de pruebas, análisis y despliegue. La anotación del check de pruebas indica: «The job was not started because your account is locked due to a billing issue.» Es un bloqueo externo de la cuenta de GitHub, no un resultado de las pruebas del código; requiere resolver la situación de facturación de la cuenta y volver a ejecutar el workflow. No se modifica facturación, runners ni configuración del workflow para eludirlo. Las verificaciones locales del código y la validación de configuración de Compose siguen siendo las registradas arriba; el CI remoto aún no está acreditado.

### Primer bloque de estabilidad en rama nueva del 14 de noviembre

Por solicitud del usuario se crea `fix/estabilidad-worker-y-verificacion` desde `dev` `39a1a1a`. Se implementan las cuatro correcciones de estabilidad propuestas, sin promover la rama ni modificar el alcance académico, el Word, la presentación, `.env` o la base local del usuario.

- **Cola de aprobaciones.** Se retiran de la selección los planes vencidos y se persiste `expired` con auditoría. Un rechazo definitivo previo a ejecutar pasa a `rejected`; la transición exige que siga `confirmed`. Un plan ocupado (`PlanBusy`) conserva la aprobación, al igual que los errores transitorios mientras esté vigente. La regresión reproduce veinte aprobaciones vencidas y una vigente, verifica que esta última se ejecuta una sola vez y que no se repiten los eventos de vencimiento. Los permisos revocados se rechazan una vez.
- **Exclusión activa y recuperación.** Los servicios de ejecución y conciliación comparten una exclusión por tipo/ID de plan en `changes.execution`: advisory lock de sesión de PostgreSQL con conexión dedicada, o `flock` junto a la base SQLite local en Unix. No depende de un TTL ni de los commits de negocio. Se distingue del lease durable por recurso, que se conserva ante interrupción hasta conciliar. Los tres tipos de plan registran `execution_started_at`: la recuperación ya no se calcula desde la aprobación. Se prueban las tres operaciones pausadas durante una escritura simulada: tanto la conciliación directa como otro ciclo de worker respetan al propietario activo, incluso si la ejecución se marca como antigua.
- **Reinicios sin evidencia.** Estar `ONLINE` sin observar caída real o uptime menor deja `uncertain`, mantiene el bloqueo y abre incidente. Una consulta fallida o un estado desconocido no se interpretan como caída; `OFFLINE` seguido de `UNKNOWN` tampoco es retorno. Se guarda `uptime_before`. Al conciliar un equipo en línea, un uptime menor acredita el reinicio; sin evidencia, termina `unverified`, libera el bloqueo sin repetir la orden y conserva resultado de auditoría incierto. La interfaz diferencia ambos resultados y no ofrece volver a confirmar un plan terminado.
- **Supervisor y legibilidad.** La navegación de Tickets acepta `monitoring:read`, igual que su controlador y la consulta de incidentes del backend; conserva el modo de solo lectura. Se corrige el texto blanco heredado sobre fondo claro de los botones de soporte/CSV mediante el color de texto del tema. No se amplían permisos de escritura.

La migración nueva `021_execution_ownership` agrega inicio de ejecución y uptime previo. Preserva datos y leases; los `executing` heredados reciben la fecha de migración como inicio del plazo de recuperación. El downgrade se rechaza mientras haya trabajos pendientes de conciliación. Para desplegar: detener API y todos los workers, respaldar, migrar y arrancar todos los procesos con la misma versión. PostgreSQL requiere conexión directa o pooling de sesión; SQLite requiere compartir la base y su directorio local de exclusiones. Los archivos de exclusión se excluyen de Git y del contexto Docker.

**Verificación final:** 667/667 pruebas backend y 106/106 frontend aprobadas. Se incluyen 18 pruebas backend adicionales y dos frontend frente al corte anterior, además de ajustar los dos casos que antes aceptaban un reinicio sin evidencia. PostgreSQL 16.15 temporal, con socket privado y sin puertos TCP: exclusión entre sesiones, commits/rollback, excepciones, proceso vivo y muerte del propietario. SQLite verifica los mismos casos. La migración se prueba en ambos motores desde 020, con datos y un lease heredados, backfill, rechazo de downgrade inseguro, downgrade una vez conciliado y nuevo upgrade. La primera ejecución de las nuevas pruebas de migración falló por un `fingerprint` omitido en el fixture; se corrigió el fixture y las siete pruebas de migración y la suite completa pasaron. No se altera una migración histórica.

En Chrome, con usuarios y base ficticios, se comprobó ingreso del Supervisor, acceso a Tickets y lectura del historial sin controles de gestión. Se recargó la demo para comprobar los botones con el color corregido. La automatización nativa del navegador se interrumpió antes de completar la inspección visual de la tarjeta `unverified`; su resultado y ausencia de controles de confirmación/reintento sí están cubiertos por las pruebas ES. El servidor de demostración no cargó `.env` ni credenciales de integración. No hubo contacto con SMTP, proveedores LLM, UniFi u OPNsense reales.

El job de pruebas de CI incorpora un PostgreSQL 16 aislado y `NETBOT_TEST_POSTGRES_URL` para ejecutar también las regresiones PostgreSQL. Esa variable es exclusiva de pruebas; sin ella se omiten esos casos. No se ha publicado esta rama ni se acredita una corrida remota: el bloqueo externo de facturación registrado arriba sigue pendiente de resolución por el titular de la cuenta.

Los dos P1 de la revisión anterior quedan corregidos y probados en esta rama; `dev` y `main` aún conservan el código previo. Continúan pendientes de acuerdo D01–D08, React frente a ES, CSV y reserva por ámbito. El siguiente bloque propuesto es vincular la reserva al cambio y completar edición de SSID en lote con recuperación acordada; laboratorio, correo de tickets, metas temporales/70 %, despliegue y aceptación de HU siguen sin acreditarse. Este trabajo no descuenta puntos del burndown ni da historias por aceptadas.

### Migración del frontend a React (14-11-2026)

Por solicitud del usuario se crea `feat/frontend-react` desde `main` `56956d4`, en el worktree `work/netbot-react`. Las modificaciones documentales y las presentaciones locales del otro worktree se conservan. La entrada ahora es `frontend/src/main.jsx`, React 19.3.1 y Vite 8.3.8, con versiones exactas y lockfile npm. Se compila a `frontend/dist`; ya no se sirve la carpeta de fuentes con `http.server`.

React posee las pantallas de invitados/login/workspace, la navegación por hash y los componentes de métricas, interfaces, clientes y firewall. Los hooks controlan sesión en memoria, expiración por JWT y visibilidad de la pestaña, intentos de login cancelados, polling y resultados tardíos. Las vistas de chat, soporte, inventario/planos, CSV, reservas, cambios, auditoría, usuarios y agentes tienen formularios JSX estables y reutilizan sus controladores funcionales existentes. Estos se adaptan mediante un efecto y un ámbito de montaje que retira listeners, cancela timers e invalida la sesión al desmontar. No se afirma que todos los controladores se hayan reescrito a estado declarativo de React. Los módulos antiguos de composición/sesión/navegación/monitoreo se conservan solo para regresiones y quedan fuera de la entrada de producción.

Se conservan confirmación separada de los cambios, aislamiento por actor y conversación, estados de reinicio incierto/no acreditado, limpieza de credenciales al salir de Mi red y ausencia de tokens en almacenamiento persistente. La API se consume en el mismo origen; Vite usa un proxy local configurable con `NETBOT_DEV_API_TARGET`, y producción conserva el proxy HTTPS. La CSP de producción no habilita scripts inline ni eval. La excepción de preámbulo/HMR se aplica solo al HTML del servidor de desarrollo.

El proxy de Compose ahora construye el frontend mediante una imagen de varias etapas (Node 24 y nginx) que contiene únicamente el resultado compilado. Las plantillas nginx sirven `dist` y permiten descargar la plantilla CSV pública. CI incorpora `npm ci`, ambas suites frontend, compilación, auditoría npm y construcción de la imagen. No se modifican los contratos ni el código del backend, configuración local, credenciales, bases existentes o documentos académicos.

Verificación local: 105 regresiones de controladores y 17 pruebas React aprobadas; 663 pruebas backend aprobadas y cuatro PostgreSQL omitidas en esta ejecución aislada. Los tests React montan la aplicación con sus controladores reales e incluyen roles admin/Supervisor/cliente/técnico, navegación y deep links, chat, credenciales tardías, expiración, perfil fallido y limpieza de timers/listeners. `npm run build` y `npm audit` pasan sin vulnerabilidades reportadas al corte. Imagen frontend construida con `npm ci` dentro de Node 24, configuración Compose validada con datos sintéticos y plantilla nginx/TLS validada en contenedor con certificados temporales.

En Chromium se recorrieron las 16 vistas como administrador contra una API real con SQLite y usuarios ficticios, tanto en Vite como en el bundle de producción. Se revisaron login/logout, métricas simuladas, Tickets de Supervisor en modo lectura, tarjeta de reinicio no acreditado sin reintento y menú móvil. Sin errores de página ni infracciones CSP en el recorrido de producción. No hubo contacto con UniFi/OPNsense, SMTP ni proveedores LLM externos. La migración técnica no acredita latencia de laboratorio, revisión de pares, aceptación integral de HU005 ni CI remoto. La rama no se integra ni publica automáticamente.

### Acceso Google Workspace en frontend React (16-11-2026)

El usuario solicita implementar en `feat/frontend-react` el acceso futuro con correos corporativos de Google. Se añade Google Identity Services al login React y verificación de ID token en FastAPI mediante `google-auth` oficial. Desactivado por defecto: requiere `GOOGLE_LOGIN_ENABLED`, `GOOGLE_CLIENT_ID` y lista JSON explícita de `GOOGLE_ALLOWED_DOMAINS`; no se asume el dominio real de Diktya ni se crean credenciales Google Cloud. El ID de cliente es público y no se utiliza client secret. Los orígenes JavaScript autorizados y las políticas Workspace deben configurarse antes de la prueba real.

El backend valida firma, emisor, audiencia, tiempo, nonce, correo verificado y dominio Workspace exacto. Solo admite usuarios de personal ya creados y activos (`admin`, `tecnico`, `operador`, `visor`), conservando permisos y asignaciones del servidor. La primera entrada vincula el `sub` estable de Google a la cuenta local; otra identidad no puede apropiarse de esa vinculación mediante un correo reciclado. No hay registro automático, elevación por dominio ni roles aceptados del token o del navegador. Las sesiones emitidas son las propias de NetBot y mantienen expiración y revocación; suspender una cuenta únicamente en Google no revoca sesiones NetBot ya emitidas.

La migración `022_google_login` agrega identidades y desafíos de cinco minutos, almacenando solo hashes del secreto y del nonce. El desafío se consume atómicamente antes de esperar por certificados Google; luego se revalidan cuenta y roles bajo la exclusión administrativa. Se rechazan repetición, expiración y callbacks cancelados o duplicados. La auditoría registra vínculo/éxito/denegación sin tokens ni correos. Las rutas tienen límites por origen/globales y respuestas sin caché. El frontend solo carga el SDK cuando el servidor habilita Google y conserva la alternativa con contraseña. La CSP de producción permite los recursos específicos de Google Identity Services, sin scripts inline ni eval.

Verificación: suite backend aislada, 696 aprobadas y cinco casos PostgreSQL omitidos en esa ejecución; la nueva migración se validó después también contra PostgreSQL 16 temporal sin puertos TCP (dos casos SQLite/PostgreSQL aprobados), con preservación de usuarios, upgrade y rechazo de downgrade cuando hay identidades vinculadas. Frontend: 105 regresiones de controladores y 23 pruebas React aprobadas. Incluyen sesión Google, cancelación, callback tardío, duplicación, expiración y login local disponible después de una denegación. Las pruebas de firma usan certificados RSA generados localmente con la biblioteca real y verifican audiencia, emisor, vencimiento y firma alterada; también se prueba consumo concurrente del desafío con una única sesión ganadora. `npm run build`, `pip check` y auditoría del lockfile backend pasan, sin vulnerabilidades conocidas reportadas al corte. Las imágenes de API y frontend se construyeron con sus lockfiles actualizados.

En Chromium se revisó la versión compilada con API y base temporales: Google simulado, sesión NetBot, logout y login local, sin errores de página/CSP. El SDK y la identidad Google se simularon únicamente en el proceso privado de QA, sin agregar un bypass o modo de validación falsa al código del producto. No hubo autenticación real con Google, acceso a Workspace, correos ni infraestructura. La configuración local y las bases del usuario se conservan; este trabajo no acredita MFA, Google Cloud configurado ni aceptación académica y no se integra en `main` automáticamente. Configuración y límites completos en `src/docs/epica-001-autenticacion-roles.md`.


### Acta semanal del 14 de noviembre de 2026

Tras las integraciones autorizadas, el bloque de estabilidad quedó en `dev` (`d9ebe10`) y se promovió a `main` (`5a3ec77`); ambos cortes contienen el mismo árbol. En la rama documental `docs/acta-avance-2026-11-14` se crea `Fase 2/Evidencias Grupales/Acta Control de Avance 2026 11 14.docx`, usando como modelo el acta corregida del 09/11. Corresponde a la semana 14 de 18 y registra el avance y los pendientes de las 19 HU, las 667 pruebas backend y 106 frontend del bloque de estabilidad, y los límites de validación con simulaciones. No acredita aceptación integral de historias.

Se conservan el formato institucional y las cuatro páginas del modelo, verificados mediante render e inspección visual. Asistencia, observaciones docentes y tablas de acuerdos anteriores y nuevos permanecen vacías para el profesor. El acta del 09/11, el Word del backlog y la presentación conservan sus archivos originales. Esta tarea no modifica código, configuración ni bases locales.

Por indicación del usuario, las evidencias del acta señalan que se adjuntará un video de demostración en el repositorio, sin atribuir responsable ni fecha de publicación y sin darlo por adjunto actualmente.

### Integración en dev del 16 de noviembre de 2026

Por solicitud del usuario, `dev` incorpora `main` hasta `a5a8d91` y la rama `feat/frontend-react` hasta `29a0419` mediante el merge `89e1fc8`. Incluye React/Vite, acceso opcional Google Workspace, migración 022, acta actualizada del 16, autoevaluación de Francisco Díaz, PPT resumida con aportes y videos. Se conservan los resultados de validación de la rama de front descritos arriba; la integración no modifica su código ni añade aceptación de HU o validación real de Google/UniFi. Google sigue desactivado hasta completar su configuración.

Se incorporan los cambios locales de presentaciones: traslado de `NetBot_Presentacion_Fase2.pptx` a la raíz, incorporación de `Netbot_Presentacvion_fase3.pptx` y eliminación de las tres variantes locales anteriores de Netbot2; las versiones resumidas publicadas se conservan. El acta del 16 usada en esta integración es la versión revisada de main, no la copia local renombrada que aún contiene la fecha del 14. No se trasladan secretos, bases ni archivos temporales.

### Modernización del frontend del 17 de noviembre de 2026

En `feat/frontend-react`, sincronizada con `dev` hasta `325f13e`, se implementa el plan revisado con Modern Web Guidance. Se serializan los ciclos de monitoreo (seis recursos paralelos, intervalo de cinco segundos tras terminar y plazo de 15 segundos), se propaga cancelación hasta fetch y se pausa al ocultar la pestaña. Se mantienen la exclusión por sesión y el rechazo de respuestas tardías; el ciclo de notificaciones permanece independiente.

La navegación móvil pasa a un desplegable no modal con `hidden`, cierre explícito, Escape y devolución del foco, cierre al salir del panel y adaptación al cambio de tamaño. Se agrega salto al contenido sin alterar el hash, títulos por vista, nombres/encabezados de tablas y muestras accesibles del gráfico WAN. Se sustituyen los dos vaciados con innerHTML detectados en el módulo histórico de regresiones. No se reescriben los controladores funcionales ni se alteran autenticación, permisos o operaciones de red.

Verificación: 105 pruebas de controladores y 30 React aprobadas (135 en total), compilación Vite correcta y revisión en Chromium de la compilación con API/base de demostración y datos ficticios. Se comprueban red lenta sin solapamiento, timeout y recuperación, pausa/cancelación por visibilidad, cambio de ventana, señales hasta fetch, Escape/foco, cambio de tamaño y nombres de tablas/datos del gráfico. El escáner vuelve a informar cero patrones entre sus 52 reglas de 38 guías (aproximadamente el 20 % del catálogo); esto no equivale a una auditoría completa ni a aceptación WCAG. No se usaron cuentas reales ni infraestructura de red.

### Verificación del cierre de feria y lotes (23-11-2026)

Desde la rama de tarea se consultaron sistema e inventario VLAN de OPNsense con la configuración de integración. Ambas lecturas respondieron correctamente, con origen OPNsense y sin incidencias. La lectura de AP UniFi falló en la validación TLS. Falta verificar la confianza del certificado y el nombre del endpoint, y configurar el acceso de aprovisionamiento del laboratorio. No se registraron direcciones, sitios, inventarios ni secretos. No se efectuaron escrituras de red.

Se validaron las migraciones hasta 025 y los bloqueos de ejecución en SQLite y PostgreSQL 16 temporal. Las pruebas de Google y LLM pasan con el modelo de entorno local excluido. El inicio de sesión Google consume el desafío y obtiene su nonce en la misma sentencia de borrado.

Ensayo Docker Compose de producción: se construyeron las imágenes de API y React/nginx y se inicializó un PostgreSQL 16 nuevo con su rol de aplicación. Se aplicó Alembic hasta `025_vlan_batch_plans` y arrancaron base, API, worker y proxy. Pasaron el chequeo de salud de API/base, `nginx -t`, la carga del HTML compilado por HTTPS y el inicio de sesión desde el proxy con un certificado de prueba validado por el cliente. Se usaron un proyecto Docker separado, puerto local efímero, credenciales sintéticas y monitoreo simulado. Se retiraron los contenedores, volúmenes y archivos de configuración de prueba. El ensayo no valida el certificado del rack, SMTP ni escrituras UniFi.

La migración 026 se verificó con un registro de reserva preexistente, en SQLite y PostgreSQL 16 temporal. Dos sesiones comprueban que el vencimiento y un segundo plan respetan la protección persistida. El downgrade se rechaza mientras exista una protección. Después de asignar la reserva, el downgrade conserva su estado y se puede volver a aplicar la migración. Pasaron las 17 pruebas de migraciones y bloqueos con ambos motores.

Un handshake HTTPS sin credenciales confirmó que el endpoint UniFi configurado presenta un certificado autofirmado y carece de una CA configurada en la aplicación. El SMTP general de tickets no está configurado en el entorno consultado. La revocación durante la consulta previa al cambio de VLAN se probó desde una segunda sesión de base de datos: el worker detiene el plan antes del PUT y evita iniciar recuperación como si ya hubiese escrito. Pasaron 67 pruebas de cambios, recuperación y agentes para este ajuste.

La prueba integral del lote usa la API y el worker reales de NetBot, con un controlador simulado. Verifica ausencia de escrituras antes de confirmar, parada tras el fallo de la segunda fila, conservación del primer cambio y nueva confirmación para ejecutar solo las filas 2 y 3. Pasaron 55 pruebas de agentes, cambios VLAN y estabilidad del worker.

Recorrido visual de feria en Chrome con la compilación React y la API real sobre una base y un inventario sintéticos: inicio de sesión, revisión y confirmación del cierre, apertura del siguiente ámbito y actualización de ambos selectores de Aprovisionamiento. Se inspeccionó el formulario en escritorio y a 390 px de ancho, sin desbordamiento horizontal ni excepciones de página. El ensayo no usó equipos, datos ni credenciales de la feria real.

Se ejecutó el recorrido de incidente a correo de resolución con el agente real de tickets y un servidor SMTP temporal en loopback. STARTTLS validó un certificado de prueba. Una respuesta 451 dejó los correos pendientes y los avisos internos disponibles. Tras el plazo de reintento se entregó un mensaje a cada destinatario ficticio vigente y, al recuperar el AP simulado, un mensaje de resolución. La corrección de reautorización consulta el rol y el ámbito antes de cada correo. Las 45 pruebas de tickets y arquitectura incluyen la revocación de un destinatario mientras se envía el correo anterior. El proveedor SMTP operativo sigue sin configurarse en el entorno consultado.

### Matriz de cierre del DoD al 25 de noviembre de 2026

Corte de código `740f764` en `feat/cierre-feria`. Fuente académica: [Definition of Done, revisión 01](../../Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_04-_Definition_of_Done.docx). La evidencia indicada corresponde a código, pruebas locales o ensayos identificados arriba. Para las 19 HU falta acreditar el criterio común de PR aprobado por otro integrante sobre esta entrega y cotejar los diagramas y modelos exigidos con la versión final. Los estados académicos y puntos aceptados requieren un corte del equipo.

| HU | Evidencia local | Validación o brecha pendiente |
|---|---|---|
| 001 | Login, sesiones, auditoría y expiración en `test_auth_api.py`, `test_auth_epic_closure.py` y pruebas React. El ensayo Docker comprobó ingreso HTTPS. | Validar Google Workspace en su entorno si se activa el acceso opcional. |
| 002 | Administración de usuarios, último administrador, revocación y auditoría en las suites de autenticación. | Revisar en navegador el feedback específico junto al campo afectado en los casos del DoD. |
| 003 | Permisos en servicios, API, chat y vistas. Las pruebas cubren roles y operaciones concretas. | Comprobar cobertura completa contra la matriz de endpoints protegidos, incluidas las rutas de feria y lotes. |
| 004 | Clientes de consulta, caché y datos desactualizados probados en `tests/monitoring/`. Sistema y VLAN se leyeron desde OPNsense real. | Resolver confianza TLS de UniFi y comprobar inventario completo y degradación con la configuración objetivo. |
| 005 | React, polling y recuperación probados. El endpoint de AP tiene paginación. | Medir el retraso de extremo a extremo contra UniFi y cotejar qué endpoint de métricas exige el criterio académico de paginación. |
| 006 | Alertas, inventario, planos y resiliencia con cobertura en `tests/monitoring/`. | Demostrar con datos de laboratorio el AP sin ubicación y la ordenación por severidad en el recinto objetivo. |
| 007 | Chat con historial de servidor, herramientas y propuestas confirmadas por API. Se prueban permisos y fallos simulados de proveedores. | Demostrar consultas con lecturas vigentes del laboratorio y sus marcas temporales. |
| 008 | Cargas, validación, selección, confirmación y reanudación de altas probadas con inventario simulado. | Ejecutar una carga en un ámbito UniFi de laboratorio y conservar evidencia por fila. |
| 009 | La confirmación adquiere una exclusión durable por VLAN para altas, cambios individuales y lotes. Si hay una reserva local compatible, se vincula por ID. Se probaron vencimiento y protección durante ejecución en SQLite y PostgreSQL. | Completar el recorrido del técnico y acordar si el DoD exige una reserva local previa además de la exclusión adquirida al confirmar. |
| 010 | Cambio individual y por lote con confirmación, orden, auditoría y resultados. El worker real se probó con controlador simulado. | Validar el PUT y la conservación de los campos existentes en UniFi. Precisar el alcance académico de reasignar VLAN a un dispositivo frente al flujo Wi-Fi vigente. |
| 011 | Reinicio confirmado, exclusión por dispositivo, límite configurable y estados diferenciados en `test_device_restart.py`. | Validar un AP de laboratorio y la recepción de su alerta/ticket ante un tiempo de espera agotado. |
| 012 | Verificación, reintentos de lectura, compensación, conciliación y escalamiento probados con respuestas controladas. | Acreditar las recuperaciones sobre la versión real del controlador. |
| 013 | Auditoría agregada, filtros, exportación y vista propia en `test_unified_audit.py` y pruebas de migración/despliegue. | Contabilizar todas las acciones de la entrega contra la trazabilidad exigida y verificar los privilegios del despliegue objetivo. |
| 014 | Clasificación, deduplicación y generación en un ciclo del agente en `test_ticket_incidents.py` y ensayo de SMTP local. | Medir los dos minutos desde una detección en infraestructura objetivo. |
| 015 | Avisos internos, reintentos, reautorización por rol y ámbito y entrega STARTTLS a buzones ficticios. | Configurar SMTP de tickets y verificar recepción operativa. Revisar la interpretación del alcance de destinatarios del DoD junto con el aislamiento por red. |
| 016 | Transiciones, comentarios, motivo de cierre, escalamiento y resolución probados en `test_ticket_incidents.py`. | Demostración con el equipo y cotejo del historial del ticket respecto del caso de uso académico. |
| 017 | Agente en segundo plano, alertas de fuente y supresión durante reinicios planificados con simulaciones. | Medir la detección de una caída de AP en menos de dos minutos en infraestructura. |
| 018 | Trazas, orquestación y aislamiento de fallas. Pruebas de los recorridos de cambio, lotes e incidente. | Validar el criterio de reservas de HU009 y demostrar ambos recorridos con las integraciones operativas. |
| 019 | Selección de OpenRouter y Claude, errores simulados y configuración en `.env.example`. | Probar la configuración autorizada de laboratorio con el proveedor operativo elegido y el flujo de indisponibilidad. |

**Peticiones vigentes.** El cierre de cambios y la apertura del siguiente ámbito pasaron en Chrome con API real y datos sintéticos. Se cancelan trabajos sin iniciar, se conservan estados inciertos hasta conciliación y se liberan reservas vinculadas elegibles. La eliminación de SSID aplicados está pendiente de una decisión sobre qué recursos se retiran o reutilizan. Los lotes de VLAN preservan las filas verificadas y la reanudación prepara una nueva aprobación a partir de la primera pendiente. La aceptación de estas operaciones sobre UniFi real necesita la CA confiable, acceso de aprovisionamiento y recursos de laboratorio autorizados.

Verificación de `740f764`: 724 pruebas de backend aprobadas y seis omitidas desde una copia limpia, 138 pruebas de frontend aprobadas y compilación de producción correcta. Las 17 pruebas de migraciones y bloqueos pasaron con PostgreSQL 16 temporal, con Alembic hasta `027_vlan_batch_reservation`.

La revisión de cierre reprodujo el hallazgo B314 de Bandit en el lector Excel de `main` (`de92d65`). Con el parser restringido y la regresión para DTD, pasaron 725 pruebas de backend y se omitieron seis en el entorno sin PostgreSQL. Bandit 1.9.4 y la auditoría del archivo de dependencias pasaron localmente. La comprobación remota queda pendiente de un corte publicado.

### Ensayo del PMV local

La instancia de demostración usa una base temporal y un usuario visor. Se verificaron lecturas reales de OPNsense y UniFi por ZeroTier. UniFi directo presentó el certificado verificado y el colector cargó equipos, VLAN y SSID. El gráfico WAN y las estadísticas parciales del firewall consultaron el NOC en transacciones de solo lectura con TLS y SCRAM vinculado al canal. OPNsense siguió entregando los eventos del firewall. El chat respondió una consulta general con OpenRouter. Las escrituras UniFi y el envío de correos estaban deshabilitados. El ensayo acredita el recorrido local de consulta y queda pendiente la aceptación de pares y el despliegue de entrega.

### Revisión de diferencias con main

Tickets y Google Workspace ya forman parte de la rama de cierre. Se recuperaron de `main` el alta separada de clientes y los avisos de monitoreo ante lecturas parciales o permisos insuficientes. Una cuenta histórica con roles mezclados conserva el perfil de cliente para permisos, chat y Google. El inicio de sesión Google conserva el consumo atómico del desafío de la rama de cierre. Las notificaciones de tickets conservan el aislamiento por red y la reautorización al enviar.

Para la prueba operativa de Google falta configurar el ID web de OAuth y los dominios Workspace autorizados. Los avisos internos de tickets y su ciclo se pueden probar en local. Para acreditar el correo se debe habilitar el envío y probarlo con un destinatario autorizado.


### Verificación local de permisos y auditoría

HU003 tiene pruebas HTTP de rechazo por falta de sesión o permisos en el cierre y catálogo de feria y en las operaciones de lotes VLAN. HU013 correlaciona los eventos operativos con los identificadores registrados de planes, lotes, ámbitos y redes, en la API y en el CSV. Se conserva el alcance por actor de la auditoría personal y se omiten los detalles privados. Queda pendiente el cotejo completo con el DoD y la revisión de pares.

HU002 y HU016 cuentan con recorridos locales de validación. En Usuarios se comprobó error por campo y foco en alta y edición. En Tickets se comprobó autoasignación, comentario, rechazo del motivo insuficiente y cierre con historial que identifica fecha y actor para gestión. Se probaron los controladores en Chrome con registros sintéticos y los contratos en las suites de autenticación y tickets. La aceptación formal sigue sujeta a revisión de pares.

HU019 presenta estados diferenciados en Estado del sistema para configuración ausente, credencial rechazada, límite de uso y tiempo de espera. El diagnóstico del proveedor se muestra sin esperar la lectura de agentes. Las pruebas locales simulan las respuestas y cubren actualizaciones concurrentes. La comprobación con el proveedor del despliegue sigue pendiente.

### Evidencia de pruebas de mutación del aprovisionamiento

El 1 de diciembre de 2026 se evaluó el commit `465243f` con Python 3.12 y pytest. Las pruebas corrieron en una copia temporal del código versionado, con SQLite, controladores simulados y cuentas ficticias. Se aplicó una mutación por vez y se restauró el archivo antes de la siguiente ejecución. No se usaron equipos ni credenciales operativas.

| ID | Regla y modificación temporal | Prueba existente | Fallo observado |
| --- | --- | --- | --- |
| M01 | En `confirmed_ids` de `app/changes/queue.py`, retirar el filtro `model.status == "confirmed"`. | `tests/test_ssid_vlan_change.py::test_confirmed_vlan_batch_queues_only_the_next_row` | La cola debía quedar vacía al pasar la primera fila a `uncertain`. El mutante devolvió una fila. |
| M02 | En `authorized_scope` de `app/changes/ssid_service.py`, reemplazar la condición de denegación por `if scope is None:`. | `tests/test_ssid_plans.py::test_technician_cannot_configure_scopes_or_use_unassigned_scope` | Tras quitar la asignación al técnico, la API devolvió 201 en vez de 404 al intentar crear el plan. |
| M03 | En `SsidPlanService.validate`, reemplazar por `if False:` la condición que rechaza un `proposal.network_id` ausente de `options['networks']`. | `tests/test_ssid_plans.py::test_scope_resources_are_revalidated_on_api[network_id-foreign-network]` | Una red ajena al inventario autorizado obtuvo 201 en vez de 409. |
| M04 | En `execute_vlan_change`, sustituir el cálculo de `outcome` después de verificar el cambio por `outcome = 'completed'`. | `tests/test_ssid_vlan_change.py::test_h10_v11_restores_the_confirmed_previous_vlan_when_verification_fails` | Cuando falla la verificación, se esperaba `rolled_back`. El mutante devolvió `completed`. |

**Resultado.** La línea base pasó con 4 pruebas. Cada ejecución mutada produjo una falla de aserción en la prueba indicada y salió con código 1. Tras restaurar el código volvieron a pasar las 4 pruebas. Se detectaron **4 de 4 mutantes manuales seleccionados**. El resultado se limita a estas cuatro reglas y a las condiciones de los ensayos.

Para reproducir, preparar una copia limpia del commit y ejecutar desde `src/`, con las dependencias del proyecto instaladas:

```sh
python -m pytest -q \
  'tests/test_ssid_vlan_change.py::test_confirmed_vlan_batch_queues_only_the_next_row' \
  'tests/test_ssid_plans.py::test_technician_cannot_configure_scopes_or_use_unassigned_scope' \
  'tests/test_ssid_plans.py::test_scope_resources_are_revalidated_on_api[network_id-foreign-network]' \
  'tests/test_ssid_vlan_change.py::test_h10_v11_restores_the_confirmed_previous_vlan_when_verification_fails'
```

Después, aplicar cada modificación en la copia aislada, ejecutar solo su prueba con `--tb=short` y restaurar el archivo. Repetir el comando completo para verificar la restauración. Para anexar una salida de pytest a la entrega, basta con conservar la aserción fallida y el resumen de la ejecución.
