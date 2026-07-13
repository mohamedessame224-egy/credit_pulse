"""
Credit Pulse V2 - Application configuration.

Reads everything sensitive from environment variables (.env file in dev).
Switching DATABASE_URL from sqlite to postgresql is the ONLY change needed
to move from development to production - no code changes required.
"""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class BaseConfig:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-insecure-key-change-me')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}

    # Basic session-cookie hardening. SESSION_COOKIE_SECURE is set per
    # environment below (must be False for plain-HTTP local dev, True
    # once the site is served over HTTPS in production).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    REMEMBER_COOKIE_HTTPONLY = True

    # AI (Phase 5/6) - kept here from the start so the AI layer just has to
    # read these, no architecture change needed later. Gemini is the
    # active provider (Phase 6 switch from OpenAI); OPENAI_API_KEY is
    # kept for anyone who wants to switch app/ai/analyzer.py back.
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
    GEMINI_MODEL = os.environ.get('GEMINI_MODEL')

    LANGUAGES = ['ar', 'en']
    DEFAULT_LANGUAGE = 'ar'


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SESSION_COOKIE_SECURE = False  # plain HTTP on localhost - a Secure cookie would never be sent back
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'credit_pulse.db')
    )


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = True  # requires the site to actually be served over HTTPS
    # In production DATABASE_URL must be set, e.g.:
    # postgresql://user:password@host:5432/credit_pulse
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False


CONFIG_MAP = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
}


def get_config(name=None):
    name = name or os.environ.get('FLASK_ENV', 'development')
    return CONFIG_MAP.get(name, DevelopmentConfig)
