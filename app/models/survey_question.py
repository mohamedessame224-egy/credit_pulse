"""
Credit Pulse V2 - SurveyQuestion: the association between a bank Question
and a Survey that uses it.

This is the fix for the Phase-1 review point: a Question lives in the
bank independently; THIS table is what says "survey X uses question Y,
in section Z, at position N, required or not for X specifically". The
same question_id can appear in many rows here (once per survey it's used
in), which is exactly what makes:
  - reusing a question across multiple surveys, and
  - historical/trend comparison of "the same question" over time
both work correctly without duplicating Question rows.

Phase 1 only defines this table's schema (per the review request, so the
Question model doesn't have to change again in Phase 2). It is not
populated yet - Phase 2's Survey Builder is what will create rows here
when an admin assembles a survey from the bank.
"""
from app.extensions import db


class SurveyQuestion(db.Model):
    __tablename__ = 'survey_questions'
    __table_args__ = (
        db.UniqueConstraint('survey_id', 'question_id', name='uq_survey_question'),
    )

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey('surveys.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    section_id = db.Column(db.Integer, db.ForeignKey('sections.id'), nullable=True)

    display_order = db.Column(db.Integer, default=0)
    weight = db.Column(db.Float, nullable=True)  # reserved for Phase 3 weighted scoring, unused for now
    # Per-survey override of Question.is_required. Copied from the bank
    # question's default at attach-time; editable afterwards without
    # affecting the same question's use in other surveys.
    is_required = db.Column(db.Boolean, default=True)

    def __repr__(self):
        return f'<SurveyQuestion survey={self.survey_id} question={self.question_id}>'
