from datetime import datetime
from .. import db


class Report(db.Model):
    __tablename__ = 'reports'

    id = db.Column(db.Integer, primary_key=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id'), nullable=False)
    consultant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    title = db.Column(db.String(255), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    recommendations = db.Column(db.Text)
    next_steps = db.Column(db.Text)
    pdf_path = db.Column(db.String(500))
    is_sent_to_client = db.Column(db.Boolean, default=False)
    sent_at = db.Column(db.DateTime)
    email_error = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    consultant = db.relationship('User', foreign_keys=[consultant_id])
    client_user = db.relationship('User', foreign_keys=[client_id])
