"""
Credit Pulse V2 - Question model + DB-driven translations.

REVISED after Phase-1 review: a Question is now a fully independent bank
entry with NO foreign key to any survey/section. The link between a
Question and a specific Survey (which section it sits in there, what
order, whether it's required for THAT survey) lives in the separate
`SurveyQuestion` association model (see survey_question.py). This is
what makes "pick from the bank into multiple surveys" and "compare the
same question across surveys over time" actually possible - the old
design (question.section_id, nullable=False) tied every question to
exactly one survey and made reuse impossible without duplicating rows.

Design decisions:
1. Multi-language lives in the database (QuestionTranslation rows),
   not hardcoded in code, so admins can manage wording from the UI.
2. Questions are never hard-deleted (note 3) - `is_active=False` instead,
   so historical responses/answers always resolve to a real question and
   historical reports never break.
3. `is_required` here is the BANK-LEVEL DEFAULT. When Phase 2's Survey
   Builder attaches a question to a survey, it copies this default into
   SurveyQuestion.is_required, which can then be overridden per-survey
   without touching the shared bank question.
"""
from datetime import datetime, timezone
from app.extensions import db


class QuestionType:
    RATING = 'rating'
    SINGLE_CHOICE = 'single_choice'
    MULTIPLE_CHOICE = 'multiple_choice'
    YES_NO = 'yes_no'
    NUMERIC = 'numeric'
    TEXT = 'text'

    ALL = (RATING, SINGLE_CHOICE, MULTIPLE_CHOICE, YES_NO, NUMERIC, TEXT)
    CHOICE_TYPES = (SINGLE_CHOICE, MULTIPLE_CHOICE)


class Question(db.Model):
    __tablename__ = 'questions'

    id = db.Column(db.Integer, primary_key=True)
    question_type = db.Column(db.String(30), nullable=False)
    category = db.Column(db.String(100), nullable=True)  # optional free-text tag, e.g. "Management", "Environment"
    is_required = db.Column(db.Boolean, default=True)     # bank-level default, see docstring
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    translations = db.relationship(
        'QuestionTranslation', backref='question', lazy='joined',
        cascade='all, delete-orphan')
    answers = db.relationship('Answer', backref='question', lazy=True)
    survey_links = db.relationship(
        'SurveyQuestion', backref='question', lazy=True,
        cascade='all, delete-orphan')

    def translation(self, lang='ar'):
        for t in self.translations:
            if t.language == lang:
                return t
        return self.translations[0] if self.translations else None

    def text(self, lang='ar'):
        t = self.translation(lang)
        return t.question_text if t else ''

    def options(self, lang='ar'):
        t = self.translation(lang)
        return (t.options_json or []) if t else []

    def __repr__(self):
        return f'<Question #{self.id} {self.question_type}>'


class QuestionTranslation(db.Model):
    __tablename__ = 'question_translations'
    __table_args__ = (
        db.UniqueConstraint('question_id', 'language', name='uq_question_language'),
    )

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    language = db.Column(db.String(5), nullable=False)  # 'ar' / 'en'
    question_text = db.Column(db.Text, nullable=False)
    options_json = db.Column(db.JSON, nullable=True)  # list[str], only for choice types
