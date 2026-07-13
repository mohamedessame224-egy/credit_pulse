"""
Credit Pulse V2 - Departments admin blueprint.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash

from app.auth.decorators import admin_required
from app.models import Department
from app.departments.services import (
    create_department, update_department, set_active, list_all_departments,
)
from utils.translations import get_lang, t, get_all_translations

departments_bp = Blueprint('departments', __name__, url_prefix='/admin/departments')


@departments_bp.route('/')
@admin_required
def list_departments():
    lang = get_lang()
    tr = get_all_translations()
    departments = list_all_departments()
    return render_template('admin/departments.html', lang=lang, tr=tr, t=t,
                            departments=departments)


@departments_bp.route('/create', methods=['POST'])
@admin_required
def create():
    lang = get_lang()
    name_ar = request.form.get('name_ar', '').strip()
    name_en = request.form.get('name_en', '').strip()
    employee_count = request.form.get('employee_count', type=int)
    if not name_ar or not name_en:
        flash('الاسم بالعربي والإنجليزي مطلوبان' if lang == 'ar'
              else 'Both Arabic and English names are required', 'error')
    else:
        create_department(name_ar, name_en, employee_count)
        flash('تم إضافة الإدارة بنجاح' if lang == 'ar' else 'Department added successfully', 'success')
    return redirect(url_for('departments.list_departments'))


@departments_bp.route('/<int:dept_id>/edit', methods=['POST'])
@admin_required
def edit(dept_id):
    lang = get_lang()
    dept = Department.query.get_or_404(dept_id)
    name_ar = request.form.get('name_ar', '').strip()
    name_en = request.form.get('name_en', '').strip()
    employee_count = request.form.get('employee_count', type=int)
    if not name_ar or not name_en:
        flash('الاسم بالعربي والإنجليزي مطلوبان' if lang == 'ar'
              else 'Both Arabic and English names are required', 'error')
    else:
        update_department(dept, name_ar, name_en, employee_count)
        flash('تم تحديث الإدارة' if lang == 'ar' else 'Department updated', 'success')
    return redirect(url_for('departments.list_departments'))


@departments_bp.route('/<int:dept_id>/toggle', methods=['POST'])
@admin_required
def toggle(dept_id):
    lang = get_lang()
    dept = Department.query.get_or_404(dept_id)
    set_active(dept, not dept.is_active)
    if dept.is_active:
        flash('تم تفعيل الإدارة' if lang == 'ar' else 'Department reactivated', 'success')
    else:
        flash('تم تعطيل الإدارة' if lang == 'ar' else 'Department deactivated', 'success')
    return redirect(url_for('departments.list_departments'))
