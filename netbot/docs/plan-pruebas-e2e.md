# Plan de pruebas de entrega de Netbot

**Corte de referencia:** `465243f` de `dev`. **Fecha del plan:** 1 de diciembre de 2026.

El plan cubre la instalación, la sesión, la operación de una feria, la atención y el cierre. Combina recorridos de navegador, pruebas de integración y cuatro mutaciones manuales. Los resultados automatizados respaldan los recorridos, cuya aprobación requiere observar el resultado completo en el entorno indicado.

## Preparación

- **Evaluación reproducible.** Instancia aislada con PostgreSQL y proxy HTTPS según el [README](../README.md#despliegue-en-contenedores). Aplicar Alembic hasta `029_fair_layouts`. Configurar `MONITORING_PROVIDER=mock`, `UNIFI_INVENTORY_MODE=mock`, `UNIFI_WRITE_ENABLED=false` y habilitar el colector. Usar secretos nuevos de la instalación, un perfil Wi-Fi ficticio, un plano PNG o JPEG sin datos del cliente y archivos de ejemplo acordes al [contrato de carga](carga-csv.md). Dejar opcionales Google, SMTP y LLM.
- **Cuentas.** Preparar un administrador, un técnico asignado, otro técnico sin concesión y un cliente con ficha de red propia. Usar perfiles independientes del navegador para comprobar aislamiento. Anotar qué cuentas y filas se usaron con alias ficticios.
- **Laboratorio.** Usar un sitio UniFi autorizado, un AP conectado, un SSID de prueba y dos VLAN existentes. Registrar versión de UniFi Network, contrato y estado de AP. Usar OPNsense para consultar inventario. Las operaciones de red se ejecutan por el worker tras aprobación humana. Habilitar escrituras únicamente en ese entorno.

El simulador incluido ofrece una VLAN UniFi y ningún SSID preexistente. Para E06 hace falta un escenario sintético con un SSID y dos VLAN válidas, como el que usan las pruebas de integración de cambios VLAN. Ese escenario todavía requiere preparación para ejecutarlo desde el navegador. Si no está disponible, ejecutar E06 en laboratorio con el worker detenido durante la revisión y registrar el tramo simulado como bloqueado. Para el estado incierto de E11, preparar un plan sintético mediante una prueba de integración con un fallo controlado del verificador.

## Recorridos del portal

E01 a E11 se planifican para evaluación. E12 a E14 usan las integraciones indicadas. Cada caso empieza con los datos que requiere y se prueba en escritorio. Repetir E02, E04 y E05 a ancho móvil y con teclado para los formularios y la navegación.

| ID | Recorrido | Criterio de aprobación y evidencia |
| --- | --- | --- |
| E01 | Levantar la instalación desde cero, ejecutar migración y reiniciar servicios. | `/health` responde correctamente desde el contenedor de la API, Alembic llega a la revisión del corte y el portal abre por HTTPS. Un registro local de prueba sigue presente tras el reinicio. Guardar estado de servicios, revisión y respuesta de salud. |
| E02 | Entrar como administrador desde la raíz, navegar a Planos, recargar y cerrar sesión. Probar expiración y volver a entrar. | Abre Resumen, la recarga conserva sesión y vista autorizada, y una sesión cerrada o vencida requiere autenticarse para volver a acceder. Guardar secuencia de pantallas y estados sin tokens. |
| E03 | Abrir el ámbito con el técnico asignado, repetir con el técnico sin concesión e intentar consultar una red ajena como cliente. | Solo se muestran los recursos del ámbito autorizado. El técnico sin concesión y el cliente reciben la denegación prevista aunque accedan directamente a la URL o a la API. Registrar rol, operación y código HTTP. |
| E04 | Crear feria desde Planos, subir dos imágenes, ubicar un AP y volver a abrir la feria tras recargar. Habilitar Carga CSV y Excel con AP ubicado, VLAN existente, perfil y operador asignado. | Se conservan planos y coordenadas. El ámbito aparece en el selector autorizado. Un AP sin ubicación o una VLAN ajena se rechazan al habilitar. Guardar captura de la feria, del marcador y de los selectores. |
| E05 | Previsualizar un CSV y un XLSX válidos. Repetir con una fila inválida y revisar el resultado antes de confirmar. | Las filas muestran su validación y los recursos propuestos. Los errores se pueden atribuir a una fila o al archivo. Preparar o cancelar la vista previa deja el plan sin ejecutar. Guardar archivos ficticios y capturas por fila. |
| E06 | Preparar y confirmar un cambio individual y un lote con VLAN existentes. Repetir con una VLAN fuera de alcance y con una aprobación desactualizada. | La vista distingue propuesta, confirmación y resultado. Las peticiones inválidas se rechazan. Con el worker deshabilitado, el portal muestra la espera y conserva lo aprobado. Guardar ID y estados del plan. |
| E07 | Abrir inventario y alertas con el escenario saludable. Repetir con fuente degradada o indisponible. | El portal informa origen, antigüedad o datos faltantes según corresponda. Se puede abrir el detalle de un AP. Guardar capturas y timestamps de los estados. |
| E08 | Crear un ticket de prueba y recorrer asignación, comentario y cierre. Intentar cerrarlo con un motivo insuficiente y abrirlo desde otra cuenta. | Se exige motivo, el historial registra actor y fecha, y se aplica el alcance de cada rol. Guardar ID, transiciones y denegación observada. |
| E09 | Iniciar atención como invitado y volver a la entrada del equipo. Verificar acceso a redes, tickets y chat con roles distintos. Con LLM configurado, pedir una consulta y una propuesta. | El invitado carece de permisos técnicos. El historial queda aislado por cuenta. La propuesta de IA requiere confirmación en el portal. Si el proveedor está deshabilitado, registrar esa configuración y marcar la respuesta con IA como pendiente de integración. |
| E10 | Abrir auditoría como administrador y técnico. Filtrar por acción y exportar como administrador. | Se pueden correlacionar acciones con el plan usando su identificador. El técnico ve su propia actividad. El CSV de auditoría respeta los filtros y permisos y excluye credenciales. |
| E11 | Previsualizar el cierre con planes pendientes y un resultado incierto de prueba. Confirmar el cierre y abrir la feria siguiente. | El resultado incierto queda visible para conciliación. Se cancelan los planes pendientes enumerados y se bloquean las nuevas ejecuciones del ámbito cerrado. El nuevo ámbito mantiene su propio historial. Guardar estado anterior y posterior. |
| E12 | En laboratorio, crear el SSID, conectarse desde un cliente de prueba, cambiar a la segunda VLAN y comprobar la restauración bajo un fallo controlado. | UniFi y el portal muestran estados coherentes. Se acredita difusión y conexión efectiva, el cambio usa las VLAN existentes y la recuperación restaura la configuración anterior o queda registrada para conciliación. Guardar las lecturas anterior y posterior y el resultado del worker. |
| E13 | Confirmar el reinicio de un AP de laboratorio y observar retorno o agotamiento del tiempo de verificación. | Se envía una sola orden. El portal distingue recuperación verificada y resultado incierto. Registrar la duración y el ticket o alerta si corresponde. |
| E14 | Probar las integraciones habilitadas para la entrega: Google Workspace, SMTP de tickets, proveedor del chat y NOC de lectura. | Validar ingreso de una cuenta autorizada y rechazo de otra, recepción de correo, respuesta o estado de indisponibilidad del LLM y origen de las métricas NOC. Registrar cada integración por separado. |

## Pruebas automatizadas y mutación

Desde `netbot/`, instalar las dependencias del proyecto y ejecutar:

```sh
.venv/bin/python -m pytest -q
npm ci --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
```

Las suites de backend ejercitan contratos HTTP, permisos, estados del worker, recuperación, tickets y auditoría. Las pruebas de UI cubren sesión, navegación y publicación del ámbito con respuestas controladas. Para verificar migraciones y concurrencia en PostgreSQL, usar una instancia desechable, definir `NETBOT_TEST_POSTGRES_URL` y revisar las condiciones de ejecución de [las pruebas de migración](../tests/test_integration_migrations.py).

Como control adicional, se ejecutaron cuatro mutaciones manuales sobre la cola, la autorización, la validación VLAN y la recuperación. Pasaron cuatro pruebas antes y después de restaurar el código, y cada mutación causó la falla esperada. [Evidencia y reproducción de las mutaciones](contexto-desarrollo.md#evidencia-de-pruebas-de-mutación-del-aprovisionamiento).

## Registro y criterio de entrega

Por recorrido, registrar **ID, commit, entorno, fecha, responsable, datos ficticios, resultado observado, estado y evidencia**. Estados: **Aprobado**, **Fallido**, **Bloqueado** con causa o **Pendiente**. Vincular los fallos a un ticket y repetir el caso tras corregirlo. Guardar capturas, salidas de pruebas y códigos HTTP sin contraseñas, tokens ni datos del cliente.

Para la demo reproducible, aprobar E01 a E11 o acordar con el evaluador las excepciones del alcance. Para acreditar operación real, aprobar E12 y E13 y las integraciones de E14 que se declaren operativas. Registrar revisión de otro integrante y cruzar las evidencias con la [matriz de cierre del DoD](contexto-desarrollo.md#matriz-de-cierre-del-dod-al-25-de-noviembre-de-2026).

**Estado inicial.** En el corte de referencia pasaron 189 pruebas seleccionadas de backend y 155 de frontend. La mutación fue ejecutada y documentada. Los estados de los recorridos E01 a E14 se completan al ejecutar esta matriz en el entorno de entrega. Las verificaciones históricas se conservan en el [contexto de desarrollo](contexto-desarrollo.md).

## Ensayo de instalación y operación por HTTPS

El 1 de diciembre de 2026 se desplegó el código de `465243f` en Docker Compose con PostgreSQL 16, nginx y un certificado temporal para localhost. Se generaron los secretos localmente y se usaron inventario simulado y archivos ficticios. En Colima, la carpeta del proyecto debe estar en una ruta compartida con la VM para montar el inicializador de PostgreSQL y los archivos TLS. El primer intento desde `/tmp` falló en ese montaje. La instalación en una carpeta compartida con un volumen nuevo funcionó.

| Caso | Evidencia observada | Validación pendiente |
| --- | --- | --- |
| E01 | Imágenes compiladas, PostgreSQL y API saludables, Alembic en `029_fair_layouts`, salud interna `{"status":"ok"}` y HTML del portal por HTTPS 200. Tras reiniciar API y proxy se conservaron el ámbito y las coordenadas del AP. | Repetir la instalación con los datos y el certificado previstos para la evaluación. |
| E02 | Login administrativo por HTTPS, cookie de sesión segura, recuperación de sesión y cierre que deja `/auth/session` en 204. | Navegación visual en Resumen, recarga y expiración. |
| E04 | Alta de feria y de un plano PNG por API, ubicación de un AP, habilitación del ámbito y comprobación de que figura en el listado. | Recorrer el formulario en navegador, cargar el segundo plano y probar los rechazos del caso. |
| E05 | Respuestas 201 en las vistas previas CSV y XLSX sobre la VLAN simulada 20. Ambas quedaron en `preview`. | Verificar presentación y errores de filas en el portal. |

La comprobación se hizo contra el proxy y la API de la instalación, con validación TLS del certificado de prueba. La ejecución en navegador y las escrituras UniFi de laboratorio permanecen pendientes.
