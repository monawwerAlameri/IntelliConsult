from datetime import datetime
from .. import db


class AILog(db.Model):
    __tablename__ = 'ai_logs'

    id = db.Column(db.Integer, primary_key=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    interaction_type = db.Column(db.String(50))
    user_message = db.Column(db.Text)
    ai_response = db.Column(db.Text)
    model_used = db.Column(db.String(50))
    tokens_used = db.Column(db.Integer, default=0)
    cost_estimate = db.Column(db.Float, default=0.0)
    context_page = db.Column(db.String(100))
    triage_result = db.Column(db.String(50))
    processing_time_ms = db.Column(db.Integer)
    is_flagged = db.Column(db.Boolean, default=False)
    flag_reason = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', foreign_keys=[user_id])
