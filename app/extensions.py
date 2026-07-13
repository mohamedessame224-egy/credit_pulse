"""
Credit Pulse V2 - Shared Flask extensions.

Created here (not inside app/__init__.py) to avoid circular imports:
models import `db` from this module, and the app factory imports both
models and this module.
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_wtf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
csrf = CSRFProtect()

login_manager.login_view = 'auth.login'
login_manager.login_message = None  # we render our own bilingual message
