"""
Credit Pulse V2 - Analytics: per-department breakdown for a survey.

Pure functions - same rules as scoring.py.
"""
from app.analytics.scoring import average_rating, rating_to_percentage, participation_rate, rating_answers_for


def department_breakdown(survey):
    """Returns a list of dicts, one per department that has at least
    one response to this survey (departments with zero responses are
    still included if they were explicitly targeted, so admins can see
    who hasn't engaged yet - but are skipped if the survey targets
    "everyone" and they simply have no responses, to avoid listing
    every inactive/irrelevant department)."""
    responses_by_dept = {}
    for response in survey.responses:
        responses_by_dept.setdefault(response.department_id, []).append(response)

    target_depts = survey.target_departments or []
    dept_ids_to_show = set(responses_by_dept.keys())
    for d in target_depts:
        dept_ids_to_show.add(d.id)
    dept_ids_to_show.discard(None)

    id_to_dept = {d.id: d for d in target_depts}
    for dept_id in list(dept_ids_to_show):
        if dept_id not in id_to_dept:
            resp_list = responses_by_dept.get(dept_id) or []
            if resp_list and resp_list[0].department:
                id_to_dept[dept_id] = resp_list[0].department

    results = []
    for dept_id in dept_ids_to_show:
        dept = id_to_dept.get(dept_id)
        if dept is None:
            continue
        dept_responses = responses_by_dept.get(dept_id, [])
        answers = [a for r in dept_responses for a in r.answers]
        avg, rated_count = average_rating(rating_answers_for(answers))
        results.append({
            'department_id': dept_id,
            'department_name_ar': dept.name_ar,
            'department_name_en': dept.name_en,
            'response_count': len(dept_responses),
            'avg_score_5': avg,
            'avg_score_pct': rating_to_percentage(avg),
            'participation_rate': participation_rate(len(dept_responses), dept.employee_count),
            'employee_count': dept.employee_count,
        })

    results.sort(key=lambda r: r['response_count'], reverse=True)
    return results
