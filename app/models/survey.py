"""
Credit Pulse V2 - Survey & Section models.

Versioning: a Survey has a `version` integer and `parent_survey_id`.
IMPORTANT (per Phase-1 review): these fields alone are schema only, not
behavior. The actual rule - "a PUBLISHED survey's questions are never
mutated in place; editing one clones it into version+1 instead" - has NO
enforcement logic anywhere yet, because there is no Survey Builder UI in
Phase 1 to even trigger an edit. This is explicitly Phase 2's
responsibility: `SurveyService.create_new_version()` must be the ONLY
path that changes a published survey's question set, and it must clone
rather than mutate. Flagging this here so it isn't forgotten once
Phase 2 starts.
"""
from datetime import datetime, timezone
from app.extensions import db


class SurveyStatus:
    DRAFT = 'DRAFT'
    PUBLISHED = 'PUBLISHED'
    CLOSED = 'CLOSED'
    ARCHIVED = 'ARCHIVED'

    ALL = (DRAFT, PUBLISHED, CLOSED, ARCHIVED)


# Many-to-many: which departments a survey targets.
survey_departments = db.Table(
    'survey_departments',
    db.Column('survey_id', db.Integer, db.ForeignKey('surveys.id'), primary_key=True),
    db.Column('department_id', db.Integer, db.ForeignKey('departments.id'), primary_key=True),
)


class Survey(db.Model):
    __tablename__ = 'surveys'

    id = db.Column(db.Integer, primary_key=True)
    title_ar = db.Column(db.String(200), nullable=False)
    title_en = db.Column(db.String(200), nullable=False)
    description_ar = db.Column(db.Text)
    description_en = db.Column(db.Text)

    status = db.Column(db.String(20), nullable=False, default=SurveyStatus.DRAFT)
    is_anonymous_allowed = db.Column(db.Boolean, default=True)
    estimated_minutes = db.Column(db.Integer, default=10)

    # Versioning (note 4)
    version = db.Column(db.Integer, default=1, nullable=False)
    parent_survey_id = db.Column(db.Integer, db.ForeignKey('surveys.id'), nullable=True)

    created_by = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    published_at = db.Column(db.DateTime, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)

    sections = db.relationship(
        'Section', backref='survey', lazy=True,
        cascade='all, delete-orphan', order_by='Section.order_num')
    responses = db.relationship('SurveyResponse', backref='survey', lazy=True)
    target_departments = db.relationship(
        'Department', secondary=survey_departments, lazy='subquery',
        backref=db.backref('targeted_surveys', lazy=True))
    survey_questions = db.relationship(
        'SurveyQuestion', backref='survey', lazy=True,
        cascade='all, delete-orphan', order_by='SurveyQuestion.display_order')

    def title(self, lang='ar'):
        return self.title_ar if lang == 'ar' else self.title_en

    @property
    def is_active(self):
        """Computed, not stored - welcome.html checks survey.is_active to
        decide whether to show the 'start survey' button. Kept as a
        property (not a duplicate column) so it can never drift out of
        sync with `status`."""
        return self.status == SurveyStatus.PUBLISHED

    def is_open_for(self, department_id):
        """Employee portal eligibility check: published + (no target list = all depts, or dept is targeted)."""
        if self.status != SurveyStatus.PUBLISHED:
            return False
        if not self.target_departments:
            return True
        return any(d.id == department_id for d in self.target_departments)

    def __repr__(self):
        return f'<Survey {self.title_en} v{self.version} [{self.status}]>'


class Section(db.Model):
    __tablename__ = 'sections'

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey('surveys.id'), nullable=False)
    title_ar = db.Column(db.String(200), nullable=False)
    title_en = db.Column(db.String(200), nullable=False)
    order_num = db.Column(db.Integer, default=0)

    # A section groups SurveyQuestion rows (i.e. "question X, in THIS
    # survey, sits in THIS section") - it no longer owns Question rows
    # directly, since the same bank Question can now sit in different
    # sections across different surveys.
    survey_questions = db.relationship(
        'SurveyQuestion', backref='section', lazy=True,
        order_by='SurveyQuestion.display_order')

    def title(self, lang='ar'):
        return self.title_ar if lang == 'ar' else self.title_en
