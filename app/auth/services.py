"""
Credit Pulse V2 - Auth services: login attempts + audit logging helpers.
"""
from datetime import datetime, timezone
from flask import request
from app.extensions import db
from app.models import Admin, AuditLog, AuditAction


def log_action(action, entity_type, entity_id=None, details=None, admin=None):
    """Write one audit_logs row. Never raises - audit logging must never
    break the main request."""
    from flask_login import current_user
    try:
        actor = admin
        if actor is None and current_user and getattr(current_user, 'is_authenticated', False):
            actor = current_user
        entry = AuditLog(
            admin_id=actor.id if actor else None,
            admin_username=actor.username if actor else None,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            ip_address=request.remote_addr if request else None,
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()


def authenticate(username, password):
    """Returns the Admin on success, None otherwise. Inactive admins
    cannot log in even with the correct password."""
    admin = Admin.query.filter_by(username=username).first()
    if not admin or not admin.is_active or not admin.check_password(password):
        log_action(AuditAction.LOGIN_FAILED, 'Admin', entity_id=admin.id if admin else None,
                   details=f'username={username}', admin=admin if (admin and admin.is_active) else None)
        return None
    admin.last_login_at = datetime.now(timezone.utc)
    db.session.commit()
    log_action(AuditAction.LOGIN, 'Admin', entity_id=admin.id, details=f'username={username}', admin=admin)
    return admin
