"""
Credit Pulse V2 - AI Center models.

AIAnalysis is the full audit record the Phase 5 kickoff asked for: who
ran it, when, what type, how long it took, what it cost (tokens), which
model, and whether it succeeded - not just a status flag.
"""
from datetime import datetime, timezone
from app.extensions import db


class AIAnalysisType:
    EXECUTIVE_SUMMARY = 'EXECUTIVE_SUMMARY'
    SENTIMENT_ANALYSIS = 'SENTIMENT_ANALYSIS'
    COMMENT_ANALYSIS = 'COMMENT_ANALYSIS'
    TOPIC_DETECTION = 'TOPIC_DETECTION'
    RECOMMENDATIONS = 'RECOMMENDATIONS'
    SURVEY_COMPARISON = 'SURVEY_COMPARISON'

    ALL = (EXECUTIVE_SUMMARY, SENTIMENT_ANALYSIS, COMMENT_ANALYSIS,
           TOPIC_DETECTION, RECOMMENDATIONS, SURVEY_COMPARISON)


class AIAnalysisStatus:
    PENDING = 'PENDING'
    RUNNING = 'RUNNING'
    DONE = 'DONE'
    FAILED = 'FAILED'


class AIPrompt(db.Model):
    """Prompt templates are DB rows, not hardcoded strings, so admins can
    tune AI behaviour later without a code deploy."""
    __tablename__ = 'ai_prompts'

    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50), nullable=False)   # one of AIAnalysisType
    language = db.Column(db.String(5), nullable=False, default='ar')
    prompt_text = db.Column(db.Text, nullable=False)
    is_active = db.Column(db.Boolean, default=True)


class AIAnalysis(db.Model):
    __tablename__ = 'ai_analysis'

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey('surveys.id'), nullable=True)
    # Only set for SURVEY_COMPARISON - the second survey being compared against survey_id.
    compare_survey_id = db.Column(db.Integer, db.ForeignKey('surveys.id'), nullable=True)
    prompt_id = db.Column(db.Integer, db.ForeignKey('ai_prompts.id'), nullable=True)

    analysis_type = db.Column(db.String(50), nullable=False)  # snapshot, survives prompt edits/deactivation
    requested_by = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)
    requested_by_username = db.Column(db.String(80), nullable=True)  # snapshot, same reasoning as AuditLog

    status = db.Column(db.String(20), default=AIAnalysisStatus.PENDING)
    model_used = db.Column(db.String(50), nullable=True)
    tokens_used = db.Column(db.Integer, nullable=True)
    duration_ms = db.Column(db.Float, nullable=True)
    error_message = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = db.Column(db.DateTime, nullable=True)

    results = db.relationship('AIResult', backref='analysis', lazy=True, cascade='all, delete-orphan')


class AIResult(db.Model):
    __tablename__ = 'ai_results'

    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(db.Integer, db.ForeignKey('ai_analysis.id'), nullable=False)
    result_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class AISettings(db.Model):
    """Singleton-style settings row (always id=1) letting a Super Admin
    configure the AI provider from the UI instead of editing .env.
    api_key_encrypted is never stored in plain text - see
    app/ai/crypto_utils.py. If this row doesn't exist or its key is
    empty, the AI Center falls back to the GEMINI_API_KEY environment
    variable (if set), then reports "not configured"."""
    __tablename__ = 'ai_settings'

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(30), default='gemini')
    api_key_encrypted = db.Column(db.Text, nullable=True)
    model_name = db.Column(db.String(100), nullable=True)
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                            onupdate=lambda: datetime.now(timezone.utc))
    updated_by = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)


class AIChatHistory(db.Model):
    """Backing store for 'Ask Credit Pulse AI'. Each row is one message
    (user or assistant) - a chat operation is still an AI operation, so
    it carries the same audit fields as AIAnalysis for consistency."""
    __tablename__ = 'ai_chat_history'

    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)
    survey_id = db.Column(db.Integer, db.ForeignKey('surveys.id'), nullable=True)  # context survey, if any
    role = db.Column(db.String(10), nullable=False)   # 'user' / 'assistant'
    message = db.Column(db.Text, nullable=False)

    model_used = db.Column(db.String(50), nullable=True)
    tokens_used = db.Column(db.Integer, nullable=True)
    duration_ms = db.Column(db.Float, nullable=True)
    error_message = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
