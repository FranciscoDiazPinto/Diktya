"""Configuración de la aplicación a partir de variables de entorno."""

from __future__ import annotations

import logging
import re
import secrets
from functools import lru_cache
from ipaddress import ip_address
from urllib.parse import urlsplit
from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


logger = logging.getLogger("netbot.config")
_PUBLIC_PLACEHOLDERS = {"change-me-in-production", "replace-with-a-long-random-secret"}
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _plain_http_to_remote_host(url: str) -> bool:
    parts = urlsplit(url.strip())
    return parts.scheme.lower() == "http" and (parts.hostname or "") not in _LOCAL_HOSTS


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
        populate_by_name=True,
    )

    app_name: str = "Netbot"
    # Sin declarar el entorno rigen los controles de producción: olvidarlo no los apaga.
    environment: Literal["development", "test", "production"] = "production"
    database_url: str = Field("sqlite:///./netbot.db", repr=False)
    jwt_secret_key: str = Field("", repr=False)
    # Google Workspace is opt-in. Only pre-approved active staff can sign in.
    google_login_enabled: bool = False
    google_client_id: str = ""
    google_allowed_domains: list[str] = Field(default_factory=list)

    @field_validator("google_client_id")
    @classmethod
    def _google_client_id(cls, value: str) -> str:
        return value.strip()

    @field_validator("google_allowed_domains")
    @classmethod
    def _google_domains(cls, values: list[str]) -> list[str]:
        normalized = []
        for value in values:
            domain = value.strip().lower()
            if len(domain) > 253 or not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", domain):
                raise ValueError("Google requiere dominios exactos, sin @, comodines, rutas ni URL")
            if domain not in normalized:
                normalized.append(domain)
        return normalized

    @model_validator(mode="after")
    def _google_login_configuration(self) -> "Settings":
        if self.google_login_enabled and (
            not re.fullmatch(r"[A-Za-z0-9._-]+\.apps\.googleusercontent\.com", self.google_client_id)
            or not self.google_allowed_domains
        ):
            raise ValueError("Google login requiere GOOGLE_CLIENT_ID válido y GOOGLE_ALLOWED_DOMAINS explícitos")
        return self

    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    session_absolute_days: int = Field(30, ge=1, le=365)
    admin_email: Optional[str] = None
    admin_password: Optional[str] = Field(None, repr=False)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"

    # --- Monitoreo (Épica 002) ---
    # Fuente real por defecto. "mock" solo se usa si se pide de forma explícita.
    monitoring_provider: Literal["mock", "opnsense"] = "opnsense"
    noc_monitoring_dsn: SecretStr | None = None
    noc_monitoring_ca_bundle: str | None = None
    monitoring_cache_ttl_seconds: float = Field(5.0, ge=0, le=60)
    monitoring_stale_retention_seconds: float = Field(300.0, ge=0, le=86400)
    monitoring_mock_scenario: Literal["healthy", "degraded", "outage"] = "healthy"
    firewall_log_fetch_limit: int = Field(500, ge=1, le=5000)
    # Muestreo de tráfico en segundo plano para el gráfico del dashboard.
    monitoring_sample_interval_seconds: float = Field(5.0, gt=0)
    monitoring_history_seconds: float = Field(3600.0, gt=0)
    # Ciclo que persiste inventario, alertas y disponibilidad.
    monitoring_collector_enabled: bool = True
    monitoring_inventory_interval_seconds: float = Field(30.0, ge=1)
    monitoring_inventory_max_age_seconds: float = Field(60.0, gt=0)
    monitoring_retry_max_seconds: float = Field(300.0, ge=1)
    monitoring_source_failure_threshold: int = Field(2, ge=1)
    monitoring_availability_window_hours: int = Field(24, ge=1, le=720)
    # Horas durante las que se alerta un SSID/VLAN que dejó de estar activo.
    monitoring_inactive_alert_hours: float = Field(24.0, gt=0, le=720)
    monitoring_plan_max_bytes: int = Field(5_242_880, ge=1024, le=20_971_520)

    # Redes cuyo acceso se publica deliberadamente sin cuenta. Vacío = ninguna.
    guest_wifi_network_ids: list[int] = Field(default_factory=list)

    # Aprovisionamiento independiente del inventario de solo lectura.
    unifi_inventory_mode: Literal["disabled", "mock", "api"] = "disabled"
    unifi_api_base_url: str | None = None
    unifi_write_enabled: bool = False
    unifi_api_contract: str | None = None
    ssid_security_profiles_json: SecretStr | None = None
    ssid_delivery_key: SecretStr | None = None

    guest_email_recovery_enabled: bool = False
    guest_email_recovery_public_url: str = ""

    # --- Chatbot ---
    # Proveedor LLM seleccionable sin cambiar código (HU019).
    llm_provider: Literal["openrouter", "anthropic"] = "openrouter"
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str | None = "claude-opus-5-5"
    anthropic_timeout_seconds: float = Field(60.0, gt=0)
    # El razonamiento del modelo también consume este tope: no lo reduzcas al de OpenRouter.
    anthropic_max_tokens: int = Field(8000, ge=1024, le=64000)
    anthropic_effort: Literal["low", "medium", "high"] = "medium"
    # Reintento del lado del servidor en un modelo de respaldo si el principal rechaza.
    anthropic_refusal_fallback: bool = True
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str | None = None
    openrouter_timeout_seconds: float = Field(20.0, gt=0)
    openrouter_data_collection: Literal["allow", "deny"] = "deny"
    chat_max_message_chars: int = Field(2000, ge=1)
    chat_max_history_chars: int = Field(8000, ge=0)
    chat_max_history_turns: int = Field(8, ge=0)
    chat_max_tool_rounds: int = Field(3, ge=1)
    chat_max_output_tokens: int = Field(600, ge=1)

    # Secretos Wi-Fi fuera de la BD y del contexto LLM. Claves por referencia opaca.
    wifi_access_credentials_json: SecretStr | None = None
    # Sitio que sirve la instancia actual de monitoreo OPNsense/mock.
    monitoring_site_id: str | None = None
    network_status_max_age_seconds: float = Field(60.0, gt=0)

    # --- Tickets y notificaciones (Épica 005) ---
    ticket_agent_enabled: bool = True
    ticket_agent_interval_seconds: float = Field(15.0, ge=1)
    # JSON {"tipo_de_incidente": "baja|media|alta|critica"} que sustituye reglas por defecto.
    ticket_criticality_rules_json: Optional[str] = None
    # Dispositivos afectados a la vez desde los que se sube un nivel de criticidad.
    ticket_mass_incident_devices: int = Field(3, ge=2)
    # Cada ticket notifica a todo el equipo: una cuenta no debe poder inundarlo.
    ticket_create_limit_per_10min: int = Field(20, ge=1)
    # JSON {"critica": 15, ...}: minutos máximos sin atención por criticidad.
    ticket_attention_minutes_json: Optional[str] = None
    notification_email_enabled: bool = True
    notification_email_max_attempts: int = Field(5, ge=1, le=20)
    notification_email_retry_seconds: float = Field(60.0, ge=1)
    public_app_url: str = "http://localhost:5173"
    # Correo: sin SMTP_HOST solo se notifica dentro de la aplicación.
    smtp_host: Optional[str] = None
    smtp_port: int = Field(587, ge=1, le=65535)
    smtp_username: Optional[str] = None
    smtp_password: Optional[SecretStr] = None
    smtp_from: Optional[str] = None
    smtp_starttls: bool = True
    smtp_timeout_seconds: float = Field(10.0, gt=0)

    # Una reserva sin asignar se libera sola al vencer (HU009).
    vlan_reservation_ttl_hours: float = Field(72.0, gt=0, le=8760)
    # Reinicio de equipos (HU011): espera máxima del retorno y frecuencia de consulta.
    unifi_verification_attempts: int = Field(3, ge=1, le=10)
    unifi_verification_interval_seconds: float = Field(0.5, ge=0, le=30)
    unifi_verification_timeout_seconds: float = Field(10.0, gt=0, le=120)
    device_restart_timeout_seconds: float = Field(300.0, ge=10, le=3600)
    device_restart_poll_seconds: float = Field(5.0, gt=0, le=60)
    # Worker de cambios (proceso propio): frecuencia con que busca trabajos aprobados.
    change_worker_interval_seconds: float = Field(5.0, ge=1, le=300)
    csv_max_bytes: int = Field(1_048_576, ge=1024, le=10_485_760)
    csv_max_rows: int = Field(500, ge=1, le=1000)
    csv_preview_ttl_seconds: int = Field(900, ge=30, le=86400)
    csv_inventory_max_age_seconds: float = Field(60.0, gt=0, le=3600)

    # --- OPNsense ---
    # Se acepta OPNSENSE_BASE_URL (nombre actual de .env.example) y OPNSENSE_API_URL.
    opnsense_base_url: Optional[str] = Field(
        None, validation_alias=AliasChoices("OPNSENSE_BASE_URL", "OPNSENSE_API_URL")
    )
    opnsense_api_key: Optional[SecretStr] = None
    opnsense_api_secret: Optional[SecretStr] = None
    opnsense_verify_tls: bool = True
    opnsense_ca_bundle: Optional[str] = None
    opnsense_timeout_seconds: float = Field(5.0, gt=0)
    opnsense_connect_timeout_seconds: float = Field(3.0, gt=0)
    opnsense_dhcp_backend: Literal["dnsmasq", "kea"] = "dnsmasq"
    # El log de pf entrega hora local sin zona: hay que declarar la del firewall.
    opnsense_timezone: str = "UTC"

    # --- UniFi Network (API oficial, solo lectura) ---
    unifi_enabled: bool = True
    unifi_transport: Literal["direct", "connector"] = "direct"
    unifi_base_url: Optional[str] = None  # direct: https://<consola>
    unifi_console_id: Optional[str] = None  # connector: ID en Site Manager
    unifi_api_key: Optional[SecretStr] = None
    # Solo en el entorno del ejecutor CLI: el proceso web no necesita permiso de escritura.
    unifi_write_api_key: Optional[SecretStr] = None
    unifi_site: Optional[str] = None  # UUID o internalReference; opcional con un solo sitio
    unifi_verify_tls: bool = True
    unifi_ca_bundle: Optional[str] = None
    unifi_tls_server_name: str | None = None
    unifi_timeout_seconds: float = Field(10.0, gt=0)
    unifi_connect_timeout_seconds: float = Field(3.0, gt=0)

    @field_validator(
        "opnsense_base_url",
        "opnsense_api_key",
        "opnsense_api_secret",
        "opnsense_ca_bundle",
        "unifi_base_url",
        "unifi_console_id",
        "unifi_api_key",
        "unifi_write_api_key",
        "unifi_site",
        "unifi_ca_bundle",
        "unifi_tls_server_name",
        "ticket_criticality_rules_json",
        "ticket_attention_minutes_json",
        "smtp_host",
        "smtp_username",
        "smtp_password",
        "smtp_from",
        "openrouter_api_key",
        "openrouter_model",
        "anthropic_api_key",
        "anthropic_model",
        "wifi_access_credentials_json",
        "monitoring_site_id",
        mode="before",
    )
    @classmethod
    def _blank_to_none(cls, value: object) -> object:
        # .env.example deja estas variables vacías ("VAR=").
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("opnsense_timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("OPNSENSE_TIMEZONE debe ser una zona IANA válida") from exc
        return value

    @model_validator(mode="after")
    def _check_integration_urls(self) -> "Settings":
        """Sin credenciales la API arranca e informa la fuente como no configurada; una URL
        mal escrita, en cambio, es un error que conviene detener al inicio."""
        for name, url in (("OPNSENSE_BASE_URL", self.opnsense_base_url), ("UNIFI_BASE_URL", self.unifi_base_url)):
            if url is not None and not url.lower().startswith(("http://", "https://")):
                raise ValueError(f"{name} debe empezar con http:// o https://")
        if self.unifi_tls_server_name is not None:
            url = urlsplit(self.unifi_base_url or "")
            try:
                ip_address(url.hostname or "")
            except ValueError:
                raise ValueError("UNIFI_TLS_SERVER_NAME requiere una IP en UNIFI_BASE_URL") from None
            if (self.unifi_transport != "direct" or url.scheme != "https" or not self.unifi_verify_tls
                    or url.username is not None or url.password is not None):
                raise ValueError("UNIFI_TLS_SERVER_NAME requiere transporte directo HTTPS y verificación TLS activa")
            label = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
            if len(self.unifi_tls_server_name) > 253 or not re.fullmatch(
                rf"{label}(?:\.{label})+", self.unifi_tls_server_name
            ):
                raise ValueError("UNIFI_TLS_SERVER_NAME debe ser un nombre DNS válido")
        return self

    # SQLite compartido por workers en este equipo, separado de datos de negocio.
    security_rate_limit_path: str = "netbot-rate-limits.db"
    # Tope de cuerpo en rutas JSON sin regla propia. Se aplica antes de autenticar.
    max_json_body_bytes: int = Field(262_144, ge=65_536, le=4_194_304)
    # Llamadas diarias al proveedor LLM: acotan el costo aunque cambien las IP de origen.
    guest_llm_daily_budget: int = Field(2000, ge=1)
    chat_llm_daily_budget: int = Field(5000, ge=1)

    @model_validator(mode="after")
    def _production_security(self) -> "Settings":
        if self.environment != "production" and (not self.jwt_secret_key or self.jwt_secret_key in _PUBLIC_PLACEHOLDERS):
            # Un valor publicado en el repositorio nunca firma tokens, tampoco en desarrollo.
            self.jwt_secret_key = secrets.token_urlsafe(64)
            logger.warning("JWT_SECRET_KEY no configurada: se usa una clave temporal de este proceso.")
        if self.environment.lower() in {"production", "prod"}:
            if (len(self.jwt_secret_key) < 64 or len(set(self.jwt_secret_key)) < 16
                    or self.jwt_secret_key in _PUBLIC_PLACEHOLDERS):
                raise ValueError("JWT_SECRET_KEY requiere al menos 64 caracteres aleatorios. "
                                 "Sin ENVIRONMENT=development rigen las reglas de producción.")
            if self.admin_password and len(self.admin_password) < 12:
                raise ValueError("ADMIN_PASSWORD requiere al menos 12 caracteres")
            if _plain_http_to_remote_host(self.public_app_url):
                raise ValueError("PUBLIC_APP_URL requiere HTTPS en producción")
            if self.smtp_host and not self.smtp_starttls and self.smtp_host not in _LOCAL_HOSTS:
                raise ValueError("SMTP remoto requiere STARTTLS en producción")
            if self.database_url.startswith("sqlite"):
                logger.warning("Producción sobre SQLite: sin separación de roles ni privilegios de PostgreSQL.")
            if not self.unifi_verify_tls or not self.opnsense_verify_tls:
                raise ValueError("Producción requiere verificación TLS")
            for url in (self.unifi_base_url, self.opnsense_base_url, self.unifi_api_base_url):
                if url and urlsplit(url).scheme.lower() != "https":
                    raise ValueError("Producción requiere HTTPS para las integraciones")
            if self.guest_email_recovery_enabled:
                if urlsplit(self.guest_email_recovery_public_url).scheme != "https" or not self.smtp_starttls:
                    raise ValueError("La recuperación por correo requiere HTTPS y SMTP STARTTLS")
            for origin in self.cors_origins.split(","):
                if origin.strip() in {"null", "*"} or _plain_http_to_remote_host(origin):
                    raise ValueError("CORS requiere orígenes HTTPS explícitos en producción")
        return self

    @property
    def opnsense_missing(self) -> list[str]:
        return [name for name, value in (
            ("OPNSENSE_BASE_URL", self.opnsense_base_url),
            ("OPNSENSE_API_KEY", self.opnsense_api_key),
            ("OPNSENSE_API_SECRET", self.opnsense_api_secret),
        ) if value is None]

    @property
    def unifi_missing(self) -> list[str]:
        target = ("UNIFI_CONSOLE_ID", self.unifi_console_id) if self.unifi_transport == "connector" \
            else ("UNIFI_BASE_URL", self.unifi_base_url)
        return [name for name, value in (target, ("UNIFI_API_KEY", self.unifi_api_key)) if value is None]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
