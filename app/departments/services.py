"""
Credit Pulse V2 - Department services.

No hard delete (note 3): deactivate() flips is_active=False so the
department disappears from the employee dropdown but stays a valid FK
for every historical response.
"""
from app.extensions import db
from app.models import Department, AuditAction
from app.auth.services import log_action


def create_department(name_ar, name_en, employee_count=None):
    dept = Department(name_ar=name_ar.strip(), name_en=name_en.strip(), employee_count=employee_count)
    db.session.add(dept)
    db.session.commit()
    log_action(AuditAction.CREATE, 'Department', entity_id=dept.id,
               details=f'{name_ar} / {name_en}')
    return dept


def update_department(dept, name_ar, name_en, employee_count=None):
    dept.name_ar = name_ar.strip()
    dept.name_en = name_en.strip()
    dept.employee_count = employee_count
    db.session.commit()
    log_action(AuditAction.UPDATE, 'Department', entity_id=dept.id,
               details=f'{name_ar} / {name_en}')
    return dept


def set_active(dept, active: bool):
    dept.is_active = active
    db.session.commit()
    log_action(AuditAction.ACTIVATE if active else AuditAction.DEACTIVATE,
               'Department', entity_id=dept.id, details=dept.name_en)
    return dept


def list_active_departments():
    """Used by the employee portal dropdown - only ever active departments."""
    return Department.query.filter_by(is_active=True).order_by(Department.name_en).all()


def list_all_departments():
    """Used by the admin screen - active and inactive both shown."""
    return Department.query.order_by(Department.is_active.desc(), Department.name_en).all()
