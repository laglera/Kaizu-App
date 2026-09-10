"""Configuración central de la aplicación, leída de variables de entorno.

Toda la configuración vive aquí: ningún módulo lee `os.environ` por su cuenta.
Ver `.env.example` en la raíz del repo para la lista completa de variables.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        # Un valor mal puesto para el arranque con un error que, por defecto, lo repite
        # entero, y ese error acaba en el log del hosting. Casi todo lo que se configura
        # aquí es secreto: así se filtró una contraseña de la base de datos el 10 de
        # septiembre, pegada sola donde iba la URL. El error sigue diciendo qué variable
        # falla y por qué, que es lo que hace falta para arreglarla.
        hide_input_in_errors=True,
    )

    # --- Entorno ---
    ENV: Literal["local", "ci", "staging", "production"] = "local"
    DEBUG: bool = True
    APP_NAME: str = "Kaizu API"
    API_V1_PREFIX: str = "/api/v1"

    @computed_field
    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    # --- Base de datos ---
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "kaizu"
    POSTGRES_PASSWORD: str = "kaizu"
    POSTGRES_DB: str = "kaizu"
    DATABASE_URL: PostgresDsn | None = None

    @computed_field
    @property
    def sqlalchemy_url(self) -> str:
        """URL de conexión síncrona (psycopg 3)."""
        if self.DATABASE_URL:
            raw = str(self.DATABASE_URL)
            # Normaliza el driver: Railway/Render entregan `postgresql://` a secas.
            if raw.startswith("postgresql://"):
                raw = raw.replace("postgresql://", "postgresql+psycopg://", 1)
            return raw
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10

    # --- Autenticación (JWT propio, ver ADR-002) ---
    JWT_SECRET_KEY: str = "cambiame-en-produccion-esto-no-es-un-secreto"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # --- Entrar con Google (Fase 7, ADR-035) ---
    # Sin estas dos credenciales el botón no se pinta, los endpoints responden que el
    # método no está configurado y todo lo demás funciona igual, como Sentry sin DSN. Se
    # sacan de https://console.cloud.google.com/apis/credentials, creando un "ID de
    # cliente de OAuth" de tipo aplicación web y declarando allí, una por una, las URIs de
    # redirección que use el frontend (`/entrar/google` y `/perfil/google`).
    #
    # No se pide ningún permiso más allá de la identidad (`openid email profile`) y no se
    # guarda ningún token de Google: se canjea el código, se lee quién es y se tira.
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # --- Registro y contraseñas (Fase 1) ---
    PASSWORD_MIN_LENGTH: int = 10
    # Verificar el email no bloquea el acceso en Fase 1: el usuario que acaba de
    # registrarse tiene que poder elegir sus hábitos sin salir a buscar un correo. En
    # Fase 2 la subida de evidencia sí lo exigirá, y este flag es el que lo activa.
    REQUIRE_VERIFIED_EMAIL: bool = False
    EMAIL_VERIFICATION_TTL_HOURS: int = 24
    PASSWORD_RESET_TTL_MINUTES: int = 60

    # --- Correo transaccional ---
    # `console` escribe el correo en el log en lugar de enviarlo: en local el enlace de
    # verificación se copia de la terminal y no hace falta un proveedor SMTP para
    # desarrollar el flujo completo.
    EMAIL_BACKEND: Literal["console", "smtp"] = "console"
    EMAIL_FROM: str = "Kaizu <no-reply@kaizu.app>"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_STARTTLS: bool = True

    # --- CORS ---
    FRONTEND_ORIGIN: str = "http://localhost:3000"
    EXTRA_CORS_ORIGINS: str = ""

    @computed_field
    @property
    def cors_origins(self) -> list[str]:
        extra = [o.strip() for o in self.EXTRA_CORS_ORIGINS.split(",") if o.strip()]
        return [self.FRONTEND_ORIGIN, *extra]

    # --- Almacenamiento de evidencia (S3/R2, ver ADR-003) ---
    STORAGE_ENDPOINT_URL: str | None = None  # None = AWS S3; R2/MinIO requieren endpoint
    STORAGE_REGION: str = "eu-central-1"  # jurisdicción UE obligatoria (RGPD)
    STORAGE_BUCKET: str = "kaizu-evidence-dev"
    STORAGE_ACCESS_KEY_ID: str = ""
    STORAGE_SECRET_ACCESS_KEY: str = ""
    STORAGE_SIGNED_URL_TTL_SECONDS: int = 300  # URLs firmadas de vida corta

    # --- Límites de media (DECISIONS.md §6.2) ---
    MAX_PHOTO_BYTES: int = 10 * 1024 * 1024
    MAX_VIDEO_BYTES: int = 50 * 1024 * 1024
    MAX_VIDEO_SECONDS: int = 30
    EVIDENCE_RETENTION_DAYS: int = 90

    MAX_AVATAR_BYTES: int = 2 * 1024 * 1024

    # --- Cumplimiento (DECISIONS.md §6.1) ---
    MIN_SIGNUP_AGE: int = 16

    # --- Analítica de producto (PostHog, hosting UE) ---
    POSTHOG_API_KEY: str = ""
    POSTHOG_HOST: str = "https://eu.i.posthog.com"
    ANALYTICS_ENABLED: bool = False

    # --- Scheduler / cierre de día (DECISIONS.md §3) ---
    SCHEDULER_ENABLED: bool = False  # el worker se arranca como proceso propio
    DAY_CLOSE_HOUR_LOCAL: int = Field(default=4, ge=0, le=23)  # corte a las 04:00 locales
    SCHEDULER_TICK_MINUTE: int = 5  # minuto de cada hora en que barre zonas horarias
    # Hora local a la que se avisa de los hábitos que quedan por registrar. Las 20:00
    # dejan margen para hacer algo al respecto; un recordatorio a las 23:30 solo informa
    # de que el día ya está perdido.
    REMINDER_HOUR_LOCAL: int = Field(default=20, ge=0, le=23)
    # Hora local a la que se purga la evidencia que ha cumplido la retención (ADR-007).
    PURGE_HOUR_LOCAL: int = Field(default=5, ge=0, le=23)
    # Hora local a la que se revisa si algún hábito se ha quedado corto o largo (Fase 4).
    # Las 10:00: la propuesta pide una decisión, y de madrugada llegaría ya vieja.
    SUGGESTION_HOUR_LOCAL: int = Field(default=10, ge=0, le=23)

    # --- Disparador externo del worker (ADR-041) ---
    # Con esta clave puesta, la API expone `POST /api/v1/cron/tick`: un tick del worker
    # ejecutado desde fuera, para hostings sin proceso en segundo plano. Vacía, la ruta no
    # existe y todo lo demás funciona igual, como Sentry sin DSN.
    #
    # Se genera con `openssl rand -hex 32` y **no vale una corta**: detrás de esta ruta
    # está el cierre de día, que es la mecánica entera del juego. Por eso se exigen 32
    # caracteres para que la ruta se active; con menos, arranca igual pero sin ella.
    CRON_SECRET_KEY: str = ""
    CRON_SECRET_MIN_LENGTH: int = 32
    # Cuántas horas hacia atrás puede recuperar un tick que llega tarde. El disparador
    # externo no es puntual —un cron de GitHub Actions se retrasa con frecuencia y a veces
    # se salta una ejecución—, así que cada tick mira hasta dónde llegó el anterior y cubre
    # el hueco. El tope existe para que volver después de una caída larga no sea un barrido
    # de cientos de horas en una sola petición HTTP.
    CRON_MAX_CATCHUP_HOURS: int = Field(default=6, ge=1, le=48)

    @computed_field
    @property
    def cron_habilitado(self) -> bool:
        return len(self.CRON_SECRET_KEY) >= self.CRON_SECRET_MIN_LENGTH

    # --- Compañero (DECISIONS.md §5) ---
    # --- Notificaciones push (Fase 3) ---
    # Web Push con VAPID: el estándar del navegador, sin servicio contratado detrás. Sin
    # clave privada el push queda inerte y la app funciona igual, como Sentry sin DSN.
    # Se generan con `python -m app.push_keys` y NO se rotan a la ligera: cambiarlas
    # invalida todas las suscripciones vivas y cada navegador tiene que volver a pedirlas.
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""
    # Contacto que el servicio de push usa para avisar de problemas. Manda un correo real.
    VAPID_SUBJECT: str = "mailto:hola@kaizu.app"

    BUDDY_INVITE_TTL_HOURS: int = 72

    # --- Integraciones de actividad (Fase 4, ADR-024) ---
    # Strava es el único proveedor que se puede leer desde un servidor web: Apple Health
    # no tiene API de servidor y las Fit APIs de Google están retiradas. Sin estas dos
    # credenciales la función queda inerte y la app no ofrece conectar nada, igual que
    # Sentry sin DSN. Se sacan de https://www.strava.com/settings/api.
    STRAVA_CLIENT_ID: str = ""
    STRAVA_CLIENT_SECRET: str = ""
    # Cifra los tokens de OAuth guardados. Sin ella no se conecta nada aunque Strava esté
    # configurado: es preferible no ofrecer la función a guardar credenciales de terceros
    # en claro. Se genera con `python -m app.integration_keys`; rotarla obliga a todo el
    # mundo a volver a conectar, y por eso NO se deriva de JWT_SECRET_KEY.
    INTEGRATIONS_SECRET_KEY: str = ""

    # --- Pasarela de pago (Fase 5, ADR-030) ---
    # Sin estas claves la aplicación no ofrece suscribirse y todo lo demás funciona igual,
    # como Sentry sin DSN. Se sacan del panel de Stripe: la clave secreta de
    # https://dashboard.stripe.com/apikeys y los dos identificadores de precio de los
    # productos que se creen allí (`price_...`, no `prod_...`).
    #
    # El importe NO se configura aquí a propósito: lo dice Stripe y se lee de allí. Dos
    # sitios donde escribir un precio son dos sitios que pueden discrepar, y anunciar un
    # precio distinto del que se cobra es un problema legal, no un fallo de interfaz.
    STRIPE_SECRET_KEY: str = ""
    STRIPE_PRICE_MENSUAL: str = ""
    STRIPE_PRICE_ANUAL: str = ""
    # El secreto con el que se firma cada aviso del webhook (`whsec_...`). Sin él la ruta
    # del webhook rechaza todo: un endpoint público que acepta "esta persona ha pagado"
    # sin comprobar quién lo dice es una suscripción gratis para cualquiera.
    STRIPE_WEBHOOK_SECRET: str = ""

    # --- Moderación de contenido (DECISIONS.md §6.3) ---
    # `noop` no clasifica nada y deja pasar la evidencia; la detección de reutilización por
    # pHash funciona igualmente porque no depende de ningún proveedor externo. Cuando se
    # contrate uno (Rekognition, Cloudflare Images, Hive), se implementa su backend en
    # `app/services/moderation.py` y se cambia este valor: nada más del código cambia.
    MODERATION_BACKEND: Literal["noop"] = "noop"

    # --- Verificación de plausibilidad (Fase 4, ADR-026) ---
    # Otra pregunta distinta de la anterior: no "¿esto es contenido inapropiado?" sino
    # "¿esta foto demuestra lo que dice?". `noop` no evalúa nada y la app funciona igual.
    # Con `claude` hace falta además la clave; sin ella queda inerte, como Sentry sin DSN.
    PLAUSIBILITY_BACKEND: Literal["noop", "claude"] = "noop"
    ANTHROPIC_API_KEY: str = ""
    PLAUSIBILITY_MODEL: str = "claude-opus-5"

    # --- Endurecimiento (Fase 8, ADR-036 y ADR-037) ---
    # Cuántos proxies propios hay delante de la API. Decide de dónde se lee la IP del
    # cliente para contar peticiones: con 0 no se mira `X-Forwarded-For` en absoluto,
    # porque esa cabecera la escribe cualquiera y creérsela sin proxy delante es dejar que
    # cada petición diga desde qué IP viene. En Render, Fly o detrás de un Cloudflare
    # propio el valor es 1; con dos capas, 2. Ver `app.core.ratelimit.ip_del_cliente`.
    TRUSTED_PROXY_HOPS: int = Field(default=0, ge=0, le=4)
    RATE_LIMIT_ENABLED: bool = True
    # `memoria` cuenta en el proceso; con varias réplicas el límite efectivo se multiplica
    # por el número de procesos. `ninguno` lo apaga entero, que es lo que quieren los
    # tests que no lo están probando. El día que haga falta exactitud entre réplicas se
    # añade `redis` implementando la misma interfaz.
    RATE_LIMIT_BACKEND: Literal["memoria", "ninguno"] = "memoria"
    # Fuerza `Strict-Transport-Security`. Fuera de producción se deja apagado a propósito:
    # el navegador recuerda la cabecera por dominio, y un `localhost` marcado como
    # solo-HTTPS es una tarde perdida en cualquier otro proyecto que use ese mismo puerto.
    HSTS_ENABLED: bool = False
    HSTS_MAX_AGE: int = 63072000  # dos años, el valor que pide la lista de precarga

    # --- Observabilidad ---
    SENTRY_DSN: str = ""
    # Fracción de peticiones con traza de rendimiento. 0.1 en producción es suficiente
    # para ver percentiles y no convierte la monitorización en el mayor coste del mes.
    SENTRY_TRACES_SAMPLE_RATE: float = Field(default=0.1, ge=0.0, le=1.0)
    LOG_LEVEL: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
