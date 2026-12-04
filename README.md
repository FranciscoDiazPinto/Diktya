# NetBot

Netbot permite a equipos técnicos monitorear redes de eventos, atender incidentes y preparar cambios desde el chat. Los invitados pueden consultar redes abiertas publicadas y los expositores autorizados pueden recuperar su acceso Wi-Fi por correo.

## Código fuente y despliegue

El proyecto ejecutable está en [`src/`](src/). La [API y el ejecutor](src/app/), el [frontend React](src/frontend/src/), las [migraciones](src/migrations/) y las [pruebas de backend](src/tests/) se entregan juntos en este repositorio.

La [guía de despliegue](maquinasVirtuales/README.md) incluye Docker Compose para evaluación local y para instalar la API, el frontend y el ejecutor con integraciones reales. Las pruebas del laboratorio original requirieron un equipo autorizado en la red privada de ZeroTier.

## Carpetas de entrega

- [Fase 1](Fase%201/) reúne las evidencias grupales e individuales de definición del proyecto.
- [Fase 2](Fase%202/) reúne las evidencias grupales e individuales de desarrollo. Los documentos de Netbot están en [Evidencias Proyecto (version Agil)](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/). La carpeta de cascada se conserva como referencia de la estructura del ejemplo.
- [Máquinas virtuales y Docker](maquinasVirtuales/) contiene los manifiestos y las instrucciones de instalación.

Los documentos vigentes de planificación son el [Product Backlog, revisión 07](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_02_Product_Backlog_Rev_07.docx) y el [Sprint Backlog](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_03_Sprint_Backlog.docx).

## Estado implementado

- Autenticación y roles de cliente, técnico, operador, visor interno y administrador.
- Acceso opcional con Google Workspace para personal autorizado. Requiere un cliente OAuth con el origen del portal registrado, un dominio permitido y una cuenta local con rol interno.
- Conversaciones privadas persistentes; admin no obtiene acceso a chats ajenos.
- Monitoreo de solo lectura con OPNsense y UniFi Network, con inventario, alertas, disponibilidad y planos de cobertura. El modo de evaluación usa datos simulados.
- Entrega protegida de acceso Wi-Fi. Un alta individual puede enviar un QR por correo después de que el ejecutor verifica el SSID. La recuperación de expositores exige confirmar un enlace enviado a un correo autorizado.
- Tickets internos con criticidad, notificaciones y escalamiento desde incidentes. El correo de tickets requiere un servidor SMTP. Las pruebas de correo del laboratorio cubrieron el acceso Wi-Fi.
- Reservas VLAN locales con confirmación, vencimiento y paso a asignada al verificarse el cambio.
- Cambios controlados en UniFi para crear SSID, reasignar un SSID a una VLAN existente y reiniciar equipos autorizados. Las escrituras están deshabilitadas por defecto.
- Orquestación de agentes con estado visible y auditoría de solicitudes, confirmaciones y resultados.
- Proveedor del asistente seleccionable (OpenRouter o Claude directo) con verificación de conexión.
- Despliegue en contenedores con proxy TLS (`src/docker-compose.prod.yml`).

## De la solicitud por chat al cambio verificado

1. En **Chat**, un técnico o administrador pide una propuesta. Para crear un SSID, el chat valida el ámbito, la VLAN existente, los AP autorizados y el perfil de seguridad.
2. Abre **Preparar revisión en el panel**, revisa la propuesta y confirma las filas que quieras aprobar.
3. Consulta **Registro de cambios**. Un ejecutor independiente toma las aprobaciones vigentes, revalida permisos e inventario y verifica el resultado en UniFi. Sin ejecutor activo, el plan queda pendiente hasta su vencimiento.

Para incluir un QR por correo en un alta individual, ingresa la contraseña y el destinatario en el formulario de creación antes de confirmar. El envío espera a la verificación del SSID.

## Qué puede reproducir la comisión

El despliegue Docker de evaluación arranca con datos simulados y permite recorrer el inventario, crear una feria, cargar planos, ubicar AP y aprobar un plan. El chat generativo, Google y el correo requieren configuración adicional. La instancia usada para grabar se preparó por separado con datos ficticios.

En el laboratorio autorizado por ZeroTier se comprobaron lecturas de inventario de UniFi y OPNsense, un alta individual de SSID, el envío del QR y la recuperación para un destinatario autorizado. Sigue pendiente validar de extremo a extremo el alta iniciada desde el chat contra equipos reales, los cambios de VLAN y los reinicios. La verificación del controlador acredita la configuración. Una prueba de conexión requiere un dispositivo cliente.

## Desarrollo y arquitectura

Leer [AGENTS.md](AGENTS.md) y la [guía modular vigente](src/docs/arquitectura-modular.md) antes de modificar código. Las instrucciones para IA en [CLAUDE.md](CLAUDE.md) apuntan a la misma guía compartida.

El proyecto ejecutable está en `src/`. La API es un monolito modular en Python con FastAPI y SQLAlchemy. Usa PostgreSQL en producción y SQLite en la evaluación. El frontend usa React y Vite, con compilación estática en `src/frontend/dist`. Login, navegación y métricas tienen componentes y hooks propios; los paneles funcionales conservan sus controladores ES aislados por montaje. El proveedor del asistente se usa únicamente desde el backend. En desarrollo, Docker Compose levanta PostgreSQL y la API y el frontend se arrancan por separado; `docker-compose.prod.yml` levanta el conjunto completo detrás de un proxy TLS.

Consultar [inicio local, migraciones y pruebas](src/README.md), [índice de documentación](src/docs/README.md) y [soporte al cliente](src/docs/soporte-cliente.md).

El [documento de arquitectura original](src/docs/Arquitectura/LEEME_PRIMERO_ARQUITECTURA.md) conserva el diseño objetivo y distingue sus partes pendientes del código actual.

## Integrantes del equipo y roles

| Integrante | Épicas a cargo | Rol / responsabilidad |
|---|---|---|
| **Francisco Díaz** | 001 · Autenticación y Roles<br>004 · Ejecución de Cambios | Seguridad base del sistema (login, roles y permisos) y lógica de ejecución de cambios sobre la infraestructura (VLAN, reinicio de dispositivos), incluyendo confirmación, verificación y rollback. |
| **Itamar Carrasco** | 002 · Monitoreo de Red<br>005 · Tickets y Notificaciones | Integración con las APIs de UniFi/OPNsense y dashboard de monitoreo; generación de tickets, clasificación de criticidad y notificaciones al equipo técnico. |
| **Bastián Herrera** | 003 · Chat, CSV y Reserva de VLAN<br>006 · Arquitectura Multi-Agente | Chat conversacional, carga masiva de SSIDs vía CSV y reserva de VLANs; diseño de la arquitectura de agentes en background que orquesta al resto de los módulos. |

Cada integrante es dueño de sus épicas de principio a fin (diseño, desarrollo e integración), en lugar de dividir el trabajo por capa técnica.

## Metodología de trabajo del equipo

El equipo trabaja bajo **Scrum**, con las siguientes prácticas:

- **Product Backlog** con épicas, historias de usuario y tareas priorizadas para el Producto Mínimo Viable (PMV).
- Desarrollo organizado en **sprints**, dentro de un cronograma total de **18 semanas**.
- **Revisión** de avances y pruebas de las funcionalidades desarrolladas al cierre de cada sprint.
- **Ajuste** continuo de la planificación y del Product Backlog según los resultados obtenidos.
- Distribución del trabajo por **épicas completas** (cada integrante lidera 2 épicas de extremo a extremo), en lugar de por capa técnica (frontend/backend/datos), favoreciendo la autonomía y la trazabilidad de cada bloque funcional.

## Organización técnica

Cada módulo posee sus datos y servicios. Los routers adaptan HTTP; los casos de uso autorizan, consultan y confirman operaciones; los adaptadores externos normalizan sus respuestas. El chat coordina servicios públicos y prepara propuestas con herramientas acotadas por permisos. La aplicación se compone en main/routes/lifecycle, sin dependencias inversas desde los dominios.

El frontend tiene componentes React, hooks de sesión/navegación/monitoreo y controladores por funcionalidad. Los cambios deben mantener sus límites y pasar las pruebas de arquitectura e aislamiento.

## Carga de CSV y Excel

Netbot admite CSV de aprovisionamiento y Excel de feria. La carga prepara una vista previa con las filas válidas, las VLAN candidatas y los AP elegidos. La aprobación y el ejecutor siguen el mismo recorrido de los planes individuales. Consulta los [formatos, reservas y límites de carga](src/docs/carga-csv.md).
