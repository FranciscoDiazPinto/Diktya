# NetBot

NetBot es una plataforma para administrar la red Wi-Fi de ferias y eventos desde un solo lugar. Reúne en un portal web el monitoreo de OPNsense y UniFi, un asistente conversacional que prepara cambios de red, la ejecución controlada de esos cambios, la gestión de incidentes y la atención de expositores e invitados.

Es el proyecto de la asignatura APT122 de Duoc UC, desarrollado por Francisco Díaz, Itamar Carrasco y Bastián Herrera con Scrum. Este repositorio contiene el código final, su documentación técnica y las evidencias académicas de las tres fases.

## El problema

En un evento grande, los puntos de acceso, las VLAN y los SSID se configuran a mano, equipo por equipo. Eso alarga el montaje y abre la puerta a errores como VLAN duplicadas, SSID mal configurados o equipos olvidados. Durante el evento no hay una vista central del estado de la red, las fallas se detectan por reclamos, los incidentes no se registran y los cambios no dejan rastro de quién los hizo ni de cómo revertirlos.

NetBot centraliza esa operación. Muestra el estado de la red en tiempo real, permite consultarla en lenguaje natural y aplica cambios solo después de una confirmación humana, con verificación y recuperación automática si algo falla.

## Usuarios

| Rol | Qué hace en NetBot |
|---|---|
| **Administrador** (`admin`) | Gestiona usuarios, roles, ferias y ámbitos. Aprueba cualquier cambio, concilia trabajos detenidos, es el único que puede reiniciar gateways y firewalls, y consulta la auditoría completa. |
| **Técnico** (`tecnico`, alias `operador`) | Opera las redes y ámbitos que tiene asignados: crea SSID, cambia VLAN, reinicia AP, carga archivos de feria y atiende tickets. |
| **Supervisor de evento** (`visor`) | Consulta en modo lectura el monitoreo global, el estado del sistema y los tickets de infraestructura. |
| **Cliente / expositor** (`cliente`) | Consulta sus redes asignadas, obtiene su acceso Wi-Fi protegido y abre tickets propios. |
| **Invitado** (sin cuenta) | Usa el chat de autoatención, obtiene el QR de las redes abiertas publicadas y, si es expositor registrado, recupera su acceso por correo. |

Los roles definen capacidades y las asignaciones limitan los recursos sobre los que se usan. El backend vuelve a comprobar ambos en cada solicitud y antes de cada escritura.

## Funcionalidades

### Autenticación, roles y auditoría

- Contraseñas Argon2, JWT de corta duración con refresh rotatorio y cookie `HttpOnly` para restaurar la sesión al recargar. Los tokens viven solo en memoria.
- Bloqueo temporal tras cinco intentos fallidos durante 15 minutos, revocación de sesiones al cambiar roles o contraseña y vida máxima de sesión configurable.
- Acceso opcional con Google Workspace para personal ya registrado, limitado a dominios autorizados y desactivado por defecto.
- Administración de usuarios desde el portal y desde un CLI; cada persona cambia su contraseña en **Mi cuenta**.
- Auditoría unificada con filtros, paginación y exportación CSV. Los técnicos consultan sus propias acciones.

### Monitoreo de red

- Lectura de OPNsense (sistema, interfaces, tráfico, clientes DHCP, firewall y VLAN) y de UniFi Network (AP, switches, SSID y VLAN). Ningún adaptador de monitoreo escribe en la red.
- Fuente NOC opcional, mediante una conexión PostgreSQL de solo lectura, para el historial de tráfico y las estadísticas del firewall.
- Inventario persistido, alertas por equipo y por fuente, disponibilidad por hora y marcas explícitas de datos desactualizados. Nunca se rellenan datos faltantes: lo desconocido se muestra como desconocido.
- Planos de cobertura por feria, con la ubicación de cada AP y su estado.
- El modo simulado se activa solo de forma explícita y se rotula como tal.

### Asistente conversacional

- Chat autenticado con conversaciones privadas y persistentes por usuario. Ni siquiera un administrador puede leer chats ajenos.
- Proveedor seleccionable entre OpenRouter y Claude (API de Anthropic), usado solo desde el backend. **Estado del sistema** muestra la salud del proveedor.
- Herramientas filtradas por permisos que consultan el estado de la red o preparan propuestas: tickets, reservas de VLAN, altas de SSID, cambios de VLAN, reinicios y configuración de ferias. Ninguna herramienta confirma ni ejecuta: toda propuesta se revisa y se confirma en el panel.
- Las claves Wi-Fi nunca pasan por el modelo, el historial ni la auditoría.

### Cambios controlados sobre UniFi

- Creación de SSID sobre VLAN existentes con AP elegidos explícitamente, cambio de VLAN de un SSID (individual o en lote) y reinicio de equipos.
- Todos siguen el mismo flujo: **propuesta → confirmación explícita → worker → verificación → restauración o escalamiento**.
- El proceso web nunca escribe en la red ni conoce la clave de escritura. Un worker independiente ejecuta las aprobaciones, revalida permisos e inventario, bloquea el recurso y relee el controlador para verificar el resultado.
- Si la verificación falla, se restaura la configuración anterior. Un resultado que no se puede acreditar queda `uncertain`, con el recurso bloqueado, hasta que un administrador lo concilia en modo de solo lectura. Las fallas abren tickets automáticamente.
- Las escrituras están deshabilitadas por defecto (`UNIFI_WRITE_ENABLED=false`).

### Carga masiva y ciclo de la feria

- Carga de CSV de aprovisionamiento y del Excel de la feria. Las filas válidas se revisan en una vista previa con la VLAN y los AP propuestos antes de aprobarlas.
- Reservas de VLAN con confirmación, vencimiento y paso a asignada cuando se verifica el cambio.
- Ciclo completo de la feria: alta con planos y AP, habilitación del ámbito, catálogo de SSID detectados, cierre con revisión de lo pendiente y apertura de la feria siguiente sin heredar planes ni reservas.
- Una alta individual puede enviar por correo un QR con el acceso Wi-Fi, una vez verificado el SSID.

### Tickets y notificaciones

- Las alertas de monitoreo generan un ticket por incidente, con criticidad calculada por reglas deterministas y escalamiento automático si nadie lo atiende.
- Los tickets también se crean desde el chat, a mano o desde el worker de cambios. Su seguimiento incluye asignación, comentarios, transiciones con nota y cierre con motivo.
- Notificaciones dentro de la aplicación y por correo SMTP, con reintentos y respetando el ámbito de cada destinatario.

### Atención de invitados y expositores

- La página de entrada es un chat sin cuenta que se borra tras 60 segundos de inactividad y no guarda nada en el navegador.
- El portal de invitados publica solo las redes abiertas configuradas expresamente.
- Un expositor registrado recupera su acceso con un enlace de un solo uso enviado a su correo, que vence a los cinco minutos. Las redes de administración, marketing y servicios están excluidas.

### Orquestación de agentes

Un orquestador ejecuta los agentes de monitoreo, tickets, limpieza y catálogo de feria. Aísla las fallas de cada uno, registra trazas correlacionadas por trabajo y abre un ticket si un agente falla tres ciclos seguidos.

## De la solicitud por chat al cambio verificado

1. En **Chat**, un técnico o administrador pide, por ejemplo, crear un SSID para un stand. El asistente valida el ámbito, la VLAN existente, los AP autorizados y el perfil de seguridad, y presenta una propuesta.
2. Con **Preparar revisión en el panel**, la propuesta pasa a **Cambios de red**. Ahí se revisa el impacto y se confirman las filas que se quieren aprobar.
3. El worker toma la aprobación vigente, revalida permisos e inventario, escribe en UniFi y verifica el resultado.
4. **Registro de cambios** muestra el estado final. **Completado** significa que la configuración del controlador coincide con lo aprobado. Si no hay un worker activo, la aprobación espera hasta que venza.

## Arquitectura

NetBot es un monolito modular. Una API FastAPI agrupa los dominios, cada uno dueño de sus tablas y de su API interna, y un proceso aparte ejecuta los cambios aprobados.

```mermaid
flowchart LR
    B[Navegador] -->|HTTPS| P[nginx + React compilado]
    P --> API[API FastAPI]
    API --> DB[(PostgreSQL)]
    W[Worker de cambios] --> DB
    API -->|lectura| OPN[OPNsense]
    API -->|lectura| UNI[UniFi Network]
    API -.->|opcional, solo lectura| NOC[(NOC)]
    API --> LLM[OpenRouter o Claude]
    W -->|escritura verificada| UNI
    API --> SMTP[Correo SMTP]
    W --> SMTP
```

| Capa | Tecnología |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 y Alembic (migraciones hasta `030_ssid_qr_delivery`) |
| Base de datos | PostgreSQL 16 en producción, con un rol de aplicación sin privilegios de propietario. SQLite en desarrollo y evaluación. |
| Frontend | React 19 y Vite 8, compilado a archivos estáticos y servido por nginx |
| Integraciones | OPNsense, UniFi Network (contratos `10.6.106` y `11.0.104`), NOC PostgreSQL, OpenRouter, API de Anthropic, Google Identity Services y SMTP |
| Despliegue | Docker Compose con proxy TLS, API, worker y PostgreSQL |

Los módulos del backend son `auth`, `monitoring`, `networks`, `chat`, `changes`, `tickets`, `agents` y `audit`. La composición HTTP vive en `main.py`, `routes.py` y `lifecycle.py`, y ningún dominio depende de ella. `tests/test_architecture.py` hace cumplir esos límites. El detalle de módulos, dependencias y transacciones está en la [arquitectura modular](src/docs/arquitectura-modular.md).

## Estructura del repositorio

```text
.
├── src/                    Código fuente
│   ├── app/                API, dominios y worker
│   ├── frontend/           Aplicación React, controladores y pruebas
│   ├── migrations/         Migraciones Alembic
│   ├── tests/              Pruebas de backend
│   ├── deploy/             nginx, PostgreSQL, logging y plantilla de entorno de producción
│   └── docs/               Documentación técnica
├── maquinasVirtuales/      Manifiestos Docker de evaluación y producción, y guía de despliegue
├── Fase 1/ … Fase 3/       Evidencias académicas
├── Presentación final NetBot.pptx
└── Netbot Demo Oficial 3 minutos.mp4
```

## Puesta en marcha

### Evaluación con datos simulados

Requiere Docker con Docker Compose y OpenSSL. Desde la raíz del repositorio:

```sh
(
  umask 077
  set -C
  {
    printf 'NETBOT_EVAL_JWT_SECRET=%s\n' "$(openssl rand -hex 48)"
    printf 'NETBOT_EVAL_ADMIN_PASSWORD=%s\n' "$(openssl rand -hex 16)"
    printf 'NETBOT_EVAL_PORT=8080\n'
  } > .env.evaluation
)
docker compose --env-file .env.evaluation -p netbot-evaluation -f maquinasVirtuales/compose.evaluacion.yml up -d --build
```

Abre `http://127.0.0.1:8080`, pulsa **Iniciar sesión · Equipo** e ingresa con `evaluador@example.com` y la contraseña generada en `.env.evaluation`. La instancia arranca con inventario simulado y las escrituras en UniFi deshabilitadas. Permite recorrer el monitoreo, crear una feria, cargar planos, ubicar AP, preparar cargas y aprobar planes. El chat generativo, Google y el correo requieren configuración adicional. La [guía de despliegue](maquinasVirtuales/README.md) explica cómo habilitar el chat con OpenRouter y cómo apagar la instancia.

### Desarrollo local

Requiere Python 3.11 o superior, Node 24 LTS y Docker para PostgreSQL. El [README de `src/`](src/README.md) describe el entorno virtual, las variables de `.env`, las migraciones, la creación de usuarios con `python -m app.auth.cli` y el servidor de desarrollo de Vite.

### Producción

`src/docker-compose.prod.yml` levanta el proxy nginx con TLS, la API, PostgreSQL y, en el perfil `worker`, el ejecutor de cambios. Las migraciones se aplican con el servicio `migrate` antes de cada versión. La clave de escritura de UniFi se define solo en el entorno del worker. Los pasos están en la [guía de despliegue](maquinasVirtuales/README.md#instalación-con-integraciones-reales) y los requisitos de seguridad en el [README de `src/`](src/README.md#seguridad-de-despliegue-y-remediación-de-auditoría).

## Pruebas

Desde `src/`:

```sh
python -m pytest -q
npm ci --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
```

Resultado sobre el código de este repositorio al 4 de diciembre de 2026, con las dependencias de `requirements.lock`:

| Suite | Resultado |
|---|---|
| Backend (pytest) | 774 aprobadas y 6 omitidas. Las omitidas requieren PostgreSQL mediante `NETBOT_TEST_POSTGRES_URL`. |
| Frontend: controladores (`node --test`) | 115 aprobadas |
| Frontend: React (Vitest) | 47 aprobadas |
| Compilación de producción (Vite) | Correcta |

Las pruebas cubren contratos HTTP, permisos y aislamiento entre cuentas, límites de arquitectura, migraciones, exclusión entre procesos, estados del worker, verificación y recuperación de cambios, tickets, auditoría y los controladores reales del frontend. Además, cuatro pruebas de mutación manuales sobre la cola, la autorización, la validación de VLAN y la recuperación causaron la falla esperada.

El workflow `seguridad` de GitHub Actions repite estas suites con PostgreSQL 16. También construye las imágenes, valida el Compose de producción y la plantilla nginx, y ejecuta `npm audit`, `pip-audit`, Bandit y Gitleaks.

## Validación y límites

Las integraciones se probaron en el laboratorio original, al que se accede desde un equipo autorizado en la red privada de ZeroTier. Allí se comprobaron las lecturas de UniFi, OPNsense y el NOC, una alta individual de SSID, el envío del QR por correo, la recuperación de acceso de un expositor autorizado y una consulta al asistente con OpenRouter.

El resto de las operaciones de escritura se probó con controladores simulados: el alta de SSID iniciada desde el chat, los cambios de VLAN, los reinicios y sus recuperaciones. Antes de habilitar `UNIFI_WRITE_ENABLED` en otra instalación conviene validarlas contra la versión del controlador que se vaya a usar. `Completado` acredita la configuración en el controlador, no que un cliente se conecte: eso requiere probarlo con un dispositivo en terreno.

Límites conocidos de la versión final:

- La API debe correr con un solo proceso, porque las sesiones de invitados viven en memoria.
- No hay autenticación multifactor ni políticas automáticas de retención de auditoría y trazas.
- El dashboard se actualiza por consultas periódicas, sin WebSocket.
- La recuperación de acceso de expositores solo funciona por correo; no hay SMS ni Telegram.
- NetBot trabaja con VLAN existentes. No crea VLAN, reglas DHCP ni reglas de firewall en OPNsense.

## Documentación

| Tema | Documento |
|---|---|
| Instalación local, configuración, migraciones y seguridad de despliegue | [src/README.md](src/README.md) |
| Despliegue de evaluación y producción | [maquinasVirtuales/README.md](maquinasVirtuales/README.md) |
| Arquitectura modular, contratos entre módulos y agentes | [src/docs/arquitectura-modular.md](src/docs/arquitectura-modular.md) |
| Autenticación, roles y Google Workspace | [src/docs/epica-001-autenticacion-roles.md](src/docs/epica-001-autenticacion-roles.md) |
| Monitoreo, fuentes y NOC | [src/docs/epica-002-monitoreo.md](src/docs/epica-002-monitoreo.md) |
| Roles en el chat e historial privado | [src/docs/chat-roles-y-persistencia.md](src/docs/chat-roles-y-persistencia.md) |
| Carga CSV y Excel, planes, ejecución y recuperación | [src/docs/carga-csv.md](src/docs/carga-csv.md) |
| Acceso Wi-Fi, diagnóstico y tickets | [src/docs/soporte-cliente.md](src/docs/soporte-cliente.md) |
| Autoatención de invitados y recuperación por correo | [src/docs/atencion-invitados.md](src/docs/atencion-invitados.md) |
| Frontend React | [src/frontend/README.md](src/frontend/README.md) |
| Plan de pruebas de entrega | [src/docs/plan-pruebas-e2e.md](src/docs/plan-pruebas-e2e.md) |
| Diseño original y diagramas UML | [src/docs/Arquitectura/LEEME_PRIMERO_ARQUITECTURA.md](src/docs/Arquitectura/LEEME_PRIMERO_ARQUITECTURA.md) |
| Historial de decisiones y verificaciones | [src/docs/contexto-desarrollo.md](src/docs/contexto-desarrollo.md) |

## Entregables académicos

| Fase | Contenido |
|---|---|
| [Fase 1](Fase%201/) | Definición del proyecto: guía y formativa grupal, presentación inicial, y autoevaluaciones y diarios de reflexión individuales. |
| [Fase 2](Fase%202/) | Desarrollo: actas de control de avance, informe final, presentación de la fase, burndown y evidencias individuales. Los documentos del proyecto ágil están en [Evidencias Proyecto (version Agil)](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/). |
| [Fase 3](Fase%203/) | Cierre: demostración del chat y diarios de reflexión individuales. |

Documentos del proyecto ágil (Fase 2):

- [Product Vision](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_01-_Product_Vision.docx)
- [Product Backlog, revisión 07](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_02_Product_Backlog_Rev.docx)
- [Sprint Backlog](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_03_Sprint_Backlog.docx)
- [Definition of Done](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_04-_Definition_of_Done.docx)
- [Documento de Diseño](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_05_Documento_de_Dise%C3%B1o.docx)
- [Plan de Pruebas](Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_06_Plan_de_Pruebas_NetBot.docx)

En la raíz están la [presentación final](Presentaci%C3%B3n%20final%20NetBot.pptx) y la [demostración oficial de 3 minutos](Netbot%20Demo%20Oficial%203%20minutos.mp4). La instancia usada para grabar la demostración se preparó por separado con datos ficticios.

## Equipo

| Integrante | Épicas a cargo | Responsabilidad |
|---|---|---|
| **Francisco Díaz** | 001 · Autenticación y roles<br>004 · Ejecución de cambios | Seguridad base del sistema (login, roles y permisos) y ejecución de cambios sobre la infraestructura (SSID, VLAN y reinicio de equipos), con confirmación, verificación y rollback. |
| **Itamar Carrasco** | 002 · Monitoreo de red<br>005 · Tickets y notificaciones | Integración con UniFi y OPNsense y dashboard de monitoreo; generación de tickets, criticidad y notificaciones al equipo técnico. |
| **Bastián Herrera** | 003 · Chat, CSV y reserva de VLAN<br>006 · Arquitectura multiagente | Asistente conversacional, carga masiva de SSID y reserva de VLAN; arquitectura de agentes en segundo plano que coordina al resto de los módulos. |

Cada integrante fue dueño de sus épicas de principio a fin, desde el diseño hasta la integración, en lugar de dividir el trabajo por capa técnica.

## Metodología

El equipo trabajó con Scrum durante un cronograma de 18 semanas:

- Product Backlog con épicas, 19 historias de usuario y tareas priorizadas para el producto mínimo viable.
- Desarrollo en sprints, con revisión de avances y pruebas al cierre de cada uno.
- Ajuste continuo de la planificación según los resultados, registrado en las actas de control de avance.
- Distribución por épicas completas, dos por integrante, para favorecer la autonomía y la trazabilidad de cada bloque funcional.
