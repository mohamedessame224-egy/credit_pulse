"""
Credit Pulse V2 - Admin user model.
"""
from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class AdminRole:
    ADMIN = 'ADMIN'
    SUPER_ADMIN = 'SUPER_ADMIN'

    ALL = (ADMIN, SUPER_ADMIN)


class Admin(UserMixin, db.Model):
    __tablename__ = 'admins'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    name_ar = db.Column(db.String(120), default='المدير')
    name_en = db.Column(db.String(120), default='Administrator')
    role = db.Column(db.String(20), nullable=False, default=AdminRole.ADMIN)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    last_login_at = db.Column(db.DateTime, nullable=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_super_admin(self):
        return self.role == AdminRole.SUPER_ADMIN

    # NOTE: `is_active` above is a real db.Column, which intentionally
    # shadows flask_login.UserMixin's `is_active` property (UserMixin
    # defaults everyone to active=True; we want our own DB flag to control
    # whether a deactivated admin can log in).

    def name(self, lang='ar'):
        return self.name_ar if lang == 'ar' else self.name_en

    def __repr__(self):
        return f'<Admin {self.username} ({self.role})>'
