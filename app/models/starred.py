from datetime import datetime
from .. import db


class StarredMessage(db.Model):
    """Per-user message bookmark (star)."""
    __tablename__ = 'starred_messages'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    message_id = db.Column(db.Integer, db.ForeignKey('consultation_messages.id', ondelete='CASCADE'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('user_id', 'message_id', name='uq_star_user_msg'),)


class ConversationPref(db.Model):
    """Per-user prefs for a conversation: muted, pinned, wallpaper, auto-translate."""
    __tablename__ = 'conversation_prefs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id', ondelete='CASCADE'), nullable=False, index=True)
    is_muted = db.Column(db.Boolean, default=False)
    is_pinned = db.Column(db.Boolean, default=False)
    wallpaper = db.Column(db.String(40))  # one of preset keys
    auto_translate = db.Column(db.String(8))  # 'ar' or 'en' or null
    archived = db.Column(db.Boolean, default=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'consultation_id', name='uq_pref_user_consult'),)
