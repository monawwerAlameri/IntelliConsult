from datetime import datetime
from .. import db


class ConsultationParticipant(db.Model):
    """Group chat membership (also used for 1-1 to unify access checks)."""
    __tablename__ = 'consultation_participants'
    id = db.Column(db.Integer, primary_key=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id', ondelete='CASCADE'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    role = db.Column(db.String(20), default='member')  # 'admin' / 'member'
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_read_at = db.Column(db.DateTime)

    user = db.relationship('User', foreign_keys=[user_id])
    __table_args__ = (db.UniqueConstraint('consultation_id', 'user_id', name='uq_part_consult_user'),)


class Consultation(db.Model):
    __tablename__ = 'consultations'

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    consultant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    is_group = db.Column(db.Boolean, default=False)
    group_name = db.Column(db.String(120))
    group_avatar = db.Column(db.String(255))
    group_description = db.Column(db.Text)
    invite_token = db.Column(db.String(64), unique=True, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))

    participants = db.relationship('ConsultationParticipant', backref='consultation', lazy='dynamic', cascade='all, delete-orphan')

    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(100))

    status = db.Column(db.String(30), default='pending_triage')
    triage_result = db.Column(db.String(30))
    priority = db.Column(db.String(20), default='normal')
    consultation_type = db.Column(db.String(20), default='free')

    is_encrypted = db.Column(db.Boolean, default=True)
    encryption_key_hint = db.Column(db.String(64))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    closed_at = db.Column(db.DateTime)

    ai_summary = db.Column(db.Text)
    ai_recommendation = db.Column(db.String(100))

    messages = db.relationship('ConsultationMessage', backref='consultation', lazy='dynamic', cascade='all, delete-orphan')
    appointment = db.relationship('Appointment', backref='consultation', uselist=False, cascade='all, delete-orphan')
    payment = db.relationship('Payment', backref='consultation', uselist=False)
    report = db.relationship('Report', backref='consultation', uselist=False, cascade='all, delete-orphan')
    ai_logs = db.relationship('AILog', backref='consultation', lazy='dynamic')

    STATUS_LABELS = {
        'pending_triage': 'قيد التقييم',
        'ai_resolved': 'تم الحل ذاتياً',
        'scheduled': 'مجدولة',
        'urgent': 'عاجلة',
        'in_progress': 'جارية',
        'completed': 'مكتملة',
        'cancelled': 'ملغاة',
    }

    CATEGORY_LABELS = {
        'legal': 'قانوني', 'financial': 'مالي', 'medical': 'طبي',
        'technical': 'تقني', 'business': 'أعمال', 'other': 'أخرى',
    }

    @property
    def category_label(self):
        return self.CATEGORY_LABELS.get(self.category, self.category or '—')

    @property
    def status_label(self):
        return self.STATUS_LABELS.get(self.status, self.status)

    def __repr__(self):
        return f'<Consultation {self.id} - {self.status}>'


class ConsultationMessage(db.Model):
    __tablename__ = 'consultation_messages'

    id = db.Column(db.Integer, primary_key=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id'), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    sender_type = db.Column(db.String(20), default='client')
    content = db.Column(db.Text, nullable=True)
    is_ai = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Rich media fields (WhatsApp-like)
    message_type = db.Column(db.String(20), default='text')  # text|image|video|audio|file
    file_url = db.Column(db.String(500))
    file_name = db.Column(db.String(255))
    file_size = db.Column(db.Integer)  # bytes
    file_mime = db.Column(db.String(100))
    duration = db.Column(db.Float)  # seconds (audio/video)

    reply_to_id = db.Column(db.Integer, db.ForeignKey('consultation_messages.id'))
    reply_to = db.relationship('ConsultationMessage', remote_side=[id], foreign_keys=[reply_to_id])

    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    is_deleted = db.Column(db.Boolean, default=False)
    edited_at = db.Column(db.DateTime)
    reactions = db.Column(db.Text)  # JSON: {"❤️": [user_id, ...], "👍": [...]}
    is_pinned = db.Column(db.Boolean, default=False)

    sender = db.relationship('User', foreign_keys=[sender_id])

    def to_dict(self, current_user_id=None):
        import json
        try:
            reactions = json.loads(self.reactions) if self.reactions else {}
        except Exception:
            reactions = {}

        sender_name = 'AI' if self.is_ai else (self.sender.name if self.sender else 'Unknown')
        sender_avatar = self.sender.avatar if (self.sender and self.sender.avatar) else None

        reply_data = None
        if self.reply_to:
            r = self.reply_to
            reply_data = {
                'id': r.id,
                'content': (r.content[:80] if r.content else '') if not r.is_deleted else 'تم حذف الرسالة',
                'sender_name': 'AI' if r.is_ai else (r.sender.name if r.sender else ''),
                'message_type': r.message_type,
            }

        return {
            'id': self.id,
            'consultation_id': self.consultation_id,
            'sender_id': self.sender_id,
            'sender_name': sender_name,
            'sender_avatar': sender_avatar,
            'sender_type': self.sender_type,
            'is_ai': self.is_ai,
            'is_mine': (current_user_id is not None and self.sender_id == current_user_id),
            'content': self.content if not self.is_deleted else None,
            'is_deleted': self.is_deleted,
            'message_type': self.message_type or 'text',
            'file_url': self.file_url,
            'file_name': self.file_name,
            'file_size': self.file_size,
            'file_mime': self.file_mime,
            'duration': self.duration,
            'reply_to': reply_data,
            'is_read': self.is_read,
            'read_at': self.read_at.isoformat() if self.read_at else None,
            'edited_at': self.edited_at.isoformat() if self.edited_at else None,
            'reactions': reactions,
            'is_pinned': bool(self.is_pinned),
            'created_at': self.created_at.isoformat(),
            'time_label': self.created_at.strftime('%H:%M'),
        }
