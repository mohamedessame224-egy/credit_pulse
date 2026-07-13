"""
Credit Pulse V2 - Survey Builder services.

THE RULE (explicitly flagged going into Phase 2, non-negotiable):
    A survey that is not DRAFT is never edited in place. Full stop.
    The only way to change anything about a PUBLISHED/CLOSED survey -
    its questions, sections, title, department targeting - is
    `create_new_version()`, which clones it into a fresh DRAFT
    (version + 1) and leaves the original completely untouched so every
    historical response still points at the exact question set that was
    live when it was submitted.

Every mutating function below that touches a non-DRAFT survey raises
SurveyNotEditableError rather than silently no-op'ing, so a route that
forgets to check status fails loudly instead of corrupting data.
"""
from datetime import datetime, timezone

from app.extensions import db
from app.models import (
    Survey, Section, SurveyQuestion, Department,
    SurveyStatus, AuditAction,
)
from app.auth.services import log_action


class SurveyNotEditableError(Exception):
    """Raised when code tries to directly mutate a non-DRAFT survey."""
    pass


def _require_draft(survey):
    if survey.status != SurveyStatus.DRAFT:
        raise SurveyNotEditableError(
            f'Survey #{survey.id} is {survey.status}, not DRAFT - it cannot be edited '
            f'directly. Use create_new_version() to clone it into an editable draft.'
        )


# ---------------------------------------------------------------- CRUD ----

def create_survey(title_ar, title_en, description_ar, description_en,
                   estimated_minutes, is_anonymous_allowed, department_ids, created_by=None):
    survey = Survey(
        title_ar=title_ar.strip(), title_en=title_en.strip(),
        description_ar=(description_ar or '').strip(),
        description_en=(description_en or '').strip(),
        estimated_minutes=estimated_minutes or 10,
        is_anonymous_allowed=bool(is_anonymous_allowed),
        status=SurveyStatus.DRAFT,
        version=1,
        created_by=created_by,
    )
    if department_ids:
        survey.target_departments = Department.query.filter(Department.id.in_(department_ids)).all()
    db.session.add(survey)
    db.session.commit()
    log_action(AuditAction.CREATE, 'Survey', entity_id=survey.id, details=title_en[:80])
    return survey


def update_survey_details(survey, title_ar, title_en, description_ar, description_en,
                           estimated_minutes, is_anonymous_allowed, department_ids):
    _require_draft(survey)
    survey.title_ar = title_ar.strip()
    survey.title_en = title_en.strip()
    survey.description_ar = (description_ar or '').strip()
    survey.description_en = (description_en or '').strip()
    survey.estimated_minutes = estimated_minutes or 10
    survey.is_anonymous_allowed = bool(is_anonymous_allowed)
    survey.target_departments = (
        Department.query.filter(Department.id.in_(department_ids)).all() if department_ids else []
    )
    db.session.commit()
    log_action(AuditAction.UPDATE, 'Survey', entity_id=survey.id, details=title_en[:80])
    return survey


# ------------------------------------------------------- sections/questions ----

def add_section(survey, title_ar, title_en):
    _require_draft(survey)
    max_order = db.session.query(db.func.max(Section.order_num)).filter_by(survey_id=survey.id).scalar() or 0
    section = Section(survey_id=survey.id, title_ar=title_ar.strip(), title_en=title_en.strip(),
                       order_num=max_order + 1)
    db.session.add(section)
    db.session.commit()
    log_action(AuditAction.CREATE, 'Section', entity_id=section.id, details=f'survey={survey.id} {title_en[:60]}')
    return section


def attach_question(survey, question, section, is_required=None):
    """Create a SurveyQuestion linking `question` (bank) into `survey`
    inside `section`. Raises if already attached (unique constraint)."""
    _require_draft(survey)
    existing = SurveyQuestion.query.filter_by(survey_id=survey.id, question_id=question.id).first()
    if existing:
        return existing  # idempotent - attaching twice is a no-op, not an error
    max_order = db.session.query(db.func.max(SurveyQuestion.display_order)).filter_by(
        survey_id=survey.id).scalar() or 0
    sq = SurveyQuestion(
        survey_id=survey.id, question_id=question.id, section_id=section.id,
        display_order=max_order + 1,
        is_required=question.is_required if is_required is None else bool(is_required),
    )
    db.session.add(sq)
    db.session.commit()
    log_action(AuditAction.UPDATE, 'Survey', entity_id=survey.id,
               details=f'attached question #{question.id} to section #{section.id}')
    return sq


def detach_question(survey, survey_question):
    _require_draft(survey)
    if survey_question.survey_id != survey.id:
        raise ValueError('That question link does not belong to this survey.')
    db.session.delete(survey_question)
    db.session.commit()
    log_action(AuditAction.UPDATE, 'Survey', entity_id=survey.id,
               details=f'detached survey_question #{survey_question.id}')


# ------------------------------------------------------------ lifecycle ----

def publish_survey(survey):
    if survey.status != SurveyStatus.DRAFT:
        raise SurveyNotEditableError(f'Only a DRAFT survey can be published (current: {survey.status}).')
    if not survey.survey_questions:
        raise ValueError('Cannot publish a survey with no questions attached.')
    other_live = Survey.query.filter(
        Survey.status == SurveyStatus.PUBLISHED, Survey.id != survey.id).first()
    if other_live:
        raise ValueError(
            f'Survey "{other_live.title_en}" is already published. Close it first - '
            f'only one survey can be published at a time.'
        )
    survey.status = SurveyStatus.PUBLISHED
    survey.published_at = datetime.now(timezone.utc)
    db.session.commit()
    log_action(AuditAction.PUBLISH, 'Survey', entity_id=survey.id, details=survey.title_en[:80])
    return survey


def close_survey(survey):
    if survey.status != SurveyStatus.PUBLISHED:
        raise ValueError(f'Only a PUBLISHED survey can be closed (current: {survey.status}).')
    survey.status = SurveyStatus.CLOSED
    survey.closed_at = datetime.now(timezone.utc)
    db.session.commit()
    log_action(AuditAction.CLOSE, 'Survey', entity_id=survey.id, details=survey.title_en[:80])
    return survey


def archive_survey(survey):
    if survey.status not in (SurveyStatus.CLOSED, SurveyStatus.DRAFT):
        raise ValueError(f'A PUBLISHED survey must be closed before it can be archived (current: {survey.status}).')
    survey.status = SurveyStatus.ARCHIVED
    db.session.commit()
    log_action(AuditAction.ARCHIVE, 'Survey', entity_id=survey.id, details=survey.title_en[:80])
    return survey


def create_new_version(survey):
    """THE clone-not-mutate function. Deep-copies title/description/
    settings/sections/target_departments/survey_questions into a brand
    new DRAFT Survey row at version+1. The underlying bank Question rows
    are NOT duplicated - the new SurveyQuestion rows point at the exact
    same question_id, which is what keeps historical/trend comparison
    across versions correct."""
    if survey.status not in (SurveyStatus.PUBLISHED, SurveyStatus.CLOSED):
        raise ValueError(f'Only a PUBLISHED or CLOSED survey can be versioned (current: {survey.status}).')

    clone = Survey(
        title_ar=survey.title_ar, title_en=survey.title_en,
        description_ar=survey.description_ar, description_en=survey.description_en,
        estimated_minutes=survey.estimated_minutes,
        is_anonymous_allowed=survey.is_anonymous_allowed,
        status=SurveyStatus.DRAFT,
        version=survey.version + 1,
        parent_survey_id=survey.id,
        created_by=survey.created_by,
    )
    clone.target_departments = list(survey.target_departments)
    db.session.add(clone)
    db.session.flush()  # need clone.id for FKs below

    section_id_map = {}
    for section in survey.sections:
        new_section = Section(
            survey_id=clone.id, title_ar=section.title_ar, title_en=section.title_en,
            order_num=section.order_num,
        )
        db.session.add(new_section)
        db.session.flush()
        section_id_map[section.id] = new_section.id

    for sq in survey.survey_questions:
        db.session.add(SurveyQuestion(
            survey_id=clone.id,
            question_id=sq.question_id,  # SAME bank question - not duplicated
            section_id=section_id_map.get(sq.section_id) if sq.section_id else None,
            display_order=sq.display_order,
            weight=sq.weight,
            is_required=sq.is_required,
        ))

    db.session.commit()
    log_action(AuditAction.CREATE, 'Survey', entity_id=clone.id,
               details=f'new version {clone.version} cloned from survey #{survey.id}')
    return clone


# ------------------------------------------------------------- queries ----

def get_current_published_survey():
    return Survey.query.filter_by(status=SurveyStatus.PUBLISHED).first()


def list_all_surveys():
    return Survey.query.order_by(Survey.created_at.desc()).all()


def get_survey_sections_with_questions(survey):
    """Returns [(Section, [SurveyQuestion, ...]), ...] ordered for
    rendering, skipping sections that ended up with zero active
    questions (e.g. all their bank questions were later deactivated).

    Used by the EMPLOYEE-facing survey and the analytics dashboard,
    where an empty section genuinely has nothing to show. Do NOT use
    this for the admin builder page - see
    get_all_survey_sections_with_questions() below for why."""
    result = []
    for section in survey.sections:
        sqs = [sq for sq in section.survey_questions if sq.question.is_active]
        sqs.sort(key=lambda x: x.display_order)
        if sqs:
            result.append((section, sqs))
    return result


def get_all_survey_sections_with_questions(survey):
    """Same shape as get_survey_sections_with_questions(), but keeps
    EVERY section, including ones with zero questions attached yet.

    This is the one the admin Survey Builder page must use: a section
    with zero questions is exactly the state right after "Add Section"
    - hiding it would remove the only place the "Add questions" button
    lives, making a freshly created section permanently impossible to
    fill (this was a real bug: sections silently disappeared from the
    builder until they already had a question, which they could never
    get their first question because of that)."""
    result = []
    for section in sorted(survey.sections, key=lambda s: s.order_num):
        sqs = [sq for sq in section.survey_questions if sq.question and sq.question.is_active]
        sqs.sort(key=lambda x: x.display_order)
        result.append((section, sqs))
    return result
