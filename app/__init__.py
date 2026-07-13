"""
Credit Pulse V2 - Application factory.
"""
import os
from flask import Flask, session

from app.config import get_config
from app.extensions import db, login_manager, migrate, csrf


def create_app(config_name=None):
    app = Flask(__name__,
                template_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates'),
                static_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static'))
    app.config.from_object(get_config(config_name))

    # Make sure instance/ exists for the default sqlite file
    os.makedirs(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance'), exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # All model modules must be imported before create_all()/migrations
    # see them - app.models.__init__ already imports every model.
    from app import models  # noqa: F401

    @login_manager.user_loader
    def load_user(user_id):
        return models.Admin.query.get(int(user_id))

    # Default language per-request (mirrors the legacy utils/translations.get_lang)
    @app.before_request
    def ensure_lang_default():
        session.setdefault('lang', app.config.get('DEFAULT_LANGUAGE', 'ar'))

    # ---- Blueprints ----
    from app.employee.routes import employee_bp
    from app.auth.routes import auth_bp
    from app.admin.routes import admin_bp
    from app.departments.routes import departments_bp
    from app.questions.routes import questions_bp
    from app.admin_users.routes import admin_users_bp
    from app.surveys.routes import surveys_bp
    from app.analytics.routes import analytics_bp
    from app.export.routes import export_bp
    from app.ai.routes import ai_bp

    app.register_blueprint(employee_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(departments_bp)
    app.register_blueprint(questions_bp)
    app.register_blueprint(admin_users_bp)
    app.register_blueprint(surveys_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(export_bp)
    app.register_blueprint(ai_bp)

    return app
