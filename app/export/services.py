"""
Credit Pulse V2 - Export orchestration.

This is the only file that touches ExportJob rows or the filesystem.
It calls excel_builder.py / pdf_builder.py / csv_builder.py (which all
pull their numbers from app.analytics.context / app.analytics.kpi) and
never computes anything itself.
"""
import os
import zipfile
from datetime import datetime, timezone

from app.extensions import db
from app.models import ExportJob, ExportJobStatus, AuditAction
from app.auth.services import log_action
from app.export.excel_builder import build_workbook
from app.export.pdf_builder import build_pdf
from app.export.csv_builder import write_csv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _exports_dir():
    path = os.path.join(BASE_DIR, 'instance', 'exports')
    os.makedirs(path, exist_ok=True)
    return path


def _timestamped_filename(survey, extension):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    return f'credit_pulse_survey{survey.id}_v{survey.version}_{stamp}.{extension}'


def _run_job(survey, export_type, requested_by, build_fn):
    """Shared create-job / run / mark-done-or-failed wrapper so Excel,
    PDF, CSV, and ZIP don't each re-implement the same try/except."""
    job = ExportJob(survey_id=survey.id, requested_by=(requested_by.id if requested_by else None),
                     export_type=export_type, status=ExportJobStatus.RUNNING)
    db.session.add(job)
    db.session.commit()
    try:
        path = build_fn()
        job.status = ExportJobStatus.DONE
        job.file_path = path
        job.completed_at = datetime.now(timezone.utc)
        db.session.commit()
        log_action(AuditAction.EXPORT, 'Survey', entity_id=survey.id,
                   details=f'{export_type} export: {os.path.basename(path)}')
        return job
    except Exception as exc:
        job.status = ExportJobStatus.FAILED
        job.error_message = str(exc)
        db.session.commit()
        raise


def generate_excel(survey, lang='ar', requested_by=None):
    def _build():
        filename = _timestamped_filename(survey, 'xlsx')
        path = os.path.join(_exports_dir(), filename)
        build_workbook(survey, lang=lang).save(path)
        return path
    return _run_job(survey, 'EXCEL', requested_by, _build)


def generate_pdf(survey, lang='ar', requested_by=None):
    """PDF is always generated in English regardless of the site's
    current language, by explicit decision: reportlab has no bundled
    Arabic font (see app/export/pdf_builder.py and
    app/export/fonts/README.md), so an Arabic PDF renders as unreadable
    glyphs until a real font file is added. English output is fully
    readable today with zero extra setup. Excel/CSV are unaffected -
    they follow the site's actual language."""
    def _build():
        filename = _timestamped_filename(survey, 'pdf')
        path = os.path.join(_exports_dir(), filename)
        build_pdf(survey, path, lang='en')
        return path
    return _run_job(survey, 'PDF', requested_by, _build)


def generate_csv(survey, lang='ar', requested_by=None):
    def _build():
        filename = _timestamped_filename(survey, 'csv')
        path = os.path.join(_exports_dir(), filename)
        write_csv(survey, path, lang=lang)
        return path
    return _run_job(survey, 'CSV', requested_by, _build)


def generate_bundle(survey, lang='ar', requested_by=None):
    """'Export All' - Excel + PDF + CSV together in one zip. Builds all
    three into a temp-named set of files, zips them, then removes the
    loose copies so only the zip (and the individually-generated files
    from any separate Excel/PDF/CSV clicks) remain in instance/exports."""
    def _build():
        stamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
        base_name = f'credit_pulse_survey{survey.id}_v{survey.version}_{stamp}'
        exports_dir = _exports_dir()

        excel_path = os.path.join(exports_dir, f'{base_name}.xlsx')
        pdf_path = os.path.join(exports_dir, f'{base_name}.pdf')
        csv_path = os.path.join(exports_dir, f'{base_name}.csv')

        build_workbook(survey, lang=lang).save(excel_path)
        build_pdf(survey, pdf_path, lang='en')  # always English - see generate_pdf() docstring
        write_csv(survey, csv_path, lang=lang)

        zip_path = os.path.join(exports_dir, f'{base_name}.zip')
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(excel_path, arcname=f'{base_name}.xlsx')
            zf.write(pdf_path, arcname=f'{base_name}.pdf')
            zf.write(csv_path, arcname=f'{base_name}.csv')

        for loose_file in (excel_path, pdf_path, csv_path):
            os.remove(loose_file)

        return zip_path
    return _run_job(survey, 'ZIP', requested_by, _build)


def list_export_jobs(survey_id=None, limit=50):
    query = ExportJob.query
    if survey_id is not None:
        query = query.filter_by(survey_id=survey_id)
    return query.order_by(ExportJob.created_at.desc()).limit(limit).all()
