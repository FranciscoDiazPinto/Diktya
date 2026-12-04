# Netbot

Netbot combina una API con FastAPI, PostgreSQL y Alembic con un dashboard web estático. Incluye autenticación, monitoreo de red y un asistente conversacional configurable con OpenRouter o Anthropic.

## Requisitos

- Python 3.11 o superior
- Docker y Docker Compose

## Evaluación con Docker

Sigue la [guía de despliegue de evaluación](../maquinasVirtuales/README.md) para arrancar frontend, API y SQLite con datos simulados. La instalación con integraciones reales usa el Compose de producción y su perfil `worker`.

## Inicio local

1. Crear el entorno: `python3 -m venv .venv` y activarlo con `source .venv/bin/activate`.
2. Instalar dependencias: `pip install -r requirements.txt` (para pruebas: `requirements-dev.txt`).
3. Copiar `.env.example` a `.env` y ajustar la configuración local.
4. Iniciar PostgreSQL: `docker compose up -d db`.
5. Aplicar migraciones con `alembic upgrade head`.
6. Iniciar la API: `uvicorn app.main:app --reload`.

Para usar el chatbot, definir `OPENROUTER_API_KEY` y `OPENROUTER_MODEL` en el `.env` local. La clave se usa solo desde el backend; nunca debe incluirse en el frontend ni guardarse en Git. Sin esos valores, la API devuelve un error de servicio y no contacta a OpenRouter.

La entrada abre un chat de invitados sin cuenta. «Iniciar sesión · Equipo» lleva al login y, tras autenticarse, al dashboard. La atención temporal se limpia con confirmación o tras 60 segundos sin respuesta. La recuperación de expositores requiere confirmar un enlace enviado al correo registrado; conocer un contacto por sí solo no habilita credenciales. El portal de invitados solo publica redes abiertas de `GUEST_WIFI_NETWORK_IDS`; ver [autoatención y configuración QR](docs/atencion-invitados.md).

El frontend React se inicia en otra terminal con `npm ci --prefix frontend` y `npm run dev --prefix frontend`. Iniciar sesión con un usuario `cliente`, `tecnico`, `operador`, `visor` o `admin`. Las conversaciones autenticadas se guardan en la base por usuario y se recuperan al iniciar sesión. Cliente y técnico acceden únicamente a redes asignadas; visor es un rol interno de monitoreo global.

La documentación interactiva de la API está en `/docs` fuera de producción. En producción `/docs`, `/redoc` y `/openapi.json` no se publican.

Sin PostgreSQL se puede omitir `DATABASE_URL`: la API usa SQLite (`netbot.db`).

### Crear un usuario

`python -m app.auth.cli correo@dominio.cl --role admin --name "Nombre"`
(roles: `admin`, `tecnico`, `operador`, `cliente`, `visor`). La contraseña se solicita sin mostrarla o se lee con `--password-stdin`; nunca como argumento. Si el correo existe, actualiza su contraseña y rol. Con sesión de administrador, la vista **Usuarios** permite crear, editar, desactivar y desbloquear cuentas; cada persona cambia su contraseña en **Mi cuenta**.

### Dashboard

Con Node 24 LTS: `npm ci --prefix frontend` y `npm run dev --prefix frontend`. Abrir `http://127.0.0.1:5173`. Vite envía `/auth`, `/admin`, `/api` y `/health` a `127.0.0.1:8000`; si la API usa otro puerto, arrancar con `NETBOT_DEV_API_TARGET=http://127.0.0.1:8001 npm run dev --prefix frontend`.

Para la demostración local, usar una cuenta `visor`. En **Resumen**, revisar
sistema, gráfico WAN y chat. En **Dispositivos** y **SSID y VLAN**, mostrar el
inventario de OPNsense y UniFi. En **Firewall**, comprobar los estados y bloqueos
registrados del NOC, junto a los eventos de OPNsense. El recorrido usa lecturas
reales de las integraciones configuradas y mantiene `UNIFI_WRITE_ENABLED=false`.
[Fuentes y configuración](docs/epica-002-monitoreo.md)

Para producción: `npm run build --prefix frontend`. Servir únicamente `frontend/dist`, o construir el servicio `proxy` de Compose, que compila React y copia el resultado a nginx. `python -m http.server` sobre las fuentes ya no ejecuta la aplicación.

## Guía para contribuir

Leer [AGENTS.md](../AGENTS.md) y la [arquitectura modular](docs/arquitectura-modular.md) antes de editar. Los routers delegan en servicios propios; el chat consume contratos públicos. `main.py` compone HTTP, `lifecycle.py` gestiona recursos, `bootstrap.py` prepara roles/base y `model_registry.py` registra metadata. La entrada del frontend es `frontend/src/main.jsx`. React compone las vistas; `src/runtime/features.mjs` adapta los controladores ES existentes al ciclo de vida del montaje.

## Estructura

- `app/core`: configuración, seguridad, base de datos y logging.
- `app/auth`: usuarios, roles y permisos (Épica 001).
- `app/monitoring`: proveedores OPNsense/UniFi/mock, inventario, alertas y planos (Épica 002). Ver `docs/epica-002-monitoreo.md`.
- `app/chat`: asistente con proveedor seleccionable (OpenRouter o Claude), conversaciones privadas persistentes y políticas por rol.
- `app/networks`: registro local y asignación de acceso por red.
- `app/changes`: reservas VLAN, planes de creación SSID, cambio de VLAN y reinicio de equipos con confirmación; ejecución UniFi optativa, verificación, restauración/compensación y conciliación. Pendiente de validación física.
- `app/tickets`: tickets internos y de incidentes, criticidad, notificaciones y seguimiento (Épica 005). Ver `docs/soporte-cliente.md`.
- `app/agents`: orquestador, contrato de eventos y trazas, puente de incidentes hacia tickets y worker de cambios (`python -m app.agents.cli`).
- `migrations`: historial de migraciones de Alembic.
- `docs`: ERS, diagramas PlantUML y decisiones de arquitectura.
- `tests`: pruebas automatizadas.

## Migraciones

La recuperación por contacto requiere la migración `006_network_recipients`. El administrador mantiene los contactos por red desde el dashboard, sin crear cuentas de cliente.

Crear una migración con `alembic revision --autogenerate -m "descripcion"`, revisarla y aplicarla con `alembic upgrade head` antes del arranque. Producción comprueba las revisiones de Alembic y no crea tablas automáticamente. Solo development/test conservan create_all como ayuda local. Bases heredadas con tablas creadas fuera de Alembic necesitan conciliar su estado antes de migrar.

## Monitoreo

Por defecto consulta las fuentes reales: definir las variables `OPNSENSE_*` y `UNIFI_*` en `.env`.
Para usar el NOC como fuente del gráfico de tráfico y de estadísticas parciales de
firewall, configurar su conexión PostgreSQL de solo lectura. [Configuración del NOC](docs/epica-002-monitoreo.md#fuente-opcional-noc)
Sin credenciales la API arranca igual: la fuente figura como no configurada y el dashboard indica
qué falta, sin inventar datos. Si una fuente cae, se conserva el último dato conocido marcado como
desactualizado. `MONITORING_PROVIDER=mock` activa datos simulados solo si se pide de forma
explícita, y se rotulan como tales. Ver [la guía de la épica](docs/epica-002-monitoreo.md). La
migración `007_monitoring_inventory` crea las tablas de inventario, alertas y planos.
La `029_fair_layouts` habilita **Planos → Nueva feria** para asociar planos y AP
antes de publicar el ámbito de [Carga CSV y Excel](docs/carga-csv.md).

## Chatbot

El endpoint `POST /api/v1/chat/messages` requiere autenticación y `chat:use`. El servidor carga el historial persistente de la conversación y comprueba propietario, rol y ámbito antes de enviar contexto al proveedor. No acepta historial desde el navegador. Las herramientas se filtran por permisos y vuelven a autorizarlos antes de ejecutarse.

Clientes y técnicos solo pueden consultar su inventario asignado. El monitoreo global queda para visor/admin, y las reservas VLAN globales para admin. El soporte incluye acceso Wi-Fi protegido, diagnóstico parcial por interfaz y tickets persistentes. Técnico y administrador pueden proponer por chat o desde el panel la creación de un SSID, el cambio de VLAN de un SSID existente y el reinicio de un equipo de su ámbito; el chat nunca confirma ni ejecuta. Las escrituras no están validadas en equipos reales. Ver [configuración y límites del soporte](docs/soporte-cliente.md). Ver [roles, asignaciones, migración y contrato HTTP](docs/chat-roles-y-persistencia.md).

Las preguntas, el historial acotado y los resultados de monitoreo necesarios se procesan en el proveedor configurado (`LLM_PROVIDER=openrouter|anthropic`) para generar respuestas. `GET /api/v1/chat/health` verifica credencial y modelo sin consumir tokens; la vista **Estado del sistema** lo muestra junto a los agentes. Con Claude directo el adaptador usa el SDK oficial, solicita el reintento en el modelo de respaldo ante un rechazo (`ANTHROPIC_REFUSAL_FALLBACK`) y devuelve mensajes distintos para credencial inválida, límite de uso y tiempo de espera.

## Pruebas

`pip install -r requirements-dev.txt`, después `.venv/bin/python -m pytest -q` y `npm test --prefix frontend`. Las pruebas incluyen límites modulares, contratos HTTP, aislamiento, arranque y controladores ES reales.
# Reservas VLAN desde el chatbot

El chatbot puede preparar propuestas para reservar VLAN ya existentes para un administrador. En
`MONITORING_PROVIDER=opnsense`, Netbot consulta el inventario OPNsense de forma
read-only; en modo mock solo aparecen VLAN sintéticas para desarrollo. Ninguna
operación de reserva escribe configuración en OPNsense. El SSID se guarda como
metadato de Netbot y la liberación es manual por administrador.

La consulta de opciones está disponible para usuarios con `monitoring:read` en
`GET /api/v1/changes/vlan-options`. Las rutas `GET` y `POST
/api/v1/changes/vlan-reservations` y `POST
/api/v1/changes/vlan-reservations/{id}/release` requieren `vlan:reserve`
(rol admin). Preparar una propuesta en el chat no la persiste: el
usuario debe confirmarla explícitamente en el panel. Para propuestas, el texto
de chat, su historial y la información VLAN relevante se envían al proveedor
configurado en OpenRouter.

### Carga CSV y Excel

El flujo de reservas CSV permite al administrador revisar filas y confirmar reservas de VLAN en la base local. Los planes de aprovisionamiento de SSID usan sus propias propuestas y confirmaciones. La [guía de carga](docs/carga-csv.md) describe los formatos, los permisos y los límites de cada flujo.

Los planes de aprovisionamiento permiten importar un Excel de feria, crear SSID con AP seleccionados y cambiar VLAN existentes de forma individual o en lote. La confirmación adquiere la exclusión durable de las VLAN y un worker separado ejecuta el plan aprobado. Con la API y los ejecutores detenidos, aplica `alembic upgrade head` antes de actualizar el despliegue. La entrega por correo del QR requiere la migración `030_ssid_qr_delivery`. [Configuración, confirmación y límites](docs/carga-csv.md#ejecución-verificación-y-recuperación)

## Seguridad de despliegue y remediación de auditoría

- Producción: `ENVIRONMENT=production`, `JWT_SECRET_KEY` aleatoria de al menos 64 caracteres, algoritmos permitidos cerrados y orígenes CORS explícitos sin `null`/`*`. Generar la clave fuera de Git con `python -c "import secrets; print(secrets.token_urlsafe(64))"`. Un cambio de clave invalida JWT; ante exposición también revocar las sesiones existentes. Solo se admiten entornos development/test/production.
- Integraciones en producción: HTTPS y verificación TLS obligatoria, incluida la URL independiente de aprovisionamiento UniFi. Instalar una CA interna mediante los CA bundle; no desactivar verificación.
- PostgreSQL: Compose exige contraseñas configuradas y publica solo en loopback. El inicializador crea `netbot_app` sin privilegios administrativos ni propiedad del esquema. `DATABASE_URL` de la API debe usar ese rol. Ejecutar `alembic upgrade head` con una URL del propietario; después arrancar la API con su URL limitada. Codificar contraseñas correctamente en las URLs. El propietario sigue disponible exclusivamente para mantenimiento local.
- **Volúmenes existentes:** el script de inicialización solo corre en volúmenes vacíos. No borrar volúmenes. Rotar contraseñas existentes, aplicar el alta/permisos de `deploy/postgres/10-app-role.sh` mediante el propietario y cambiar la URL del servicio. Verificar que el rol de ejecución no sea superusuario, no posea tablas ni tenga CREATE sobre el esquema. No se corrigen privilegios de servidores externos mediante un push.
- SQLite activa claves foráneas en cada conexión, incluidos motores de pruebas/migración. Antes de actualizar una base existente ejecutar `PRAGMA foreign_key_check` y corregir referencias huérfanas; no ignorarlas. Las migraciones históricas se conservan. Solo la conexión de mantenimiento Alembic suspende FK durante batch: comprueba referencias antes/después y ejecuta DDL en una transacción explícita para conservar filas hijas. Ver [requisitos batch de Alembic](https://alembic.sqlalchemy.org/en/latest/batch.html#dealing-with-referencing-foreign-keys). Detener la API y respaldar antes de migrar; las conexiones de ejecución mantienen FK activas.
- El frontend conserva los tokens de sesión en memoria. El acceso del navegador usa una cookie `HttpOnly` y `SameSite=Strict` para restablecer una sesión vigente al recargar. La cookie usa `Secure` en producción. En desarrollo, el acceso local por HTTP usa una cookie separada. Si la sesión venció, el portal pide iniciar sesión de nuevo.
- Un técnico sin permiso global de monitoreo no puede asociar IDs de dispositivos globales a tickets manuales. Continúa pudiendo crear los tickets permitidos sin esa asociación.
- Invitados: QR abierto explícito o recuperación de expositor mediante enlace de correo de un uso y cinco minutos. Administración, Marketing y Servicios están excluidas. Requiere finalidad `expositor`, SMTP y GUEST_EMAIL_RECOVERY_ENABLED/PUBLIC_URL; apagado por defecto. SMS/Telegram pendientes. Ver [autoatención](docs/atencion-invitados.md).
- `core/request_security.py` aplica ventanas de un minuto antes de autenticar o llamar al proveedor, con un grupo por frontera (`EXACT_POLICIES`): un invitado no consume el cupo del chat autenticado ni el login el de la renovación. Devuelve 429 y Retry-After, limita a 64 KiB esas rutas y a `MAX_JSON_BODY_BYTES` el resto, antes de leer el cuerpo. `GUEST_LLM_DAILY_BUDGET` y `CHAT_LLM_DAILY_BUDGET` acotan las llamadas diarias al LLM; al agotarse, el asistente responde 429 y el QR sigue disponible. Los contadores son transaccionales y compartidos entre procesos del mismo equipo en `SECURITY_RATE_LIMIT_PATH` (por defecto `netbot-rate-limits.db`, permiso 0600). Comparten el mismo archivo absoluto y clave; no borrar o cambiar el archivo durante operación. Fallos del almacén rechazan con 503. Una IP no agota por sí sola el cupo global; detrás de NAT varios usuarios comparten cuota. Las sesiones invitadas aún requieren un worker por su almacenamiento en memoria.
- Instalación local/rack: usar un volumen local persistente para contadores, nunca NFS. Para réplicas en equipos distintos sustituir este almacén por un limitador centralizado; los archivos locales no comparten cuotas entre máquinas. Configurar el servidor ASGI para confiar cabeceras de proxy solo desde IPs del proxy propio, nunca desde cualquier origen. Limitar también tamaño de cuerpo/concurrencia en el proxy HTTPS. Un atacante con múltiples orígenes aún puede consumir la cuota global; el presupuesto limita consumo, no elimina toda denegación de servicio.
- La verificación Argon2 ocurre fuera del bloqueo global y revalida ID, hash, actividad, bloqueo y permisos antes de emitir sesión. El bloqueo persistente de cinco fallos/15 minutos permanece.
- Secretos, variantes `.env`, claves privadas, bases/copies y metadatos Finder se excluyen mediante `.gitignore` raíz. No se publican valores locales ni se reescribe el historial. Eliminar del índice no borra archivos locales.

- Proxy: `deploy/nginx/netbot.conf` es la plantilla con TLS, HSTS, CSP y `X-Forwarded-For` reemplazado. Sin proxy local, iniciar uvicorn con `--no-proxy-headers`: por defecto confía esa cabecera desde loopback.
- `POST /auth/password` cambia la clave propia y cierra todas las sesiones. `POST /admin/users/{id}/unlock` levanta un bloqueo. El último origen legítimo conserva el acceso durante un bloqueo mientras no falle desde él.
- Sesiones: una reutilización de refresh tras 10 s cierra todas las sesiones de la cuenta; `SESSION_ABSOLUTE_DAYS` limita la vida total aunque se renueve.
- `UNIFI_WRITE_API_KEY` se define solo en el entorno del ejecutor; el proceso web conserva `UNIFI_API_KEY` de lectura.
- Antes de instalar en producción usar `requirements.lock`. Regenerarlo al actualizar dependencias y revisar `pip-audit`.

Comprobar `/health`, login/logout, recarga de navegador, 429, QR abierto, rechazo de QR privado, certificados incorrectos y permisos reales del rol SQL antes de exponer una instalación. El frontend debe servirse por HTTPS en producción y dirigir `/auth`, `/admin` y `/api` a la API del mismo origen.

Auditoría administrativa: consulta unificada y CSV de metadatos existentes en `/api/v1/audit`, limitada a `audit:read`. Contratos, cobertura y límites en [arquitectura modular](docs/arquitectura-modular.md#auditoría-unificada--hu013).

Para usar SMTP solo en recuperación Wi-Fi, configurar `NOTIFICATION_EMAIL_ENABLED=false`: las notificaciones de tickets permanecen dentro de la aplicación.

## Corte histórico del 12 de noviembre de 2026

Para el estado de entrega vigente, consulta el [README principal](../README.md). Este corte conserva el avance registrado en esa fecha.

El objetivo se mantiene: autenticar usuarios, consultar UniFi/OPNsense, asistir mediante chat y gestionar incidentes. El código integrado tiene 495 pruebas backend y 81 frontend aprobadas en la revisión local. Las pruebas simuladas no acreditan operación física ni aceptación del proyecto.

- Disponibles: autenticación/roles, inventario y dashboard, chat con propuestas, reservas locales, tickets, auditoría y recuperación Wi-Fi por correo. Brevo y QR de demostración se probaron con el usuario el 11/11; no es una validación del correo de tickets.
- Parciales: despliegue CSV, ciclo de reserva/asignación y cambio VLAN de extremo a extremo, trazabilidad completa de ejecución, monitoreo con garantías de tiempo y orquestación multi-agente. HU010 tiene servicio y pruebas, pero falta conectar la operación al flujo del usuario y al ejecutor.
- Pendientes: reinicio confirmado de dispositivos, compensación/rollback y conciliación completa, segundo adaptador LLM y validación de laboratorio.

Antecedente del corte del 10/11: el frontend usaba módulos ES, mientras el DoD académico de HU005 exige React. La rama `feat/frontend-react` introduce React y pruebas de componentes; esto no acredita automáticamente las demás condiciones de HU005. El monitoreo técnico se limita a recursos asignados; el CSV separa validación/reserva de despliegue y evita contraseñas. Estas diferencias requieren acordar el alcance o completar los criterios; no se dan por resueltas por actualizar esta guía. El backend es un monolito modular, con tareas periódicas y un CLI; HU018 no está cerrada como arquitectura multi-agente completa.

El backlog académico conserva 19 HU y 121 puntos. Su corte del 12/11 registra 5 HU en revisión funcional, 13 parciales y 1 pendiente (HU011), sin cierres integrales acreditados; ese corte precede a los cambios técnicos del 14/11 descritos más abajo. Ver [Product Backlog, revisión 06](../Fase%202/Evidencias%20Proyecto%20%28version%20Agil%29/Documento_02-_Product_Backlog.docx) y [Netbot2: plan, avance y continuidad](../Netbot2_plan_y_avance.pptx). La presentación separa el resumen del corte (lámina 8), el burndown de aceptación (9), qué funciona y qué falta por HU en ese corte (10 a 13), el reparto propuesto (14) y el calendario tentativo (15). El burndown inicia en S14 con 121 puntos sin aceptación formal, según el corte del 12/11. La guía ideal hasta S18 es teórica y las semanas futuras quedan sin valores reales hasta medirlas. Cada corte semanal conserva los puntos de las HU que aún no cumplen el DoD. Los sprints originales permanecen en el Word y en las presentaciones anteriores.

Bastián se reincorpora según lo informado el 12/11. La propuesta retoma las dos épicas originales por integrante: Francisco, autenticación y cambios; Itamar, monitoreo y tickets; Bastián, chat/CSV/reservas y agentes. El equipo debe acordar el reparto y su ratificación académica. El equipo confirma la semana actual como la 14 de 18 y trabaja con disponibilidad variable, sin un número fijo de horas. Quedan las semanas 15 a 18 después de la actual. El calendario organiza objetivos tentativos con revisión semanal según el avance demostrado y las dependencias. Usando bloques de lunes a domingo de 2026, la semana 18 corresponde al 7–13/12 como referencia; la entrega oficial sigue por confirmar. Priorizar el flujo de cambios con recuperación y el de incidentes en paralelo, con contratos y trazas de HU018 desde el inicio y aceptación por criterio del DoD.

## Cambios controlados, worker y agentes (14 de noviembre de 2026)

Flujo común de creación de SSID, cambio de VLAN y reinicio: **propuesta → confirmación explícita por API → worker → verificación → restauración o escalamiento**. Detalle en [carga CSV y planes](docs/carga-csv.md#ejecución-verificación-y-recuperación) y en la [arquitectura modular](docs/arquitectura-modular.md#cambios-controlados-y-agentes).

- El proceso web nunca escribe en la red. El worker es un proceso propio: `python -m app.agents.cli` (una pasada), `--loop` (servicio) o `reconcile <ssid|vlan|restart> <id>`. Sin `UNIFI_WRITE_ENABLED=true` no arranca y las aprobaciones quedan en espera.
- El cambio de VLAN usa el `PUT` de los contratos UniFi Network `10.6.106` y `11.0.104`: reenvía la configuración leída cambiando solo la red, y no escribe si el controlador entrega la clave censurada.
- Si la verificación falla se restaura la red anterior; un SSID recién creado que no verifica se elimina solo si lo creó ese trabajo. Un reinicio no se deshace: si el equipo no vuelve dentro de `DEVICE_RESTART_TIMEOUT_SECONDS` se abre un ticket. Gateway, firewall y equipos no clasificados solo los reinicia un administrador.
- Un resultado que no se puede acreditar queda `uncertain` con el recurso bloqueado. No se reintenta: un administrador lo concilia (solo lectura) desde Cambios de red o con el CLI.
- La ejecución y la conciliación del mismo plan se excluyen entre procesos. Una aprobación antigua no hace que una ejecución recién iniciada se considere interrumpida. Las aprobaciones vencidas salen de la cola y se auditan; un recurso ocupado espera y un rechazo definitivo anterior a la ejecución exige otra propuesta.
- Un reinicio sin evidencia queda `uncertain`, incluso si el equipo está en línea. Al conciliar, un uptime menor permite verificarlo; si solo se acredita que está en línea, el estado final es `unverified` y se libera el bloqueo sin repetir la orden ni registrar éxito de reinicio.
- El orquestador registra el estado de cada agente (`GET /api/v1/agents/status`) y sus trazas (`/api/v1/agents/events`); tres ciclos fallidos seguidos abren un ticket. Los fallos de verificación o rollback abren tickets de criticidad Alta o Crítica.
- Auditoría: solicitud, confirmación, ejecución y resultado quedan en la tabla inmutable. El técnico consulta sus propias acciones en `GET /api/v1/audit/mine`.

Para evaluar el portal y registrar evidencias, consultar el [plan de pruebas de entrega](docs/plan-pruebas-e2e.md).

## Despliegue en contenedores

```sh
cp deploy/production.env.example .env        # completar y proteger (chmod 600)
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml run --rm migrate
docker compose -f docker-compose.prod.yml up -d
```

- `proxy` (nginx) es el único servicio con puertos publicados; requiere `deploy/tls/fullchain.pem` y `privkey.pem`. La API solo acepta cabeceras de proxy desde su IP fija.
- `migrate` usa el propietario del esquema; `api` y `worker` usan el rol limitado `netbot_app`. Detener la API, respaldar y ejecutar `migrate` antes de cada versión.
- El worker es opcional: `docker compose -f docker-compose.prod.yml --profile worker up -d`, con `UNIFI_WRITE_API_KEY` definida únicamente en `.env.worker`.
- Requiere Docker Compose 2.24 o superior. La imagen, el Compose y la plantilla nginx se validan en CI; **no se ejecutaron en un equipo real**: comprobar `nginx -t`, certificados y `/health` en la instalación.

Verificación de este corte: 649 pruebas backend y 104 frontend aprobadas, más una prueba de humo con el servidor real en modo simulado. No hubo revisión visual en navegador ni contacto con UniFi, OPNsense, SMTP o el proveedor LLM.


### Google Workspace opcional

La rama del frontend React incorpora acceso corporativo Google para personal previamente autorizado. Antes de habilitarlo, aplicar la migración `022_google_login`, configurar el cliente OAuth web y los dominios exactos del backend. No modifica la asignación de roles ni crea cuentas automáticamente. El login local sigue disponible. Ver [pasos, controles y límites](docs/epica-001-autenticacion-roles.md#acceso-con-google-workspace-rama-frontend-react).
