from datetime import datetime
from .. import db


class Appointment(db.Model):
    __tablename__ = 'appointments'

    id = db.Column(db.Integer, primary_key=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id'), nullable=False)
    consultant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    scheduled_at = db.Column(db.DateTime, nullable=False)
    duration_minutes = db.Column(db.Integer, default=60)
    meeting_link = db.Column(db.String(500))
    notes = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    is_urgent = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    consultant = db.relationship('User', foreign_keys=[consultant_id])
    client = db.relationship('User', foreign_keys=[client_id])

    STATUS_LABELS = {
        'pending': 'بانتظار التأكيد',
        'confirmed': 'مؤكد',
        'cancelled': 'ملغى',
        'completed': 'مكتمل',
        'no_show': 'لم يحضر',
    }

    @property
    def status_label(self):
        return self.STATUS_LABELS.get(self.status, self.status)


class ConsultantAvailability(db.Model):
    __tablename__ = 'consultant_availabilities'

    id = db.Column(db.Integer, primary_key=True)
    consultant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    day_of_week = db.Column(db.Integer)
    start_time = db.Column(db.String(10))
    end_time = db.Column(db.String(10))
    is_available = db.Column(db.Boolean, default=True)
    specific_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
