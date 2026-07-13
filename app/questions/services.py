"""
Credit Pulse V2 - Question Bank services.

REVISED after Phase-1 review: Question is now a genuinely independent
bank entry (no FK to any section/survey), so these functions just do
plain CRUD on Question + QuestionTranslation directly - no more faking a
hidden "bank survey/section" to satisfy a foreign key that shouldn't
have existed. No hard delete (note 3): deactivate() only.

Attaching a bank question to a specific survey (creating SurveyQuestion
rows) is Phase 2's Survey Builder job, not this module's.
"""
from app.extensions import db
from app.models import Question, QuestionTranslation, QuestionType, AuditAction
from app.auth.services import log_action


def create_question(question_type, text_ar, text_en, options_ar=None, options_en=None,
                     is_required=True, category=None):
    question = Question(
        question_type=question_type,
        is_required=is_required,
        category=(category or '').strip() or None,
    )
    db.session.add(question)
    db.session.flush()

    db.session.add(QuestionTranslation(
        question_id=question.id, language='ar', question_text=text_ar,
        options_json=options_ar if question_type in QuestionType.CHOICE_TYPES else None))
    db.session.add(QuestionTranslation(
        question_id=question.id, language='en', question_text=text_en,
        options_json=options_en if question_type in QuestionType.CHOICE_TYPES else None))
    db.session.commit()

    log_action(AuditAction.CREATE, 'Question', entity_id=question.id, details=text_en[:80])
    return question


def update_question(question, question_type, text_ar, text_en, options_ar=None, options_en=None,
                     is_required=True, category=None):
    question.question_type = question_type
    question.is_required = is_required
    question.category = (category or '').strip() or None

    for t in question.translations:
        if t.language == 'ar':
            t.question_text = text_ar
            t.options_json = options_ar if question_type in QuestionType.CHOICE_TYPES else None
        elif t.language == 'en':
            t.question_text = text_en
            t.options_json = options_en if question_type in QuestionType.CHOICE_TYPES else None

    db.session.commit()
    log_action(AuditAction.UPDATE, 'Question', entity_id=question.id, details=text_en[:80])
    return question


def set_active(question, active: bool):
    question.is_active = active
    db.session.commit()
    log_action(AuditAction.ACTIVATE if active else AuditAction.DEACTIVATE,
               'Question', entity_id=question.id)
    return question


def list_bank_questions(include_inactive=True):
    query = Question.query
    if not include_inactive:
        query = query.filter_by(is_active=True)
    return query.order_by(Question.created_at).all()
