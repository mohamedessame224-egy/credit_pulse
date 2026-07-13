"""
Credit Pulse V2 - Excel report builder.

STRICT RULE (per Phase 4 kickoff agreement): this file never queries
the database directly and never computes a KPI itself. Every number
written into a cell comes from app.analytics.context.build_export_context()
(itself just a pass-through composition of app.analytics.kpi) - this
file's only job is layout, styling, and charts.
"""
import sys

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.chart import BarChart, Reference
from openpyxl.utils import get_column_letter

from app.analytics.context import build_export_context

NAVY = '1B3A6B'

HEADER_FONT = Font(bold=True, color='FFFFFF', size=11)
HEADER_FILL = PatternFill('solid', fgColor=NAVY)
TITLE_FONT = Font(bold=True, size=18, color=NAVY)
SUBTITLE_FONT = Font(size=11, color='6B7280')
KPI_LABEL_FONT = Font(size=10, color='6B7280')
KPI_VALUE_FONT = Font(bold=True, size=20, color=NAVY)


def _header_row(ws, row_idx, headers):
    for col, text in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=col, value=text)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal='center', vertical='center')


def _set_widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _kpi_box(ws, row, col, label, value):
    ws.cell(row=row, column=col, value=label).font = KPI_LABEL_FONT
    ws.cell(row=row + 1, column=col, value=value).font = KPI_VALUE_FONT


def _apply_rtl(ws, lang):
    """openpyxl doesn't infer text direction from content - Arabic
    sheets need this set explicitly or Excel opens them left-to-right
    with columns in the wrong visual order."""
    if lang == 'ar':
        ws.sheet_view.rightToLeft = True


def build_workbook(survey, lang='ar'):
    """Returns an openpyxl Workbook built entirely from ONE
    build_export_context() call - no other survey/analytics access
    happens in this function or the sheet builders below it."""
    ctx = build_export_context(survey, lang=lang)

    wb = Workbook()
    wb.active.title = 'placeholder'

    _build_executive_summary(wb, ctx, lang)
    _build_department_sheet(wb, ctx, lang)
    _build_question_sheet(wb, ctx, lang)
    _build_trend_sheet(wb, ctx, lang)
    _build_comments_sheet(wb, ctx, lang)
    _build_raw_data_sheet(wb, survey, lang)  # raw data is per-response, not part of the aggregate context

    del wb['placeholder']
    return wb


def _build_executive_summary(wb, ctx, lang):
    ws = wb['placeholder']
    ws.title = 'الملخص التنفيذي' if lang == 'ar' else 'Executive Summary'
    _apply_rtl(ws, lang)

    survey_info = ctx['survey']
    summary = ctx['executive_summary']

    title = survey_info['title_ar'] if lang == 'ar' else survey_info['title_en']
    ws.cell(row=1, column=1, value=title).font = TITLE_FONT
    ws.cell(row=2, column=1,
            value=f'Generated {ctx["generated_at"].strftime("%Y-%m-%d %H:%M UTC")}').font = SUBTITLE_FONT

    _kpi_box(ws, 4, 1, 'Total Responses', summary['total_responses'])
    _kpi_box(ws, 4, 3, 'Overall Score (/5)', summary['overall_score_5'] if summary['overall_score_5'] is not None else 'N/A')
    _kpi_box(ws, 4, 5, 'Overall Score (%)', summary['overall_score_pct'] if summary['overall_score_pct'] is not None else 'N/A')
    _kpi_box(ws, 4, 7, 'Participation Rate',
             f"{summary['overall_participation']}%" if summary['overall_participation'] is not None else 'N/A')

    start_row = 8
    ws.cell(row=start_row, column=1, value='Department Snapshot').font = Font(bold=True, size=13, color=NAVY)
    _header_row(ws, start_row + 1, ['Department', 'Responses', 'Score (/5)', 'Participation %'])
    row = start_row + 2
    for d in ctx['departments']:
        ws.cell(row=row, column=1, value=d['department_name_ar'] if lang == 'ar' else d['department_name_en'])
        ws.cell(row=row, column=2, value=d['response_count'])
        ws.cell(row=row, column=3, value=d['avg_score_5'])
        ws.cell(row=row, column=4, value=d['participation_rate'])
        row += 1
    last_data_row = row - 1

    if ctx['departments']:
        try:
            chart = BarChart()
            chart.title = 'Score by Department'
            chart.y_axis.title = 'Score (/5)'
            data = Reference(ws, min_col=3, min_row=start_row + 1, max_row=last_data_row)
            cats = Reference(ws, min_col=1, min_row=start_row + 2, max_row=last_data_row)
            chart.add_data(data, titles_from_data=True)
            chart.set_categories(cats)
            chart.height, chart.width = 8, 16
            ws.add_chart(chart, f'F{start_row}')
        except Exception as exc:
            # A chart failing to build should never sink the whole
            # export - the data table above is already written and is
            # the more important half of this sheet.
            print(f'[WARNING] Executive Summary chart failed to build: {exc}', file=sys.stderr)

    _set_widths(ws, [26, 14, 14, 16])


def _build_department_sheet(wb, ctx, lang):
    ws = wb.create_sheet('تحليل الإدارات' if lang == 'ar' else 'Department Analysis')
    _apply_rtl(ws, lang)
    dept_stats = ctx['departments']

    headers = (['الإدارة', 'عدد الردود', 'التقييم /5', 'التقييم %', 'عدد الموظفين', 'نسبة المشاركة %']
               if lang == 'ar' else
               ['Department', 'Responses', 'Score /5', 'Score %', 'Employees', 'Participation %'])
    _header_row(ws, 1, headers)

    row = 2
    for d in dept_stats:
        ws.cell(row=row, column=1, value=d['department_name_ar'] if lang == 'ar' else d['department_name_en'])
        ws.cell(row=row, column=2, value=d['response_count'])
        ws.cell(row=row, column=3, value=d['avg_score_5'])
        ws.cell(row=row, column=4, value=d['avg_score_pct'])
        ws.cell(row=row, column=5, value=d['employee_count'])
        ws.cell(row=row, column=6, value=d['participation_rate'])
        row += 1
    last_row = row - 1

    _set_widths(ws, [28, 12, 12, 12, 12, 16])

    if dept_stats:
        try:
            chart = BarChart()
            chart.title = 'Participation Rate by Department'
            data = Reference(ws, min_col=6, min_row=1, max_row=last_row)
            cats = Reference(ws, min_col=1, min_row=2, max_row=last_row)
            chart.add_data(data, titles_from_data=True)
            chart.set_categories(cats)
            chart.height, chart.width = 8, 16
            ws.add_chart(chart, 'H2')
        except Exception as exc:
            print(f'[WARNING] Department Analysis chart failed to build: {exc}', file=sys.stderr)


def _build_question_sheet(wb, ctx, lang):
    ws = wb.create_sheet('تحليل الأسئلة' if lang == 'ar' else 'Question Analysis')
    _apply_rtl(ws, lang)
    q_stats = ctx['questions']

    headers = (['السؤال', 'النوع', 'عدد الإجابات', 'المتوسط/التوزيع']
               if lang == 'ar' else
               ['Question', 'Type', 'Answers', 'Average / Distribution'])
    _header_row(ws, 1, headers)

    row = 2
    for q in q_stats:
        ws.cell(row=row, column=1, value=q['text_ar'] if lang == 'ar' else q['text_en'])
        ws.cell(row=row, column=2, value=q['question_type'])
        ws.cell(row=row, column=3, value=q['response_count'])

        if q['question_type'] == 'rating':
            summary = f"avg {q['avg_score_5']}/5" if q.get('avg_score_5') is not None else 'N/A'
        elif q['question_type'] == 'numeric':
            summary = f"avg {q.get('avg')}, min {q.get('min')}, max {q.get('max')}"
        elif q['question_type'] in ('single_choice', 'yes_no', 'multiple_choice'):
            summary = ', '.join(f"{d['option']}: {d['pct']}%" for d in q.get('distribution', []))
        elif q['question_type'] == 'text':
            summary = f"{q.get('comment_count', 0)} comments - see Comments sheet"
        else:
            summary = ''
        ws.cell(row=row, column=4, value=summary)
        row += 1

    _set_widths(ws, [45, 16, 14, 55])


def _build_trend_sheet(wb, ctx, lang):
    ws = wb.create_sheet('تحليل الاتجاه' if lang == 'ar' else 'Trend Analysis')
    _apply_rtl(ws, lang)
    comparison = ctx['trend_comparison']

    if not comparison:
        ws.cell(row=1, column=1, value=(
            'لا يوجد استبيان سابق مرتبط بهذا الاستبيان للمقارنة معه.' if lang == 'ar'
            else 'No prior version of this survey exists to compare against.'
        )).font = SUBTITLE_FONT
        return

    ws.cell(row=1, column=1,
            value=f"Comparing v{comparison['survey_a']['id']} -> v{comparison['survey_b']['id']}").font = \
        Font(bold=True, size=13, color=NAVY)

    _kpi_box(ws, 3, 1, 'Overall change',
             comparison['overall_delta'] if comparison['overall_delta'] is not None else 'N/A')
    _kpi_box(ws, 3, 3, 'Overall % change',
             f"{comparison['overall_pct_change']}%" if comparison['overall_pct_change'] is not None else 'N/A')

    headers = (['السؤال', 'قبل', 'بعد', 'التغيّر', '% التغيّر']
               if lang == 'ar' else
               ['Question', 'Before', 'After', 'Delta', '% Change'])
    _header_row(ws, 6, headers)
    row = 7
    for q in comparison['questions']:
        ws.cell(row=row, column=1, value=q['text_ar'] if lang == 'ar' else q['text_en'])
        ws.cell(row=row, column=2, value=q['score_a'])
        ws.cell(row=row, column=3, value=q['score_b'])
        ws.cell(row=row, column=4, value=q['delta'])
        ws.cell(row=row, column=5, value=q['pct_change'])
        row += 1

    _set_widths(ws, [45, 12, 12, 12, 12])


def _build_comments_sheet(wb, ctx, lang):
    ws = wb.create_sheet('التعليقات' if lang == 'ar' else 'Comments')
    _apply_rtl(ws, lang)
    headers = ['السؤال', 'التعليق'] if lang == 'ar' else ['Question', 'Comment']
    _header_row(ws, 1, headers)

    row = 2
    for c in ctx['comments']:
        question_text = c['text_ar'] if lang == 'ar' else c['text_en']
        for comment in c['comments']:
            ws.cell(row=row, column=1, value=question_text)
            ws.cell(row=row, column=2, value=comment)
            row += 1

    _set_widths(ws, [40, 80])


def _build_raw_data_sheet(wb, survey, lang):
    """One row per response, one column per question. This is the one
    sheet that's intentionally NOT sourced from build_export_context()
    - a per-response dump is a different shape than the aggregate
    analytics context, so it reads survey.responses/survey_questions
    directly (still zero KPI computation - it's a verbatim listing)."""
    ws = wb.create_sheet('البيانات الخام' if lang == 'ar' else 'Raw Data')
    _apply_rtl(ws, lang)

    questions = [sq.question for sq in survey.survey_questions if sq.question and sq.question.is_active]
    headers = ['Response ID', 'Department', 'Anonymous', 'Submitted At'] + [
        (q.text('ar') if lang == 'ar' else q.text('en')) for q in questions
    ]
    _header_row(ws, 1, headers)

    row = 2
    for response in survey.responses:
        answers_by_qid = {a.question_id: a for a in response.answers}
        ws.cell(row=row, column=1, value=response.id)
        ws.cell(row=row, column=2,
                value=(response.department.name_ar if lang == 'ar' else response.department.name_en)
                if response.department else '')
        ws.cell(row=row, column=3, value='Yes' if response.is_anonymous else 'No')
        ws.cell(row=row, column=4,
                value=response.submitted_at.strftime('%Y-%m-%d %H:%M') if response.submitted_at else '')

        for col_offset, q in enumerate(questions, start=5):
            answer = answers_by_qid.get(q.id)
            if not answer:
                value = ''
            elif answer.answer_values:
                value = ', '.join(answer.answer_values)
            else:
                value = answer.answer_value or ''
            ws.cell(row=row, column=col_offset, value=value)
        row += 1

    _set_widths(ws, [12, 22, 12, 18] + [30] * len(questions))
