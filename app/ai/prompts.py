"""
Credit Pulse V2 - AI prompt management.

Prompt TEXT lives in the database (AIPrompt rows), not hardcoded here -
admins can tune wording without a code deploy. This module only
supplies sensible defaults to seed with, and the lookup used at
analysis time.
"""
from app.models import AIPrompt, AIAnalysisType

DEFAULT_PROMPTS = {
    (AIAnalysisType.EXECUTIVE_SUMMARY, 'ar'):
        'أنت محلل بيانات في بنك. لخّص نتائج استبيان رضا الموظفين التالي في 4-6 جمل تنفيذية '
        'واضحة ومباشرة، تركز على أهم نقاط القوة والضعف. لا تخترع أرقامًا غير موجودة في البيانات المعطاة.',
    (AIAnalysisType.EXECUTIVE_SUMMARY, 'en'):
        'You are a bank data analyst. Summarize the following employee survey results in 4-6 clear, '
        'direct executive sentences focusing on the most important strengths and weaknesses. '
        'Never invent numbers not present in the given data.',

    (AIAnalysisType.SENTIMENT_ANALYSIS, 'ar'):
        'حلل المشاعر العامة (إيجابي/محايد/سلبي) في التعليقات النصية التالية من استبيان موظفين، '
        'واذكر النسبة التقريبية لكل فئة والسبب الرئيسي وراء كل اتجاه.',
    (AIAnalysisType.SENTIMENT_ANALYSIS, 'en'):
        'Analyze the overall sentiment (positive/neutral/negative) in the following employee survey '
        'comments. State an approximate share for each category and the main driver behind each.',

    (AIAnalysisType.COMMENT_ANALYSIS, 'ar'):
        'راجع التعليقات النصية التالية من استبيان الموظفين واستخرج أهم 3-5 ملاحظات متكررة، '
        'مع اقتباس مختصر يوضح كل ملاحظة.',
    (AIAnalysisType.COMMENT_ANALYSIS, 'en'):
        'Review the following employee survey comments and extract the 3-5 most recurring themes, '
        'with a short representative quote illustrating each.',

    (AIAnalysisType.TOPIC_DETECTION, 'ar'):
        'حدد أهم المواضيع (Topics) اللي بيتكلم عنها الموظفين في التعليقات التالية، وصنفها '
        'تحت عناوين قصيرة واضحة (مثال: بيئة العمل، الإدارة، الرواتب).',
    (AIAnalysisType.TOPIC_DETECTION, 'en'):
        'Identify the main topics employees are discussing in the following comments, grouped '
        'under short clear labels (e.g. Work Environment, Management, Compensation).',

    (AIAnalysisType.RECOMMENDATIONS, 'ar'):
        'بناءً على بيانات الاستبيان التالية، اقترح 3-5 توصيات عملية وقابلة للتنفيذ لتحسين رضا '
        'الموظفين، مرتبة حسب الأولوية.',
    (AIAnalysisType.RECOMMENDATIONS, 'en'):
        'Based on the following survey data, suggest 3-5 practical, actionable recommendations to '
        'improve employee satisfaction, ordered by priority.',

    (AIAnalysisType.SURVEY_COMPARISON, 'ar'):
        'قارن بين نتائج الاستبيانين التاليين وحدد أهم نقاط التحسن والتراجع، مع تفسير محتمل لكل تغيّر ملحوظ.',
    (AIAnalysisType.SURVEY_COMPARISON, 'en'):
        'Compare the results of the following two surveys and identify the most important improvements '
        'and declines, with a plausible explanation for each notable change.',
}

CHAT_SYSTEM_PROMPT = {
    'ar': 'أنت "Credit Pulse AI"، مساعد تحليل بيانات لاستبيانات رضا الموظفين في بنك. '
          'أجب فقط بناءً على البيانات المعطاة لك في السياق. إذا لم تكن البيانات كافية للإجابة، قل ذلك صراحة.',
    'en': 'You are "Credit Pulse AI", a data-analysis assistant for employee satisfaction surveys at a bank. '
          'Answer only using the data given to you in context. If the data is not enough to answer, say so plainly.',
}


def seed_default_prompts():
    """Idempotent: only creates prompts that don't already exist."""
    from app.extensions import db
    created = 0
    for (analysis_type, language), text in DEFAULT_PROMPTS.items():
        exists = AIPrompt.query.filter_by(type=analysis_type, language=language).first()
        if not exists:
            db.session.add(AIPrompt(type=analysis_type, language=language, prompt_text=text, is_active=True))
            created += 1
    db.session.commit()
    return created


def get_active_prompt(analysis_type, language='ar'):
    return AIPrompt.query.filter_by(type=analysis_type, language=language, is_active=True).first()
