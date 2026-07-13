"""
Credit Pulse V2 - Admin user management (Super Admin only).
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user

from app.extensions import db
from app.auth.decorators import super_admin_required
from app.auth.services import log_action
from app.models import Admin, AdminRole, AuditAction
from utils.translations import get_lang, t, get_all_translations

admin_users_bp = Blueprint('admin_users', __name__, url_prefix='/admin/users')


@admin_users_bp.route('/')
@super_admin_required
def list_admins():
    lang = get_lang()
    tr = get_all_translations()
    admins = Admin.query.order_by(Admin.created_at).all()
    return render_template('admin/admin_users.html', lang=lang, tr=tr, t=t,
                            admins=admins, roles=AdminRole.ALL)


@admin_users_bp.route('/create', methods=['POST'])
@super_admin_required
def create():
    lang = get_lang()
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    name_ar = request.form.get('name_ar', '').strip() or username
    name_en = request.form.get('name_en', '').strip() or username
    role = request.form.get('role', AdminRole.ADMIN)

    if not username or len(password) < 8:
        flash('اسم المستخدم مطلوب وكلمة المرور 8 أحرف على الأقل' if lang == 'ar'
              else 'Username is required and password must be at least 8 characters', 'error')
    elif Admin.query.filter_by(username=username).first():
        flash('اسم المستخدم موجود بالفعل' if lang == 'ar' else 'Username already exists', 'error')
    elif role not in AdminRole.ALL:
        flash('دور غير صالح' if lang == 'ar' else 'Invalid role', 'error')
    else:
        admin = Admin(username=username, name_ar=name_ar, name_en=name_en, role=role)
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        log_action(AuditAction.CREATE, 'Admin', entity_id=admin.id, details=f'username={username} role={role}')
        flash('تم إنشاء المستخدم بنجاح' if lang == 'ar' else 'Admin user created successfully', 'success')
    return redirect(url_for('admin_users.list_admins'))


@admin_users_bp.route('/<int:admin_id>/toggle', methods=['POST'])
@super_admin_required
def toggle(admin_id):
    lang = get_lang()
    admin = Admin.query.get_or_404(admin_id)
    if admin.id == current_user.id:
        flash('لا يمكنك تعطيل حسابك الخاص' if lang == 'ar' else "You can't deactivate your own account", 'error')
    else:
        admin.is_active = not admin.is_active
        db.session.commit()
        log_action(AuditAction.ACTIVATE if admin.is_active else AuditAction.DEACTIVATE,
                   'Admin', entity_id=admin.id, details=admin.username)
        flash('تم تحديث حالة المستخدم' if lang == 'ar' else 'Admin status updated', 'success')
    return redirect(url_for('admin_users.list_admins'))
