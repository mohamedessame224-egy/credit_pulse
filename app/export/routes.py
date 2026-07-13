"""
Credit Pulse V2 - Export Center admin blueprint.
"""
import os
from flask import Blueprint, render_template, redirect, url_for, flash, send_file, abort

from app.auth.decorators import admin_required
from app.models import Survey, ExportJobStatus
from app.surveys.services import list_all_surveys
from app.export.services import generate_excel, generate_pdf, generate_csv, generate_bundle, list_export_jobs
from flask_login import current_user
from utils.translations import get_lang, t, get_all_translations

export_bp = Blueprint('export', __name__, url_prefix='/admin/export')


@export_bp.route('/')
@admin_required
def index():
    lang = get_lang()
    tr = get_all_translations()
    surveys = list_all_surveys()
    recent_jobs = list_export_jobs(limit=15)
    return render_template('admin/export_center.html', lang=lang, tr=tr, t=t,
                            surveys=surveys, recent_jobs=recent_jobs, survey=None)


@export_bp.route('/<int:survey_id>')
@admin_required
def survey_export(survey_id):
    lang = get_lang()
    tr = get_all_translations()
    survey = Survey.query.get_or_404(survey_id)
    surveys = list_all_surveys()
    jobs = list_export_jobs(survey_id=survey_id)
    return render_template('admin/export_center.html', lang=lang, tr=tr, t=t,
                            surveys=surveys, recent_jobs=jobs, survey=survey)


@export_bp.route('/<int:survey_id>/excel', methods=['POST'])
@admin_required
def export_excel(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        generate_excel(survey, lang=lang, requested_by=current_user)
        flash('تم إنشاء ملف Excel بنجاح' if lang == 'ar' else 'Excel file generated successfully', 'success')
    except Exception:
        flash('حدث خطأ أثناء إنشاء ملف Excel' if lang == 'ar' else 'An error occurred generating the Excel file', 'error')
    return redirect(url_for('export.survey_export', survey_id=survey.id))


@export_bp.route('/<int:survey_id>/pdf', methods=['POST'])
@admin_required
def export_pdf(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        generate_pdf(survey, lang=lang, requested_by=current_user)
        flash('تم إنشاء تقرير PDF بنجاح' if lang == 'ar' else 'PDF report generated successfully', 'success')
    except Exception:
        flash('حدث خطأ أثناء إنشاء تقرير PDF' if lang == 'ar' else 'An error occurred generating the PDF report', 'error')
    return redirect(url_for('export.survey_export', survey_id=survey.id))


@export_bp.route('/<int:survey_id>/csv', methods=['POST'])
@admin_required
def export_csv(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        generate_csv(survey, lang=lang, requested_by=current_user)
        flash('تم إنشاء ملف CSV بنجاح' if lang == 'ar' else 'CSV file generated successfully', 'success')
    except Exception:
        flash('حدث خطأ أثناء إنشاء ملف CSV' if lang == 'ar' else 'An error occurred generating the CSV file', 'error')
    return redirect(url_for('export.survey_export', survey_id=survey.id))


@export_bp.route('/<int:survey_id>/all', methods=['POST'])
@admin_required
def export_all(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        generate_bundle(survey, lang=lang, requested_by=current_user)
        flash('تم إنشاء الحزمة الكاملة (Excel + PDF + CSV) بنجاح' if lang == 'ar'
              else 'Full bundle (Excel + PDF + CSV) generated successfully', 'success')
    except Exception:
        flash('حدث خطأ أثناء إنشاء الحزمة' if lang == 'ar' else 'An error occurred generating the bundle', 'error')
    return redirect(url_for('export.survey_export', survey_id=survey.id))


@export_bp.route('/download/<int:job_id>')
@admin_required
def download(job_id):
    from app.models import ExportJob
    job = ExportJob.query.get_or_404(job_id)
    if job.status != ExportJobStatus.DONE or not job.file_path or not os.path.exists(job.file_path):
        abort(404)
    return send_file(job.file_path, as_attachment=True, download_name=os.path.basename(job.file_path))
