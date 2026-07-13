"""
Credit Pulse V2 - Models package.

Single import surface: `from app.models import Admin, Department, ...`
This is also what makes `db.create_all()` see every table - all model
modules must be imported somewhere before create_all() runs, and this
file is that somewhere.
"""
from app.models.admin import Admin, AdminRole
from app.models.department import Department
from app.models.survey import Survey, Section, SurveyStatus, survey_departments
from app.models.question import Question, QuestionTranslation, QuestionType
from app.models.survey_question import SurveyQuestion
from app.models.response import SurveyResponse, Answer
from app.models.audit import AuditLog, AuditAction
from app.models.export import ExportJob, ExportJobStatus
from app.models.ai import AIPrompt, AIAnalysis, AIResult, AIChatHistory, AIAnalysisType, AIAnalysisStatus, AISettings

__all__ = [
    'Admin', 'AdminRole',
    'Department',
    'Survey', 'Section', 'SurveyStatus', 'survey_departments',
    'Question', 'QuestionTranslation', 'QuestionType',
    'SurveyQuestion',
    'SurveyResponse', 'Answer',
    'AuditLog', 'AuditAction',
    'ExportJob', 'ExportJobStatus',
    'AIPrompt', 'AIAnalysis', 'AIResult', 'AIChatHistory', 'AIAnalysisType', 'AIAnalysisStatus', 'AISettings',
]
