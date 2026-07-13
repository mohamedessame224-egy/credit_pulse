"""
Credit Pulse V2 - Audit log (note 2: required from day one, not Phase 5).

Every sensitive admin action gets recorded here: who did what, to which
entity, when. Critical for a banking-internal tool.
"""
from datetime import datetime, timezone
from app.extensions import db


class AuditAction:
    CREATE = 'CREATE'
    UPDATE = 'UPDATE'
    ACTIVATE = 'ACTIVATE'
    DEACTIVATE = 'DEACTIVATE'
    PUBLISH = 'PUBLISH'
    CLOSE = 'CLOSE'
    ARCHIVE = 'ARCHIVE'
    LOGIN = 'LOGIN'
    LOGIN_FAILED = 'LOGIN_FAILED'
    EXPORT = 'EXPORT'
    PASSWORD_CHANGE = 'PASSWORD_CHANGE'


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)
    admin_username = db.Column(db.String(80), nullable=True)  # kept even if admin is later deactivated
    action = db.Column(db.String(30), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)   # e.g. 'Department', 'Survey', 'Question'
    entity_id = db.Column(db.Integer, nullable=True)
    details = db.Column(db.Text, nullable=True)               # short human-readable description
    ip_address = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    def __repr__(self):
        return f'<AuditLog {self.admin_username} {self.action} {self.entity_type}#{self.entity_id}>'
