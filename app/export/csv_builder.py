"""
Credit Pulse V2 - CSV raw data export.

CSV is for the raw response-level data specifically (analysts pulling
into Python/R/Tableau), not the aggregate KPIs - those already have a
richer home in the Excel workbook's other sheets. No database access
beyond what's already loaded on the survey object; no KPI math here.
"""
import csv


def build_csv_rows(survey, lang='ar'):
    """Returns a list of rows (list[list[str]]) - header row first. A
    single reusable function so both the file writer below and any
    future consumer (streaming download, etc.) can format that."""
    questions = [sq.question for sq in survey.survey_questions if sq.question and sq.question.is_active]
    header = ['response_id', 'department', 'anonymous', 'submitted_at'] + [
        (q.text('ar') if lang == 'ar' else q.text('en')) for q in questions
    ]
    rows = [header]

    for response in survey.responses:
        answers_by_qid = {a.question_id: a for a in response.answers}
        row = [
            response.id,
            (response.department.name_ar if lang == 'ar' else response.department.name_en)
            if response.department else '',
            'yes' if response.is_anonymous else 'no',
            response.submitted_at.strftime('%Y-%m-%d %H:%M') if response.submitted_at else '',
        ]
        for q in questions:
            answer = answers_by_qid.get(q.id)
            if not answer:
                value = ''
            elif answer.answer_values:
                value = ', '.join(answer.answer_values)
            else:
                value = answer.answer_value or ''
            row.append(value)
        rows.append(row)

    return rows


def write_csv(survey, output_path, lang='ar'):
    rows = build_csv_rows(survey, lang=lang)
    with open(output_path, 'w', newline='', encoding='utf-8-sig') as fh:
        writer = csv.writer(fh)
        writer.writerows(rows)
    return output_path
