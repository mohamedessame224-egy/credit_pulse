"""
Credit Pulse V2 - SurveyResponse & Answer models.
"""
from datetime import datetime, timezone
from app.extensions import db
from app.models.question import QuestionType


class SurveyResponse(db.Model):
    __tablename__ = 'survey_responses'

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey('surveys.id'), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=True)
    employee_name = db.Column(db.String(150), nullable=True)
    employee_id = db.Column(db.String(50), nullable=True)
    is_anonymous = db.Column(db.Boolean, default=False)
    submitted_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    ip_address = db.Column(db.String(50), nullable=True)

    answers = db.relationship(
        'Answer', backref='response', lazy=True, cascade='all, delete-orphan')

    @property
    def satisfaction_score(self):
        vals = []
        for a in self.answers:
            if a.question and a.question.question_type == QuestionType.RATING:
                try:
                    vals.append(float(a.answer_value))
                except (TypeError, ValueError):
                    pass
        return round(sum(vals) / len(vals), 2) if vals else None


class Answer(db.Model):
    __tablename__ = 'answers'

    id = db.Column(db.Integer, primary_key=True)
    response_id = db.Column(db.Integer, db.ForeignKey('survey_responses.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    answer_value = db.Column(db.Text, nullable=True)       # rating/text/numeric/yes_no/single_choice
    answer_values = db.Column(db.JSON, nullable=True)      # multiple_choice -> list[str]
