"""
Credit Pulse V2 - Auth blueprint: login, logout, change password.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required, current_user

from app.extensions import db
from app.auth.services import authenticate, log_action
from app.models import AuditAction
from utils.translations import get_lang, t, get_all_translations

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/admin/login', methods=['GET', 'POST'])
def login():
    lang = get_lang()
    tr = get_all_translations()

    if current_user.is_authenticated:
        return redirect(url_for('admin.dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        admin = authenticate(username, password)
        if admin:
            login_user(admin)
            session['admin_name_ar'] = admin.name_ar
            session['admin_name_en'] = admin.name_en
            return redirect(url_for('admin.dashboard'))
        flash(t('admin_login_error'), 'error')

    return render_template('admin/login.html', lang=lang, tr=tr, t=t)


@auth_bp.route('/admin/logout')
@login_required
def logout():
    log_action(AuditAction.LOGIN, 'Admin', entity_id=current_user.id, details='logout')
    logout_user()
    session.clear()
    return redirect(url_for('auth.login'))


@auth_bp.route('/admin/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    lang = get_lang()
    tr = get_all_translations()

    if request.method == 'POST':
        current_pw = request.form.get('current_password', '')
        new_pw = request.form.get('new_password', '')
        confirm_pw = request.form.get('confirm_password', '')

        if not current_user.check_password(current_pw):
            flash(t('admin_login_error'), 'error')
        elif len(new_pw) < 8:
            flash('كلمة المرور يجب ألا تقل عن 8 أحرف' if lang == 'ar'
                  else 'Password must be at least 8 characters', 'error')
        elif new_pw != confirm_pw:
            flash('كلمتا المرور غير متطابقتين' if lang == 'ar'
                  else 'Passwords do not match', 'error')
        else:
            current_user.set_password(new_pw)
            db.session.commit()
            log_action(AuditAction.PASSWORD_CHANGE, 'Admin', entity_id=current_user.id)
            flash('تم تغيير كلمة المرور بنجاح' if lang == 'ar'
                  else 'Password changed successfully', 'success')
            return redirect(url_for('admin.dashboard'))

    return render_template('admin/change_password.html', lang=lang, tr=tr, t=t)
