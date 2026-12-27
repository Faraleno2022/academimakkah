"""
Django settings for ecole_moderne project.
"""

from pathlib import Path
import os

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

# =================== Base ===================
BASE_DIR = Path(__file__).resolve().parent.parent


def _load_plain_env(path):
    if not path.exists():
        return
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip())


def _env_list(name):
    return [value.strip() for value in os.environ.get(name, '').split(',') if value.strip()]


RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME', '').strip()

# Charger .env si disponible
if load_dotenv:
    load_dotenv(BASE_DIR / ".env")
else:
    _load_plain_env(BASE_DIR / ".env")

# =================== Clés et debug ===================
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'dev-unsafe-key')

# URL secrète de l'admin Django (anti-scan des robots pirates sur /admin/)
# Personnalisable via DJANGO_ADMIN_URL dans le .env du serveur
ADMIN_URL = os.environ.get('DJANGO_ADMIN_URL', 'gestion-secrete-2026').strip('/') + '/'

DEBUG_DEFAULT = 'false' if RENDER_EXTERNAL_HOSTNAME else 'true'
DEBUG = os.environ.get('DJANGO_DEBUG', DEBUG_DEFAULT).lower() == 'true'

# =================== Hôtes et CSRF ===================
if DEBUG:
    ALLOWED_HOSTS = ['*']  # Accepter tous les hôtes en développement
    CSRF_TRUSTED_ORIGINS = [
        'http://127.0.0.1:8000',
        'http://127.0.0.1:8001',
        'http://localhost:8000',
        'http://localhost:8001',
        'http://127.0.0.1:50148',
        'http://localhost:50148',
        'https://127.0.0.1:8000',
        'https://127.0.0.1:8001',
        'https://localhost:8000',
        'https://localhost:8001',
        'https://myschoolgn.space',
        'https://www.myschoolgn.space',
        'https://makkahacademie.com',
        'https://www.makkahacademie.com',
    ]
else:
    ALLOWED_HOSTS = [
        'gshadjakanfingdiane.pythonanywhere.com',
        'myschoolgn.pythonanywhere.com',
        'myschoolgn.space',
        'www.myschoolgn.space',
        'makkahacademie.com',
        'www.makkahacademie.com',
        'myschool-rn3d.onrender.com',
    ] + _env_list('DJANGO_ALLOWED_HOSTS')
    if RENDER_EXTERNAL_HOSTNAME:
        ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

    CSRF_TRUSTED_ORIGINS = [
        'https://gshadjakanfingdiane.pythonanywhere.com',
        'https://myschoolgn.pythonanywhere.com',
        'https://myschoolgn.space',
        'https://www.myschoolgn.space',
        'https://makkahacademie.com',
        'https://www.makkahacademie.com',
        'https://myschool-rn3d.onrender.com',
    ] + _env_list('DJANGO_CSRF_TRUSTED_ORIGINS')
    if RENDER_EXTERNAL_HOSTNAME:
        CSRF_TRUSTED_ORIGINS.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')

# =================== Sécurité ===================
# Désactivé pour développement local
if DEBUG:
    CSRF_COOKIE_SECURE = False
    SESSION_COOKIE_SECURE = False
    SECURE_SSL_REDIRECT = False
    SECURE_HSTS_SECONDS = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    SECURE_CONTENT_TYPE_NOSNIFF = False
    SECURE_BROWSER_XSS_FILTER = False
    X_FRAME_OPTIONS = 'SAMEORIGIN'
    SECURE_REFERRER_POLICY = 'no-referrer-when-downgrade'
    
    CSRF_COOKIE_HTTPONLY = False
    SESSION_COOKIE_HTTPONLY = False
    SESSION_COOKIE_SAMESITE = 'Lax'
    CSRF_COOKIE_SAMESITE = 'Lax'
    SESSION_EXPIRE_AT_BROWSER_CLOSE = False
    
    SECURE_PROXY_SSL_HEADER = None
    USE_X_FORWARDED_HOST = False
else:
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_BROWSER_XSS_FILTER = True
    X_FRAME_OPTIONS = 'DENY'
    SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
    
    CSRF_COOKIE_HTTPONLY = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Strict'
    CSRF_COOKIE_SAMESITE = 'Strict'
    SESSION_EXPIRE_AT_BROWSER_CLOSE = True
    
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    USE_X_FORWARDED_HOST = True

# =================== Applications ===================
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',

    # Applications de gestion scolaire
    'eleves',
    'paiements',
    'depenses',
    'salaires',
    'utilisateurs',
    'rapports',
    'administration',
    'bus',
    'notes',
    'presence',
    'abonnements',
    'examen_accueil',
    'synchronisation.apps.SynchronisationConfig',
    'axes',
]

# =================== Middleware ===================
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'ecole_moderne.static_middleware.StaticFallbackWhiteNoiseMiddleware',
    'django.middleware.gzip.GZipMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'notes.middleware_acces_enseignants.AccesEnseignantMiddleware',
    'utilisateurs.middleware.MenuPermissionMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'utilisateurs.middleware.ProfilAccessMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Vérification licence : bloque l'accès web si essai/licence expiré
    'ecole_moderne.licence_middleware.LicenceMiddleware',
    # Protection anti brute-force
    'axes.middleware.AxesMiddleware',
    # Mode lecture seule : bloque toute action pour les comptes en consultation
    'utilisateurs.middleware.LectureSeuleMiddleware',
    # Rend la requête courante accessible aux signaux de la corbeille mémoire
    'administration.middleware.audit.AuditContextMiddleware',
    'synchronisation.realtime.SyncPageRevisionMiddleware',
]

# Ajouter middlewares d'optimisation images
if DEBUG:
    MIDDLEWARE += [
        'ecole_moderne.image_cache_middleware.ImageCacheMiddleware',
        'ecole_moderne.image_optimization_middleware.ImageOptimizationMiddleware',
    ]
else:
    MIDDLEWARE.append('ecole_moderne.image_optimization_middleware.ImageOptimizationMiddleware')
    from .middleware_config import production_middlewares
    MIDDLEWARE = production_middlewares(MIDDLEWARE)

# =================== Authentication Backends ===================
AUTHENTICATION_BACKENDS = [
    'axes.backends.AxesStandaloneBackend',
    'django.contrib.auth.backends.ModelBackend',
]

# =================== Django-Axes (anti brute-force) ===================
from datetime import timedelta as _timedelta
AXES_FAILURE_LIMIT = 10             # Bloquer après 10 tentatives échouées (tolérant aux fautes de frappe)
# Déblocage AUTOMATIQUE après 30 min : un verrou n'est JAMAIS permanent.
# (timedelta explicite = auto-recovery garanti via le handler base de données)
AXES_COOLOFF_TIME = _timedelta(minutes=30)
AXES_LOCKOUT_PARAMETERS = ['username', 'ip_address']  # Bloquer par utilisateur + IP
AXES_RESET_ON_SUCCESS = True        # Réinitialiser le compteur après un login réussi
AXES_ENABLE_ADMIN = True            # Voir les tentatives dans l'admin Django
AXES_LOCKOUT_URL = '/utilisateurs/login/'  # Rediriger vers le login après blocage
# Afficher la page de blocage conviviale (message + numéro admin + lien déverrouillage)
# au lieu du message générique anglais d'axes.
AXES_LOCKOUT_TEMPLATE = 'utilisateurs/locked_out.html'
AXES_SENSITIVE_PARAMETERS = ['password']
# Ne surveiller QUE la page de login (ne pas bloquer les autres POST publics)
import re as _re
AXES_URL_REGEX = _re.compile(r'^/utilisateurs/login/$')

ROOT_URLCONF = 'ecole_moderne.urls'

# =================== Annee scolaire ===================
# La nouvelle annee est proposee automatiquement apres cette date.
# Par defaut : 30 juin de l'annee de fin (ex: 2025-2026 -> 30/06/2026).
ANNEE_SCOLAIRE_FIN_MOIS = int(os.environ.get('ANNEE_SCOLAIRE_FIN_MOIS', '6'))
ANNEE_SCOLAIRE_FIN_JOUR = int(os.environ.get('ANNEE_SCOLAIRE_FIN_JOUR', '30'))

# =================== Templates ===================
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'utilisateurs.context_processors.user_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'ecole_moderne.wsgi.application'

# =================== Base de données ===================

if DEBUG or not os.environ.get('DJANGO_DB_NAME'):
    # Utiliser SQLite en développement local (et sur le Desktop packagé, qui
    # tourne toujours avec DJANGO_DEBUG=true, cf. run_server.py).
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            # SQLite verrouille par defaut tout le fichier pendant une
            # ecriture : plusieurs utilisateurs (postes, onglets, ou le
            # worker de synchronisation en tache de fond) qui interrogent
            # l'API en meme temps declenchaient "database is locked" au
            # premier vrai concurrentiel. timeout releve la patience avant
            # cette erreur ; le mode WAL (active juste en dessous) permet
            # aux lectures de continuer pendant une ecriture au lieu de se
            # bloquer entre elles.
            "OPTIONS": {"timeout": 20},
        }
    }
else:
    # Utiliser MySQL sur PythonAnywhere en production
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.environ.get("DJANGO_DB_NAME", "myschoolgn$myschooldb"),
            "USER": os.environ.get("DJANGO_DB_USER", "myschoolgn"),
            "PASSWORD": os.environ.get("DJANGO_DB_PASSWORD", ""),
            "HOST": os.environ.get("DJANGO_DB_HOST", "myschoolgn.mysql.pythonanywhere-services.com"),
            "PORT": os.environ.get("DJANGO_DB_PORT", "3306"),
            "OPTIONS": {
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
                "charset": "utf8mb4",
                "connect_timeout": 10,      # Timeout connexion initiale
                "read_timeout": 30,         # Timeout lecture requête
                "write_timeout": 30,        # Timeout écriture
            },
            # PythonAnywhere MySQL wait_timeout = 300s → on reste sous ce seuil
            "CONN_MAX_AGE": 270,
        }
    }

if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    from django.db.backends.signals import connection_created

    def _activer_wal_sqlite(sender, connection, **kwargs):
        """WAL : les lectures ne sont plus bloquees par une ecriture en
        cours (postes/onglets multiples, worker de sync en arriere-plan).
        synchronous=NORMAL est la contrepartie recommandee avec WAL (sur)."""
        if connection.vendor != "sqlite":
            return
        with connection.cursor() as curseur:
            curseur.execute("PRAGMA journal_mode=WAL;")
            curseur.execute("PRAGMA synchronous=NORMAL;")

    connection_created.connect(_activer_wal_sqlite)

# =================== Cache (vitesse maximale) ===================
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "myschool-cache-v1",
        "OPTIONS": {
            "MAX_ENTRIES": 2000,        # Nombre max d'entrées en mémoire
            "CULL_FREQUENCY": 4,        # Supprime 1/4 du cache quand MAX_ENTRIES atteint
        },
        "TIMEOUT": 600,                 # 10 minutes par défaut
    }
}

# Sessions en base uniquement. Le cache par défaut est propre à chaque processus
# (LocMemCache) : avec plusieurs processus web (PythonAnywhere), « cached_db »
# servait une copie périmée de la session à un autre processus — année active
# perdue, aperçu de nouvelle année « expiré », création par lots interrompue.
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_AGE = 86400 * 7   # 7 jours (évite reconnexions fréquentes)

# =================== Auth & mots de passe ===================
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 12}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LOGIN_URL = '/utilisateurs/login/'
LOGIN_REDIRECT_URL = '/eleves/'
LOGOUT_REDIRECT_URL = '/utilisateurs/login/'

# =================== Internationalisation ===================
LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Africa/Conakry'
USE_I18N = True
USE_TZ = True

USE_THOUSAND_SEPARATOR = False
THOUSAND_SEPARATOR = ' '
NUMBER_GROUPING = 3
DEFAULT_CURRENCY = 'GNF'
DEFAULT_COUNTRY_CODE = '+224'

# =================== Static & Media ===================
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Django 5.2 n'utilise plus STATICFILES_STORAGE : le backend doit être déclaré
# dans STORAGES. WhiteNoise compresse les ressources en production sans imposer
# de manifeste, afin qu'un fichier nouvellement déployé reste accessible même
# pendant une reconstruction du dossier collectstatic.
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage'
            if DEBUG else
            'whitenoise.storage.CompressedStaticFilesStorage'
        ),
    },
}

# Filet de sécurité (Render et PythonAnywhere) : si STATIC_ROOT est incomplet,
# par exemple quand collectstatic a été oublié après un déploiement, WhiteNoise
# retrouve les fichiers versionnés dans STATICFILES_DIRS au redémarrage. Les
# fichiers collectés (et compressés) restent prioritaires, cf. static_middleware.
WHITENOISE_USE_FINDERS = True
WHITENOISE_MIMETYPES = {'.m3u8': 'application/vnd.apple.mpegurl', '.m4s': 'video/iso.segment'}
# Les segments H.264/AAC sont déjà compressés : ne pas les recompresser en
# gzip/Brotli pendant collectstatic. Les scripts et playlists restent compressés.
from whitenoise.compress import Compressor as _StaticCompressor
WHITENOISE_SKIP_COMPRESS_EXTENSIONS = (*_StaticCompressor.SKIP_COMPRESS_EXTENSIONS, 'm4s')

# =================== Logging ===================
LOGS_DIR = BASE_DIR / 'logs'
os.makedirs(LOGS_DIR, exist_ok=True)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'verbose': {'format': '{levelname} {asctime} {module} {message}', 'style': '{'}},
    'handlers': {
        'file': {'level': 'INFO', 'class': 'logging.FileHandler', 'filename': LOGS_DIR / 'django.log', 'formatter': 'verbose'},
        'console': {'class': 'logging.StreamHandler', 'formatter': 'verbose'},
    },
    'loggers': {
        'django.request': {'handlers': ['file', 'console'], 'level': 'ERROR', 'propagate': True},
    },
    'root': {'handlers': ['console', 'file'], 'level': 'INFO'},
}

# =================== Uploads ===================
FILE_UPLOAD_MAX_MEMORY_SIZE = 5242880
DATA_UPLOAD_MAX_MEMORY_SIZE = 5242880
DATA_UPLOAD_MAX_NUMBER_FIELDS = 5000

# =================== E-mail (envoi des badges d'inscription) ===================
# Sans DJANGO_EMAIL_HOST, aucun e-mail n'est tenté : le badge se télécharge sur le site.
EMAIL_HOST = os.environ.get('DJANGO_EMAIL_HOST', 'localhost')
EMAIL_PORT = int(os.environ.get('DJANGO_EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.environ.get('DJANGO_EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('DJANGO_EMAIL_HOST_PASSWORD', '')
EMAIL_USE_SSL = os.environ.get('DJANGO_EMAIL_USE_SSL', 'false').lower() in {'1', 'true', 'yes'}
EMAIL_USE_TLS = not EMAIL_USE_SSL and os.environ.get('DJANGO_EMAIL_USE_TLS', 'true').lower() in {'1', 'true', 'yes'}
DEFAULT_FROM_EMAIL = os.environ.get(
    'DJANGO_DEFAULT_FROM_EMAIL', f"Académie Makkah <{EMAIL_HOST_USER or 'academiemakkah@gmail.com'}>")
EMAIL_ACTIF = bool(os.environ.get('DJANGO_EMAIL_HOST'))

# =================== Intégrations externes ===================
TWILIO_ENABLED = os.getenv("TWILIO_ENABLED", "false").lower() in {"1", "true", "yes"}
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN', '')
PHONE_VERIFY_TTL_SECONDS = int(os.environ.get('PHONE_VERIFY_TTL_SECONDS', 4 * 3600))

# =================== Synchronisation offline/online ===================
MYSCHOOL_SYNC_SERVER_URL = os.environ.get('MYSCHOOL_SYNC_SERVER_URL', '').rstrip('/')
MYSCHOOL_SYNC_DEVICE_ID = os.environ.get('MYSCHOOL_SYNC_DEVICE_ID', '')
MYSCHOOL_SYNC_TOKEN = os.environ.get('MYSCHOOL_SYNC_TOKEN', '')
MYSCHOOL_SYNC_ADMIN_TOKEN = os.environ.get('MYSCHOOL_SYNC_ADMIN_TOKEN', '')
MYSCHOOL_SYNC_ECOLE_ID = os.environ.get('MYSCHOOL_SYNC_ECOLE_ID', '')

# =================== Paramètres de sécurité ===================
BLOCK_SUPERUSER_PUBLIC_LOGIN = False
ADMIN_WHITELIST_IPS = [ip.strip() for ip in os.environ.get('ADMIN_WHITELIST_IPS', '').split(',') if ip.strip()]
MAX_CONNECTIONS_PER_IP = 10
IP_BLOCK_DURATION = 86400
MAX_LOGIN_ATTEMPTS = 5
LOGIN_BLOCK_DURATION = 300

# Code de vérification pour les suppressions et déverrouillages critiques.
# IMPORTANT : Définir via variable d'environnement, ne JAMAIS hardcoder dans le code source.
SECURITY_VERIFICATION_CODE = os.environ.get('SECURITY_VERIFICATION_CODE', '')
