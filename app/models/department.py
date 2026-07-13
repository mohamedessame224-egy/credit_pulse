"""
Credit Pulse V2 - Department model.

Departments are never hard-deleted (note 3): they are toggled
is_active so historical responses keep a valid foreign key and
historical reports stay accurate.
"""
from datetime import datetime, timezone
from app.extensions import db


class Department(db.Model):
    __tablename__ = 'departments'

    id = db.Column(db.Integer, primary_key=True)
    name_ar = db.Column(db.String(200), nullable=False)
    name_en = db.Column(db.String(200), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    # Phase 3: needed to compute a real Participation Rate (responses /
    # eligible headcount). Nullable - if not set for a department,
    # analytics shows "N/A" for its participation rate rather than a
    # misleading number.
    employee_count = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    responses = db.relationship('SurveyResponse', backref='department', lazy=True)

    def name(self, lang='ar'):
        return self.name_ar if lang == 'ar' else self.name_en

    def __repr__(self):
        return f'<Department {self.name_en}>'
