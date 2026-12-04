# Despliegue para evaluación

Netbot se entrega como código fuente y configuraciones Docker. El código, las migraciones y las pruebas están en [`src/`](../src/). Los manifiestos [de evaluación](compose.evaluacion.yml) y [de producción](compose.produccion.yml) se lanzan con los comandos de esta guía desde la raíz. Ambos reutilizan los Dockerfiles y las configuraciones de `src/`.

## Demostración local con datos simulados

Requiere Docker con Docker Compose, OpenSSL y un navegador. Desde la raíz del repositorio:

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
docker compose --env-file .env.evaluation -p netbot-evaluation -f maquinasVirtuales/compose.evaluacion.yml ps -a
curl -fsS http://127.0.0.1:8080/health
```

Conserva `.env.evaluation` entre arranques. La generación protege un archivo existente de sobrescritura. Si el puerto está ocupado, cambia `NETBOT_EVAL_PORT` y usa ese valor en el navegador y en la comprobación de salud.

Abre `http://127.0.0.1:8080`, pulsa **Iniciar sesión · Equipo** y usa `evaluador@example.com` con la contraseña que acabas de generar en `.env.evaluation`. El servicio `migrate` debe terminar con código 0. La API y el frontend deben quedar arriba. El primer arranque necesita descargar dependencias; el inventario puede tardar un ciclo de recolección en aparecer.

- **Resumen → Monitoreo → SSID y VLAN** muestra el inventario simulado.
- **Planos → Nueva feria** permite elegir el sitio simulado, agregar una imagen PNG o JPEG y ubicar AP. Luego habilita la carga con un AP ubicado, la VLAN simulada y el perfil `evaluacion`.
- **Registro de cambios** muestra las aprobaciones simuladas. Las escrituras en UniFi están deshabilitadas.
- El arranque de evaluación usa la cuenta local indicada arriba. Google y la recuperación por correo requieren configuración adicional. La instancia preparada para el video tenía datos ficticios y servicios configurados por separado.

La evaluación usa un volumen SQLite propio y publica solo el frontend en loopback. Para apagar los contenedores y conservar el estado:

```sh
docker compose --env-file .env.evaluation -p netbot-evaluation -f maquinasVirtuales/compose.evaluacion.yml down
```

## Probar el chat con OpenRouter

Después de generar `.env.evaluation`, abre ese archivo local en la raíz del repositorio y agrega estas variables:

```dotenv
NETBOT_EVAL_OPENROUTER_KEY=tu_clave_de_openrouter
NETBOT_EVAL_OPENROUTER_MODEL=tu_modelo_de_openrouter
```

Usa una clave propia de OpenRouter y el identificador de un modelo que admita llamadas a herramientas. Conserva el archivo fuera de Git. Compose pasa la clave únicamente a la API.

Desde la raíz, aplica la configuración del chat:

```sh
docker compose --env-file .env.evaluation -p netbot-evaluation \
  -f maquinasVirtuales/compose.evaluacion.yml up -d --build
```

Con una cuenta de administrador, abre **Sistema** y revisa el estado del proveedor. Desde **Chat** puedes hacer una consulta de diagnóstico o pedir una propuesta para una feria de prueba. Netbot usa el inventario simulado y las escrituras en UniFi siguen deshabilitadas. Para probar inventario, planos y aprobación manual puedes dejar ambas variables vacías.

## Instalación con integraciones reales

Usa [`docker-compose.prod.yml`](../src/docker-compose.prod.yml) con [la plantilla de entorno de producción](../src/deploy/production.env.example) y los [requisitos de despliegue](../src/README.md#seguridad-de-despliegue-y-remediación-de-auditoría). El operador configura PostgreSQL, DNS, TLS y las integraciones que utilizará. Las credenciales de escritura UniFi se configuran únicamente en el entorno del ejecutor.

Desde la raíz, con `src/.env` configurado y los servicios detenidos si es una actualización. Al actualizar, usa el nombre del proyecto Compose existente para conservar sus volúmenes. Los comandos usan `netbot`:

```sh
docker compose --env-file src/.env -p netbot -f maquinasVirtuales/compose.produccion.yml build
docker compose --env-file src/.env -p netbot -f maquinasVirtuales/compose.produccion.yml run --rm migrate
docker compose --env-file src/.env -p netbot -f maquinasVirtuales/compose.produccion.yml up -d
docker compose --env-file src/.env -p netbot -f maquinasVirtuales/compose.produccion.yml ps
```

Cuando se deban ejecutar planes aprobados, configura primero el contrato UniFi validado para la instalación y `UNIFI_WRITE_ENABLED=true` en el entorno del ejecutor. Luego inicia ese servicio:

```sh
docker compose --env-file src/.env -p netbot -f maquinasVirtuales/compose.produccion.yml --profile worker up -d --build worker
docker compose --env-file src/.env -p netbot -f maquinasVirtuales/compose.produccion.yml --profile worker ps worker
```

Revisa **Registro de cambios** después de aprobar. **Completado** indica que Netbot verificó la configuración en el controlador.

Los certificados, archivos `.env`, claves, credenciales Wi-Fi y bases de operación se suministran fuera del repositorio.

## Acceso al laboratorio original por ZeroTier

Las pruebas contra la infraestructura original se realizaron desde un equipo autorizado en la red privada de **ZeroTier**. Para repetirlas, el administrador de la red debe autorizar el dispositivo que ejecuta Netbot y habilitar el alcance de red hacia los servicios de laboratorio correspondientes. Comprueba desde la API y el ejecutor que existen rutas hacia UniFi, OPNsense y el NOC cuando se use esa integración. Las credenciales de cada servicio y la confianza TLS se gestionan por separado del acceso a ZeroTier.

La autorización de red y las credenciales del laboratorio se solicitan al responsable de la infraestructura. El despliegue simulado de evaluación funciona sin acceso a ZeroTier.
