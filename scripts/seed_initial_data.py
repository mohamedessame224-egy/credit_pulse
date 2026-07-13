"""
Credit Pulse V2 - Initial DB setup.

Creates all tables (db.create_all - fine for Phase 1; Alembic migrations
via Flask-Migrate take over from Phase 2 onward for schema changes) and
seeds:
  - one SUPER_ADMIN account
  - the department list carried over from the legacy project

Run:
    python scripts/seed_initial_data.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.extensions import db
from app.models import Admin, AdminRole, Department
from app.ai.prompts import seed_default_prompts

DEFAULT_DEPARTMENTS = [
    ('قطاع العقود والضمانات', 'Contract and guarantees'),
    ('قطاع تنفيذ الائتمان', 'Executions'),
    ('تنفيذ القروض المشتركه', 'Syndicated loans'),
    ('المتابعة الائتمانية', 'Follow up'),
    ('مركزية الضمانات', 'Collateral centralization'),
]


def run():
    app = create_app()
    with app.app_context():
        db.create_all()
        print('[OK] Tables created (or already existed).')

        if not Admin.query.filter_by(username='admin').first():
            admin = Admin(
                username='admin',
                name_ar='مدير النظام',
                name_en='System Administrator',
                role=AdminRole.SUPER_ADMIN,
            )
            admin.set_password('CreditPulse2024')
            db.session.add(admin)
            print('[OK] Default super admin created: admin / CreditPulse2024 (change this immediately).')
        else:
            print('[SKIP] Admin "admin" already exists.')

        if Department.query.count() == 0:
            for name_ar, name_en in DEFAULT_DEPARTMENTS:
                db.session.add(Department(name_ar=name_ar, name_en=name_en))
            print(f'[OK] {len(DEFAULT_DEPARTMENTS)} departments created.')
        else:
            print('[SKIP] Departments already exist.')

        db.session.commit()

        prompts_created = seed_default_prompts()
        print(f'[OK] {prompts_created} AI prompts created (or already existed).')

        print('[DONE] Database ready.')


if __name__ == '__main__':
    run()
