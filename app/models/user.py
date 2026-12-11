from datetime import datetime
from flask_login import UserMixin
from .. import db


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='client')
    is_active = db.Column(db.Boolean, default=True)
    is_approved = db.Column(db.Boolean, default=False)
    phone = db.Column(db.String(30))
    avatar = db.Column(db.String(255))
    language = db.Column(db.String(5), default='ar')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)

    specialty = db.Column(db.String(120))
    bio = db.Column(db.Text)
    hourly_rate = db.Column(db.Float, default=0.0)
    years_experience = db.Column(db.Integer, default=0)
    rating = db.Column(db.Float, default=0.0)
    total_consultations = db.Column(db.Integer, default=0)

    # two-step verification
    two_factor_method = db.Column(db.String(10), default='email')  # 'email' | 'totp'
    totp_secret = db.Column(db.String(64))
    totp_last_step = db.Column(db.BigInteger)
    recovery_codes = db.Column(db.Text)
    otp_hash = db.Column(db.String(64))
    otp_expires_at = db.Column(db.DateTime)
    otp_sent_at = db.Column(db.DateTime)
    otp_attempts = db.Column(db.Integer, default=0)
    otp_locked_until = db.Column(db.DateTime)
    reset_sent_at = db.Column(db.DateTime)

    client_consultations = db.relationship(
        'Consultation', foreign_keys='Consultation.client_id',
        backref='client', lazy='dynamic'
    )
    consultant_consultations = db.relationship(
        'Consultation', foreign_keys='Consultation.consultant_id',
        backref='consultant', lazy='dynamic'
    )
    availabilities = db.relationship('ConsultantAvailability', backref='consultant', lazy='dynamic')
    payments = db.relationship('Payment', backref='user', lazy='dynamic')

    def get_id(self):
        return str(self.id)

    @property
    def is_admin(self):
        return self.role == 'admin'

    @property
    def is_consultant(self):
        return self.role == 'consultant'

    @property
    def is_client(self):
        return self.role == 'client'

    def __repr__(self):
        return f'<User {self.email}>'
