"""
Credit Pulse V2 - PDF executive report builder.

Same strict rule as excel_builder.py: no database queries, no KPI
calculation here - only app.analytics.context.build_export_context()
output, laid out on a page.

ARABIC TEXT NOTE (found + fixed during Phase 4 review):
reportlab does not do Arabic script shaping or bidi (right-to-left)
reordering on its own, and ships with no Arabic-capable font. Both
problems are handled here (_shape_arabic + _ensure_arabic_font), but
the actual font FILE has to be supplied by you - see
app/export/fonts/README.md for exactly what to add and why it couldn't
be bundled automatically (no internet access in the build sandbox).
Until that file exists, Arabic PDFs fall back to a Latin-only font and
this module prints a warning rather than silently shipping unreadable
output.
"""
import os
import sys

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from app.analytics.context import build_export_context

NAVY = colors.HexColor('#1B3A6B')
LIGHT_GRAY = colors.HexColor('#F3F4F6')

FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
ARABIC_FONT_PATH = os.path.join(FONTS_DIR, 'NotoNaskhArabic-Regular.ttf')
ARABIC_FONT_NAME = 'NotoNaskhArabic'

_arabic_font_ready = None  # None = not checked yet, True/False after first check


def _ensure_arabic_font():
    """Registers the bundled Arabic font with reportlab if the file is
    present. Returns the font name to use for Arabic text, or None if
    the font file is missing (caller falls back to Helvetica, which
    cannot render Arabic glyphs at all)."""
    global _arabic_font_ready
    if _arabic_font_ready is None:
        if os.path.exists(ARABIC_FONT_PATH):
            pdfmetrics.registerFont(TTFont(ARABIC_FONT_NAME, ARABIC_FONT_PATH))
            _arabic_font_ready = True
        else:
            _arabic_font_ready = False
            print(f'[WARNING] Arabic font not found at {ARABIC_FONT_PATH} - '
                  f'Arabic PDF text will not render correctly. See app/export/fonts/README.md',
                  file=sys.stderr)
    return ARABIC_FONT_NAME if _arabic_font_ready else None


def _shape_arabic(text):
    """reportlab draws glyphs in raw string order with no script
    awareness - Arabic needs contextual letter shaping (a letter looks
    different at the start/middle/end of a word) AND visual right-to-
    left reordering before it reaches reportlab, or letters render
    disconnected and in the wrong order even with a correct font."""
    if not text:
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except ImportError:
        return text


def _rtl(text, lang):
    return _shape_arabic(text) if lang == 'ar' else text


def _styles(lang):
    styles = getSampleStyleSheet()
    font_name = _ensure_arabic_font() if lang == 'ar' else None
    base_font = font_name or 'Helvetica'
    bold_font = font_name or 'Helvetica-Bold'

    styles.add(ParagraphStyle('CPTitle', parent=styles['Title'], textColor=NAVY, fontSize=20, fontName=bold_font))
    styles.add(ParagraphStyle('CPSubtitle', parent=styles['Normal'], textColor=colors.grey, fontSize=9, fontName=base_font))
    styles.add(ParagraphStyle('CPSection', parent=styles['Heading2'], textColor=NAVY, spaceBefore=14, fontName=bold_font))
    styles.add(ParagraphStyle('CPBody', parent=styles['Normal'], fontName=base_font))
    return styles, base_font, bold_font


def _kpi_table(rows, font_name, bold_font):
    table = Table(rows, colWidths=[4.5 * cm] * len(rows[0]))
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_GRAY),
        ('TEXTCOLOR', (0, 1), (-1, 1), NAVY),
        ('FONTSIZE', (0, 1), (-1, 1), 16),
        ('FONTSIZE', (0, 0), (-1, 0), 8),
        ('FONTNAME', (0, 0), (-1, 0), font_name),
        ('FONTNAME', (0, 1), (-1, 1), bold_font),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#E5E7EB')),
    ]))
    return table


def _data_table(header, rows, font_name, bold_font):
    data = [header] + rows
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), NAVY),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), bold_font),
        ('FONTNAME', (0, 1), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E5E7EB')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    return table


def build_pdf(survey, output_path, lang='ar'):
    """Writes the report to output_path. Every number comes from ONE
    build_export_context() call - this function only lays it out."""
    ctx = build_export_context(survey, lang=lang)
    styles, font_name, bold_font = _styles(lang)

    doc = SimpleDocTemplate(output_path, pagesize=A4,
                             topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                             leftMargin=1.5 * cm, rightMargin=1.5 * cm)
    story = []

    survey_info = ctx['survey']
    title = survey_info['title_ar'] if lang == 'ar' else survey_info['title_en']
    story.append(Paragraph(_rtl(title, lang), styles['CPTitle']))
    story.append(Paragraph(
        f'Generated {ctx["generated_at"].strftime("%Y-%m-%d %H:%M UTC")} - Credit Pulse',
        styles['CPSubtitle']))
    story.append(Spacer(1, 0.6 * cm))

    summary = ctx['executive_summary']
    story.append(_kpi_table([
        [_rtl('Total Responses', lang), _rtl('Overall Score', lang), _rtl('Participation Rate', lang)],
        [str(summary['total_responses']),
         f"{summary['overall_score_5']}/5" if summary['overall_score_5'] is not None else 'N/A',
         f"{summary['overall_participation']}%" if summary['overall_participation'] is not None else 'N/A'],
    ], font_name, bold_font))

    story.append(Paragraph(_rtl('تحليل الإدارات' if lang == 'ar' else 'Department Analysis', lang), styles['CPSection']))
    dept_header = [_rtl(h, lang) for h in
                   (['الإدارة', 'الردود', 'التقييم /5', 'نسبة المشاركة %'] if lang == 'ar' else
                    ['Department', 'Responses', 'Score /5', 'Participation %'])]
    dept_rows = [
        [_rtl(d['department_name_ar'] if lang == 'ar' else d['department_name_en'], lang),
         str(d['response_count']),
         str(d['avg_score_5']) if d['avg_score_5'] is not None else '-',
         f"{d['participation_rate']}%" if d['participation_rate'] is not None else 'N/A']
        for d in ctx['departments']
    ]
    if dept_rows:
        story.append(_data_table(dept_header, dept_rows, font_name, bold_font))
    else:
        story.append(Paragraph(_rtl('لا توجد ردود بعد.' if lang == 'ar' else 'No responses yet.', lang), styles['CPBody']))

    story.append(Paragraph(_rtl('تحليل الأسئلة' if lang == 'ar' else 'Question Analysis', lang), styles['CPSection']))
    q_header = [_rtl(h, lang) for h in (['السؤال', 'النوع', 'النتيجة'] if lang == 'ar' else ['Question', 'Type', 'Result'])]
    q_rows = []
    for q in ctx['questions']:
        text = _rtl(q['text_ar'] if lang == 'ar' else q['text_en'], lang)
        if q['question_type'] == 'rating':
            result = f"{q['avg_score_5']}/5" if q.get('avg_score_5') is not None else 'N/A'
        elif q['question_type'] == 'numeric':
            result = f"avg {q.get('avg')}"
        elif q['question_type'] in ('single_choice', 'yes_no', 'multiple_choice'):
            top = max(q.get('distribution', []), key=lambda d: d['count'], default=None)
            result = f"{_rtl(top['option'], lang)} ({top['pct']}%)" if top else '-'
        elif q['question_type'] == 'text':
            result = f"{q.get('comment_count', 0)} comments"
        else:
            result = '-'
        q_rows.append([text, q['question_type'], result])
    if q_rows:
        story.append(_data_table(q_header, q_rows, font_name, bold_font))

    doc.build(story)
    return output_path
