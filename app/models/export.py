"""
Credit Pulse V2 - Export Center placeholder model (note 5).

No Excel/PDF generation logic yet (that's a later phase) - this table just
exists so the schema is ready and Phase-1 admin actions can already log
into it conceptually without a future migration.
"""
from datetime import datetime, timezone
from app.extensions import db


class ExportJobStatus:
    PENDING = 'PENDING'
    RUNNING = 'RUNNING'
    DONE = 'DONE'
    FAILED = 'FAILED'


class ExportJob(db.Model):
    __tablename__ = 'export_jobs'

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey('surveys.id'), nullable=True)
    requested_by = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)
    export_type = db.Column(db.String(20), nullable=False)   # 'EXCEL' / 'PDF'
    status = db.Column(db.String(20), default=ExportJobStatus.PENDING, nullable=False)
    file_path = db.Column(db.String(500), nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = db.Column(db.DateTime, nullable=True)
