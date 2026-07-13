"""
Credit Pulse V2 - AI Center orchestration.

Per Phase 5 kickoff rules #1/#2: this file never computes a KPI and
never reads raw Answer/Response rows - every number/comment it sends to
the model comes from app.analytics.context.build_export_context() or
app.analytics.kpi.compare_surveys(), exactly like excel_builder.py and
pdf_builder.py in Phase 4. If the AI needs a number that isn't in the
context, the fix is adding it to the Analytics Layer, not querying here.

Every function records a full AIAnalysis/AIChatHistory audit row
(user, duration, model, tokens, status, error) - see app/models/ai.py.
"""
from datetime import datetime, timezone

from app.extensions import db
from app.models import AIAnalysis, AIResult, AIChatHistory, AIAnalysisType, AIAnalysisStatus
from app.analytics.context import build_export_context
from app.analytics.kpi import compare_surveys
from app.ai import gemini_service as ai_service
from app.ai.gemini_service import AIServiceError
from app.ai.prompts import get_active_prompt, CHAT_SYSTEM_PROMPT


class AnalysisError(Exception):
    pass


def _context_summary_block(context):
    """Turns the analytics context into a compact, model-friendly text
    block. Deliberately NOT raw JSON - a short readable digest keeps
    token usage down and is what the prompt authors are writing
    against. Every number here is a straight read from `context`."""
    summary = context['executive_summary']
    lines = [
        f"Survey: {context['survey']['title_en']} (v{context['survey']['version']}, {context['survey']['status']})",
        f"Total responses: {summary['total_responses']}",
        f"Overall score: {summary['overall_score_5']}/5" if summary['overall_score_5'] is not None else 'Overall score: N/A',
        f"Participation rate: {summary['overall_participation']}%" if summary['overall_participation'] is not None else 'Participation rate: N/A',
        '',
        'Departments:',
    ]
    for d in context['departments']:
        base = f"- {d['department_name_en']}: {d['response_count']} responses, score {d['avg_score_5']}/5"
        if d['participation_rate'] is not None:
            base += f", participation {d['participation_rate']}%"
        lines.append(base)
    lines.append('')
    lines.append('Questions:')
    for q in context['questions']:
        if q['question_type'] == 'rating':
            lines.append(f"- [{q['question_type']}] {q['text_en']}: avg {q.get('avg_score_5')}/5")
        elif q['question_type'] in ('single_choice', 'yes_no', 'multiple_choice'):
            dist = ', '.join(f"{d['option']} {d['pct']}%" for d in q.get('distribution', []))
            lines.append(f"- [{q['question_type']}] {q['text_en']}: {dist}")
        elif q['question_type'] == 'numeric':
            lines.append(f"- [numeric] {q['text_en']}: avg {q.get('avg')}")
        elif q['question_type'] == 'text':
            lines.append(f"- [text] {q['text_en']}: {q.get('comment_count', 0)} comments")

    if context['comments']:
        lines.append('')
        lines.append('Sample comments:')
        for c in context['comments']:
            for comment in c['comments'][:10]:  # cap to keep prompts a reasonable size
                lines.append(f"- ({c['text_en']}) {comment}")

    return '\n'.join(lines)


def _comparison_block(comparison):
    lines = [
        f"Survey A: {comparison['survey_a']['title_en']} - overall {comparison['survey_a']['overall_score_5']}/5",
        f"Survey B: {comparison['survey_b']['title_en']} - overall {comparison['survey_b']['overall_score_5']}/5",
        f"Overall change: {comparison['overall_delta']} ({comparison['overall_pct_change']}%)",
        '', 'Per-question change:',
    ]
    for q in comparison['questions']:
        lines.append(f"- {q['text_en']}: {q['score_a']} -> {q['score_b']} ({q['pct_change']}%)")
    return '\n'.join(lines)


def run_analysis(survey, analysis_type, lang='ar', requested_by=None, compare_survey=None):
    if analysis_type not in AIAnalysisType.ALL:
        raise AnalysisError(f'Unknown analysis type: {analysis_type}')

    prompt = get_active_prompt(analysis_type, lang)
    if not prompt:
        raise AnalysisError(f'No active prompt configured for {analysis_type}/{lang}. Seed prompts first.')

    if analysis_type == AIAnalysisType.SURVEY_COMPARISON and not compare_survey:
        raise AnalysisError('Survey comparison requires a second survey.')

    analysis = AIAnalysis(
        survey_id=survey.id,
        compare_survey_id=(compare_survey.id if compare_survey else None),
        prompt_id=prompt.id, analysis_type=analysis_type,
        requested_by=(requested_by.id if requested_by else None),
        requested_by_username=(requested_by.username if requested_by else None),
        status=AIAnalysisStatus.RUNNING,
    )
    db.session.add(analysis)
    db.session.commit()

    try:
        if analysis_type == AIAnalysisType.SURVEY_COMPARISON:
            data_block = _comparison_block(compare_surveys(survey, compare_survey))
        else:
            context = build_export_context(survey, lang=lang)
            data_block = _context_summary_block(context)

        ai_response = ai_service.call(system_prompt=prompt.prompt_text, user_prompt=data_block)

        result = AIResult(analysis_id=analysis.id, result_json={'text': ai_response.text})
        db.session.add(result)

        analysis.status = AIAnalysisStatus.DONE
        analysis.model_used = ai_response.model
        analysis.tokens_used = ai_response.tokens_used
        analysis.duration_ms = ai_response.duration_ms
        analysis.completed_at = datetime.now(timezone.utc)
        db.session.commit()
        return analysis, result

    except AIServiceError as exc:
        analysis.status = AIAnalysisStatus.FAILED
        analysis.error_message = str(exc)
        analysis.completed_at = datetime.now(timezone.utc)
        db.session.commit()
        raise AnalysisError(str(exc)) from exc


def ask_question(question, survey=None, lang='ar', admin=None):
    """'Ask Credit Pulse AI' - free-form Q&A, optionally grounded in one
    survey's analytics context. Every message (both sides) is logged to
    AIChatHistory for the audit trail."""
    db.session.add(AIChatHistory(
        admin_id=(admin.id if admin else None), survey_id=(survey.id if survey else None),
        role='user', message=question,
    ))
    db.session.commit()

    context_block = _context_summary_block(build_export_context(survey, lang=lang)) if survey else ''
    system_prompt = CHAT_SYSTEM_PROMPT.get(lang, CHAT_SYSTEM_PROMPT['en'])
    user_prompt = f'{context_block}\n\nQuestion: {question}' if context_block else question

    try:
        response = ai_service.call(system_prompt=system_prompt, user_prompt=user_prompt)
        db.session.add(AIChatHistory(
            admin_id=(admin.id if admin else None), survey_id=(survey.id if survey else None),
            role='assistant', message=response.text,
            model_used=response.model, tokens_used=response.tokens_used, duration_ms=response.duration_ms,
        ))
        db.session.commit()
        return response.text
    except AIServiceError as exc:
        db.session.add(AIChatHistory(
            admin_id=(admin.id if admin else None), survey_id=(survey.id if survey else None),
            role='assistant', message='', error_message=str(exc),
        ))
        db.session.commit()
        raise AnalysisError(str(exc)) from exc


def list_analysis_history(survey_id=None, limit=50):
    query = AIAnalysis.query
    if survey_id is not None:
        query = query.filter_by(survey_id=survey_id)
    return query.order_by(AIAnalysis.created_at.desc()).limit(limit).all()


def list_chat_history(survey_id=None, limit=50):
    query = AIChatHistory.query
    if survey_id is not None:
        query = query.filter_by(survey_id=survey_id)
    return query.order_by(AIChatHistory.created_at.asc()).limit(limit).all()
