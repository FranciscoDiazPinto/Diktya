# NetBot

Asistente para consultar y gestionar soporte de redes de eventos, con permisos por usuario y red.

## Código fuente y despliegue

El proyecto ejecutable está en [`src/`](src/). La [API y el ejecutor](src/app/), el [frontend React](src/frontend/src/), las [migraciones](src/migrations/) y las [pruebas de backend](src/tests/) se entregan juntos en este repositorio.

La [guía de despliegue](maquinasVirtuales/README.md) incluye Docker Compose para evaluación local y para instalar la API, el frontend y el ejecutor con integraciones reales. Las pruebas del laboratorio original requirieron un equipo autorizado en la red privada de ZeroTier.

## Estado implementado

- Autenticación y roles cliente, tecnico/operador, visor interno y admin.
- Acceso Google Workspace opcional para personal previamente autorizado, con dominio verificado y roles locales. Desactivado hasta configurar el cliente OAuth y aplicar la migración 022.
- Conversaciones privadas persistentes; admin no obtiene acceso a chats ajenos.
- Monitoreo de solo lectura mediante OPNsense y UniFi Network o datos mock: inventario persistido, disponibilidad, alertas, planos de cobertura y dashboard. Falta validarlo contra equipos reales.
- Entrega protegida de acceso Wi-Fi fuera del modelo y del historial.
- Tickets internos persistentes, automáticos desde incidentes, con criticidad, notificaciones y escalamiento. El correo requiere SMTP y no se probó contra un servidor real.
- Reservas VLAN locales con confirmación, vencimiento y paso a asignada al verificarse el cambio.
- Cambios controlados sobre UniFi: creación de SSID (individual o CSV), cambio de VLAN de un SSID y reinicio de equipos. Cada uno requiere propuesta, confirmación explícita y un worker separado que ejecuta, verifica y, si falla, restaura o abre un ticket. Deshabilitados por defecto.
- Orquestador de agentes con trazas, estado visible y aislamiento de fallas; auditoría de solicitudes, confirmaciones y resultados.
- Proveedor del asistente seleccionable (OpenRouter o Claude directo) con verificación de conexión.
- Despliegue en contenedores con proxy TLS (`src/docker-compose.prod.yml`).

Las pruebas automatizadas usan controladores simulados. En el laboratorio se verificaron el alta de un SSID UniFi, el envío del QR por correo y la recuperación Wi-Fi para un destinatario autorizado. La validación física integral del monitoreo, los cambios de VLAN y los reinicios sigue pendiente. Siguen pendientes: MFA, edición de SSID en lote, creación de VLAN/DHCP/reglas en OPNsense (fuera de alcance), plazos de retención y validación integral del DoD de HU005. Una interfaz activa no prueba disponibilidad de Wi-Fi e Internet.

## Desarrollo y arquitectura

Leer [AGENTS.md](AGENTS.md) y la [guía modular vigente](src/docs/arquitectura-modular.md) antes de modificar código. Las instrucciones para IA en [CLAUDE.md](CLAUDE.md) apuntan a la misma guía compartida.

El proyecto ejecutable está en `src/`. Es un monolito modular Python/FastAPI y SQLAlchemy, con PostgreSQL para despliegue y SQLite para desarrollo/pruebas. El frontend usa React y Vite, con compilación estática en `src/frontend/dist`. Login, navegación y métricas tienen componentes y hooks propios; los paneles funcionales conservan sus controladores ES aislados por montaje. El proveedor del asistente se usa únicamente desde el backend. En desarrollo, Docker Compose levanta PostgreSQL y la API y el frontend se arrancan por separado; `docker-compose.prod.yml` levanta el conjunto completo detrás de un proxy TLS.

Consultar [inicio local, migraciones y pruebas](src/README.md), [índice de documentación](src/docs/README.md) y [soporte al cliente](src/docs/soporte-cliente.md).

El [documento de arquitectura original](Arquitectura/LEEME_PRIMERO_ARQUITECTURA.md) conserva el diseño objetivo y distingue sus partes pendientes del código actual.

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

## Avance de carga CSV

La carga incluye validación, vista previa privada, selección y reservas locales. El alta verificada en el laboratorio fue individual. La ejecución masiva se documenta en el contrato CSV. Ver [contrato y límites CSV](src/docs/carga-csv.md).
