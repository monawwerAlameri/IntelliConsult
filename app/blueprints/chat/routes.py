import os
import json
import base64
import shutil
import uuid
import time
import mimetypes
from datetime import datetime
from flask import (
    render_template, request, jsonify, abort, send_from_directory,
    current_app, redirect, url_for
)
from flask_login import login_required, current_user

from . import chat_bp
from ...models.user import User
from ...models.consultation import Consultation, ConsultationMessage
from ... import db
from ...services.two_factor import qr_svg


def _chat_storage_root():
    """Private upload root OUTSIDE the static folder."""
    base = os.path.join(os.path.dirname(current_app.root_path), 'instance', 'chat_uploads')
    os.makedirs(base, exist_ok=True)
    return base

# In-memory typing tracker: {(consultation_id, user_id): timestamp}
TYPING = {}
TYPING_TTL = 4.0

ALLOWED_IMAGE = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp'}
ALLOWED_VIDEO = {'mp4', 'webm', 'ogg', 'mov', 'avi', 'mkv'}
ALLOWED_AUDIO = {'mp3', 'wav', 'ogg', 'webm', 'm4a', 'aac', 'opus'}
ALLOWED_FILE = {
    'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx',
    'txt', 'csv', 'zip', 'rar', '7z', 'json'
}
MAX_BYTES = 25 * 1024 * 1024  # 25 MB per file


def _ext(name):
    return name.rsplit('.', 1)[-1].lower() if '.' in name else ''


def _detect_type(filename, mime=''):
    e = _ext(filename)
    if e in ALLOWED_IMAGE or (mime and mime.startswith('image/')):
        return 'image'
    if e in ALLOWED_VIDEO or (mime and mime.startswith('video/')):
        return 'video'
    if e in ALLOWED_AUDIO or (mime and mime.startswith('audio/')):
        return 'audio'
    return 'file'


# The stored extension decides how a file is served, so only it is trusted
# (the browser-supplied MIME type can claim anything).
SAFE_EXT = ALLOWED_IMAGE | ALLOWED_VIDEO | ALLOWED_AUDIO | ALLOWED_FILE
INLINE_EXT = ALLOWED_IMAGE | ALLOWED_VIDEO | ALLOWED_AUDIO
_MIME_EXT = {'audio/webm': 'webm', 'video/webm': 'webm', 'audio/ogg': 'ogg', 'audio/mp4': 'm4a',
             'video/mp4': 'mp4', 'audio/wav': 'wav', 'audio/mpeg': 'mp3', 'image/jpeg': 'jpg',
             'image/png': 'png', 'image/gif': 'gif', 'image/webp': 'webp'}


def _upload_ext(filename, mime=''):
    """Extension to store the upload under, or None when it is not allowed."""
    # voice notes from MediaRecorder arrive as 'blob', without an extension
    e = _ext(filename) or _MIME_EXT.get(mime.split(';')[0].strip().lower(), '')
    return e if e in SAFE_EXT else None


def _can_access(consultation):
    """Group: strictly via participants table. 1-1: client/consultant. Admin sees all."""
    if not current_user.is_authenticated:
        return False
    if current_user.is_admin:
        return True
    if consultation.is_group:
        try:
            from ...models.consultation import ConsultationParticipant
            return ConsultationParticipant.query.filter_by(
                consultation_id=consultation.id, user_id=current_user.id
            ).first() is not None
        except Exception:
            return False
    if consultation.client_id == current_user.id:
        return True
    if consultation.consultant_id == current_user.id:
        return True
    return False


def _peer(consultation):
    """Return the other participant from current_user's perspective."""
    if current_user.id == consultation.client_id:
        return consultation.consultant
    return consultation.client


def _conversation_summary(c, unread_count=0):
    last = c.messages.order_by(ConsultationMessage.created_at.desc()).first()
    last_preview = ''
    last_time = ''
    if last:
        if last.is_deleted:
            last_preview = '🚫 ' + ('رسالة محذوفة')
        elif last.message_type == 'image':
            last_preview = '📷 ' + ('صورة')
        elif last.message_type == 'video':
            last_preview = '🎥 ' + ('فيديو')
        elif last.message_type == 'audio':
            last_preview = '🎤 ' + ('رسالة صوتية')
        elif last.message_type == 'file':
            last_preview = '📎 ' + (last.file_name or 'ملف')
        else:
            last_preview = (last.content or '')[:60]
        last_time = last.created_at.strftime('%H:%M')
    if c.is_group:
        member_count = c.participants.count() if hasattr(c.participants, 'count') else len(list(c.participants))
        return {
            'id': c.id,
            'title': c.group_name or c.title,
            'peer_name': c.group_name or c.title,
            'peer_avatar': c.group_avatar,
            'peer_role': 'group',
            'is_group': True,
            'member_count': member_count,
            'status': c.status,
            'status_label': f'{member_count} ' + ('عضو'),
            'last_preview': last_preview,
            'last_time': last_time,
            'unread': unread_count,
        }
    peer = _peer(c)
    return {
        'id': c.id,
        'title': c.title,
        'peer_name': peer.name if peer else ('بدون مستشار'),
        'peer_avatar': (peer.avatar if peer and peer.avatar else None),
        'peer_role': (peer.role if peer else None),
        'is_group': False,
        'status': c.status,
        'status_label': c.status_label,
        'last_preview': last_preview,
        'last_time': last_time,
        'unread': unread_count,
    }


def _user_conversations():
    """All conversations the current user belongs to (1-1 + groups via participants)."""
    from ...models.consultation import ConsultationParticipant
    if current_user.is_admin:
        return Consultation.query.order_by(Consultation.updated_at.desc()).all()
    # Direct (legacy 1-1) ownership
    direct_ids = {row.id for row in Consultation.query.filter(
        db.or_(Consultation.client_id == current_user.id,
               Consultation.consultant_id == current_user.id)
    ).all()}
    # Group/participant membership
    part_ids = {p.consultation_id for p in ConsultationParticipant.query.filter_by(user_id=current_user.id).all()}
    # Exclude any group convs they've left (don't keep showing because of legacy client_id=creator)
    group_ids_left = {row.id for row in Consultation.query.filter(
        Consultation.is_group == True,  # noqa: E712
        Consultation.id.in_(direct_ids) if direct_ids else False,
    ).all()} - part_ids if direct_ids else set()
    all_ids = (direct_ids - group_ids_left) | part_ids
    if not all_ids:
        return []
    return Consultation.query.filter(Consultation.id.in_(all_ids)).order_by(Consultation.updated_at.desc()).all()


def _display_name(name):
    """Original file name for showing to people (Arabic letters are kept)."""
    name = name.replace('\\', '/').rsplit('/', 1)[-1]
    return ''.join(ch for ch in name if ch.isprintable() and ch not in '<>"\'').strip()[-200:]


@chat_bp.route('/')
@login_required
def index():
    """List of conversations."""
    wanted = request.args.get('c', type=int)
    if wanted:
        return redirect(url_for('chat.open_chat', consultation_id=wanted))
    consultations = _user_conversations()
    convos = []
    for c in consultations:
        unread = ConsultationMessage.query.filter(
            ConsultationMessage.consultation_id == c.id,
            ConsultationMessage.sender_id != current_user.id,
            ConsultationMessage.is_read == False  # noqa: E712
        ).count()
        convos.append(_conversation_summary(c, unread))

    return render_template('chat/index.html', conversations=convos, active_id=None)


@chat_bp.route('/<int:consultation_id>')
@login_required
def open_chat(consultation_id):
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)

    # Build conversation list (for sidebar)
    consultations = _user_conversations()
    convos = []
    for cc in consultations:
        unread = ConsultationMessage.query.filter(
            ConsultationMessage.consultation_id == cc.id,
            ConsultationMessage.sender_id != current_user.id,
            ConsultationMessage.is_read == False  # noqa: E712
        ).count()
        convos.append(_conversation_summary(cc, unread))

    messages = c.messages.order_by(ConsultationMessage.created_at.asc()).all()
    msgs = [m.to_dict(current_user.id) for m in messages]
    peer = _peer(c)

    # Mark incoming as read
    ConsultationMessage.query.filter(
        ConsultationMessage.consultation_id == c.id,
        ConsultationMessage.sender_id != current_user.id,
        ConsultationMessage.is_read == False  # noqa: E712
    ).update({'is_read': True, 'read_at': datetime.utcnow()})
    db.session.commit()

    return render_template(
        'chat/index.html',
        conversations=convos,
        active_id=c.id,
        active_consultation=c,
        active_peer=peer,
        active_messages=msgs,
    )


@chat_bp.route('/<int:consultation_id>/messages')
@login_required
def fetch_messages(consultation_id):
    """Polling endpoint: return messages newer than ?after=<id>."""
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    after = request.args.get('after', 0, type=int)
    q = ConsultationMessage.query.filter(
        ConsultationMessage.consultation_id == c.id,
        ConsultationMessage.id > after
    ).order_by(ConsultationMessage.created_at.asc())
    new_msgs = q.all()

    # Auto-mark fetched (incoming) as read
    ids_to_mark = [m.id for m in new_msgs if m.sender_id != current_user.id and not m.is_read]
    if ids_to_mark:
        ConsultationMessage.query.filter(
            ConsultationMessage.id.in_(ids_to_mark)
        ).update({'is_read': True, 'read_at': datetime.utcnow()}, synchronize_session=False)
        db.session.commit()

    # Also include any updates (edits/deletes/reactions/read receipts) on existing messages
    # Strategy: return last 50 messages dict so client can refresh in place.
    recent = ConsultationMessage.query.filter_by(
        consultation_id=c.id
    ).order_by(ConsultationMessage.created_at.desc()).limit(50).all()
    recent.reverse()

    # Typing status of peer
    peer = _peer(c)
    typing = False
    if peer:
        ts = TYPING.get((c.id, peer.id))
        if ts and (time.time() - ts) < TYPING_TTL:
            typing = True

    return jsonify({
        'new_messages': [m.to_dict(current_user.id) for m in new_msgs],
        'recent': [m.to_dict(current_user.id) for m in recent],
        'peer_typing': typing,
        'server_time': datetime.utcnow().isoformat(),
    })


@chat_bp.route('/<int:consultation_id>/send', methods=['POST'])
@login_required
def send_message(consultation_id):
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)

    content = (request.form.get('content') or '').strip()
    reply_to_id = request.form.get('reply_to_id', type=int)
    upload = request.files.get('file')

    if not content and not upload:
        return jsonify({'error': 'empty'}), 400

    msg_type = 'text'
    file_url = file_name = file_mime = None
    file_size = None
    duration = request.form.get('duration', type=float)

    if upload and upload.filename:
        original = upload.filename
        client_mime = upload.mimetype or ''
        e = _upload_ext(original, client_mime)
        if not e:
            return jsonify({'error': 'نوع الملف غير مسموح'}), 400
        mime = mimetypes.guess_type(f'f.{e}')[0] or 'application/octet-stream'
        if e in ('webm', 'ogg') and client_mime.startswith('audio/'):
            mime = client_mime.split(';')[0]
        msg_type = _detect_type(f'f.{e}', mime)
        # Voice recordings
        if request.form.get('is_voice') == '1':
            msg_type = 'audio'

        # Store OUTSIDE static folder for access control
        upload_dir = os.path.join(_chat_storage_root(), str(c.id))
        os.makedirs(upload_dir, exist_ok=True)

        safe_base = uuid.uuid4().hex
        safe_name = f"{safe_base}.{e}"
        path = os.path.join(upload_dir, safe_name)
        upload.save(path)

        size = os.path.getsize(path)
        if size > MAX_BYTES:
            os.remove(path)
            return jsonify({'error': 'الملف أكبر من 25 ميجابايت'}), 400

        file_size = size
        file_mime = mime
        file_name = _display_name(original) or safe_name
        # Authenticated download URL (NOT public /static)
        file_url = url_for('chat.download_file', consultation_id=c.id, filename=safe_name)

    # Validate reply_to_id belongs to SAME consultation (prevent IDOR)
    valid_reply_id = None
    if reply_to_id:
        parent = ConsultationMessage.query.get(reply_to_id)
        if parent and parent.consultation_id == c.id:
            valid_reply_id = parent.id

    content = content[:5000]

    sender_type = 'consultant' if current_user.is_consultant else (
        'admin' if current_user.is_admin else 'client'
    )

    m = ConsultationMessage(
        consultation_id=c.id,
        sender_id=current_user.id,
        sender_type=sender_type,
        content=content if content else '',
        message_type=msg_type,
        file_url=file_url,
        file_name=file_name,
        file_size=file_size,
        file_mime=file_mime,
        duration=duration,
        reply_to_id=valid_reply_id,
        is_ai=False,
        is_read=False,
    )
    db.session.add(m)
    c.updated_at = datetime.utcnow()
    db.session.commit()

    # Clear typing for sender
    TYPING.pop((c.id, current_user.id), None)

    return jsonify({'ok': True, 'message': m.to_dict(current_user.id)})


@chat_bp.route('/<int:consultation_id>/file/<path:filename>')
@login_required
def download_file(consultation_id, filename):
    """Authenticated download of a chat-uploaded file."""
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    # Strip any path components — only allow the basename to prevent traversal
    safe = os.path.basename(filename)
    folder = os.path.join(_chat_storage_root(), str(consultation_id))
    full = os.path.join(folder, safe)
    if not os.path.isfile(full):
        abort(404)
    # only media is shown inside the browser; anything else is downloaded
    response = send_from_directory(folder, safe, as_attachment=_ext(safe) not in INLINE_EXT)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Content-Security-Policy'] = "default-src 'none'; sandbox"
    return response


@chat_bp.route('/<int:consultation_id>/typing', methods=['POST'])
@login_required
def typing(consultation_id):
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    TYPING[(c.id, current_user.id)] = time.time()
    return jsonify({'ok': True})


@chat_bp.route('/message/<int:msg_id>/react', methods=['POST'])
@login_required
def react(msg_id):
    m = ConsultationMessage.query.get_or_404(msg_id)
    c = m.consultation
    if not _can_access(c):
        abort(403)
    emoji = (request.form.get('emoji') or '').strip()[:8]
    if not emoji or any(ch in '<>&"\'=/' or ch.isascii() for ch in emoji):
        return jsonify({'error': 'no emoji'}), 400
    try:
        data = json.loads(m.reactions) if m.reactions else {}
    except Exception:
        data = {}

    users = data.get(emoji, [])
    if current_user.id in users:
        users.remove(current_user.id)
    else:
        # Remove this user from any other emoji first (one reaction per user)
        for k in list(data.keys()):
            if current_user.id in data[k]:
                data[k].remove(current_user.id)
                if not data[k]:
                    del data[k]
        users.append(current_user.id)
    if users:
        data[emoji] = users
    elif emoji in data:
        del data[emoji]
    m.reactions = json.dumps(data)
    db.session.commit()
    return jsonify({'ok': True, 'reactions': data})


@chat_bp.route('/message/<int:msg_id>/delete', methods=['POST'])
@login_required
def delete_message(msg_id):
    m = ConsultationMessage.query.get_or_404(msg_id)
    if not current_user.is_admin and (m.sender_id != current_user.id or not _can_access(m.consultation)):
        abort(403)
    m.is_deleted = True
    m.content = None
    m.file_url = None
    m.file_name = None
    db.session.commit()
    return jsonify({'ok': True})


@chat_bp.route('/message/<int:msg_id>/edit', methods=['POST'])
@login_required
def edit_message(msg_id):
    m = ConsultationMessage.query.get_or_404(msg_id)
    if m.sender_id != current_user.id or not _can_access(m.consultation):
        abort(403)
    if m.is_deleted or m.message_type != 'text':
        return jsonify({'error': 'only text editable'}), 400
    new_content = (request.form.get('content') or '').strip()[:5000]
    if not new_content:
        return jsonify({'error': 'empty'}), 400
    m.content = new_content
    m.edited_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'ok': True, 'message': m.to_dict(current_user.id)})


@chat_bp.route('/message/<int:msg_id>/pin', methods=['POST'])
@login_required
def pin_message(msg_id):
    m = ConsultationMessage.query.get_or_404(msg_id)
    if not _can_access(m.consultation):
        abort(403)
    m.is_pinned = not bool(m.is_pinned)
    db.session.commit()
    return jsonify({'ok': True, 'is_pinned': m.is_pinned})


@chat_bp.route('/<int:consultation_id>/smart-replies')
@login_required
def smart_replies(consultation_id):
    """Suggest 3 quick replies based on the last incoming message.
    Uses simple heuristics + canned suggestions (works without API key).
    """
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    last = ConsultationMessage.query.filter(
        ConsultationMessage.consultation_id == c.id,
        ConsultationMessage.sender_id != current_user.id,
        ConsultationMessage.is_deleted == False  # noqa: E712
    ).order_by(ConsultationMessage.created_at.desc()).first()

    is_consultant = current_user.is_consultant
    suggestions = []
    if not last:
        suggestions = (
            ['مرحباً، كيف يمكنني مساعدتك؟', 'أخبرني بمزيد من التفاصيل', 'حسناً']
            if is_consultant else
            ['شكراً جزيلاً', 'متى يمكننا الاجتماع؟', 'هل يمكنك توضيح أكثر؟']
        )
    else:
        text = (last.content or '').lower()
        # Simple intent detection (Arabic + English)
        if any(k in text for k in ['شكر', 'thank', 'thx']):
            suggestions = ['العفو، في الخدمة دائماً', 'لا شكر على واجب', 'أهلاً بك في أي وقت']
        elif any(k in text for k in ['موعد', 'متى', 'when', 'schedule', 'appointment']):
            suggestions = ['غداً الساعة 10 صباحاً مناسب', 'هل يناسبك بعد ساعة؟', 'أرسل لي وقتاً مناسباً لك']
        elif any(k in text for k in ['ملف', 'وثيقة', 'document', 'file', 'pdf']):
            suggestions = ['أرسل الملف الآن', 'هل يمكنك إعادة إرساله بصيغة PDF؟', 'استلمت الملف، سأراجعه']
        elif any(k in text for k in ['؟', '?', 'كيف', 'how', 'what', 'ماذا']):
            suggestions = ['دعني أوضح لك...', 'سؤال ممتاز، الإجابة هي...', 'أحتاج بعض الوقت للرد']
        elif any(k in text for k in ['عاجل', 'urgent', 'مستعجل']):
            suggestions = ['سأتواصل معك خلال ساعة', 'فهمت، الأمر عاجل', 'أعطني 10 دقائق للمراجعة']
        elif any(k in text for k in ['hello', 'hi', 'مرحبا', 'السلام', 'اهلا']):
            suggestions = ['مرحباً وأهلاً بك', 'السلام عليكم، تفضل', 'كيف يمكنني خدمتك اليوم؟']
        else:
            suggestions = (
                ['تم استلام رسالتك', 'سأراجع وأعود إليك', 'هل تحتاج معلومات إضافية؟']
                if is_consultant else
                ['شكراً لك', 'حسناً، أوافق', 'هل يمكنك التوضيح أكثر؟']
            )
    return jsonify({'suggestions': suggestions[:3]})


@chat_bp.route('/<int:consultation_id>/search')
@login_required
def search(consultation_id):
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    q = (request.args.get('q') or '').strip()
    if not q:
        return jsonify({'results': []})
    results = ConsultationMessage.query.filter(
        ConsultationMessage.consultation_id == c.id,
        ConsultationMessage.is_deleted == False,  # noqa: E712
        ConsultationMessage.content.ilike(f'%{q}%')
    ).order_by(ConsultationMessage.created_at.desc()).limit(50).all()
    return jsonify({'results': [m.to_dict(current_user.id) for m in results]})


# ============================================================
# GROUP CHAT — create, join via invite link, info, leave
# ============================================================
import secrets as _secrets
from ...models.consultation import ConsultationParticipant


def _ensure_participants_for_legacy(c):
    """Backfill participants table for legacy 1-1 consultations on demand."""
    if c.is_group:
        return
    existing_ids = {p.user_id for p in c.participants}
    for uid in (c.client_id, c.consultant_id):
        if uid and uid not in existing_ids:
            db.session.add(ConsultationParticipant(consultation_id=c.id, user_id=uid))
    db.session.commit()


@chat_bp.route('/groups/new', methods=['POST'])
@login_required
def create_group():
    name = (request.form.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'الاسم مطلوب'}), 400
    member_ids = request.form.getlist('members[]') or request.form.getlist('members')
    try:
        member_ids = [int(x) for x in member_ids if x]
    except ValueError:
        member_ids = []
    g = Consultation(
        client_id=current_user.id,  # use creator as nominal client to satisfy NOT NULL
        consultant_id=None,
        is_group=True,
        group_name=name[:120],
        group_description=(request.form.get('description') or '').strip()[:500] or None,
        invite_token=_secrets.token_urlsafe(16),
        created_by=current_user.id,
        status='active',
        title=name[:200],
    )
    db.session.add(g)
    db.session.flush()
    db.session.add(ConsultationParticipant(consultation_id=g.id, user_id=current_user.id, role='admin'))
    allowed = {u.id for u in _visible_users().all()}
    for uid in set(member_ids):
        if uid in allowed:
            db.session.add(ConsultationParticipant(consultation_id=g.id, user_id=uid))
    db.session.commit()
    return jsonify({'ok': True, 'id': g.id, 'invite_token': g.invite_token, 'redirect': url_for('chat.index') + '?c=' + str(g.id)})


@chat_bp.route('/g/<token>')
@login_required
def join_via_link(token):
    g = Consultation.query.filter_by(invite_token=token, is_group=True).first_or_404()
    existing = ConsultationParticipant.query.filter_by(consultation_id=g.id, user_id=current_user.id).first()
    if not existing:
        db.session.add(ConsultationParticipant(consultation_id=g.id, user_id=current_user.id))
        db.session.commit()
    return redirect(url_for('chat.index') + '?c=' + str(g.id))


@chat_bp.route('/<int:consultation_id>/group/info')
@login_required
def group_info(consultation_id):
    g = Consultation.query.get_or_404(consultation_id)
    if not _can_access(g):
        abort(403)
    if not g.is_group:
        return jsonify({'is_group': False})
    parts = [{
        'id': p.user.id,
        'name': p.user.name,
        'role': p.role,
        'avatar': p.user.avatar,
        'is_creator': p.user_id == g.created_by,
    } for p in g.participants]
    invite_url = request.host_url.rstrip('/') + url_for('chat.join_via_link', token=g.invite_token)
    return jsonify({
        'is_group': True,
        'name': g.group_name,
        'description': g.group_description,
        'avatar': g.group_avatar,
        'created_by': g.created_by,
        'invite_token': g.invite_token,
        'invite_url': invite_url,
        'invite_qr': 'data:image/svg+xml;base64,' + base64.b64encode(str(qr_svg(invite_url)).encode()).decode(),
        'participants': parts,
        'member_count': len(parts),
    })


@chat_bp.route('/<int:consultation_id>/group/leave', methods=['POST'])
@login_required
def leave_group(consultation_id):
    g = Consultation.query.get_or_404(consultation_id)
    if not g.is_group:
        return jsonify({'error': 'ليس مجموعة'}), 400
    p = ConsultationParticipant.query.filter_by(consultation_id=g.id, user_id=current_user.id).first()
    if p:
        db.session.delete(p)
        db.session.commit()
    return jsonify({'ok': True, 'redirect': url_for('chat.index')})


@chat_bp.route('/<int:consultation_id>/group/update', methods=['POST'])
@login_required
def update_group(consultation_id):
    g = Consultation.query.get_or_404(consultation_id)
    if not g.is_group or g.created_by != current_user.id:
        abort(403)
    name = (request.form.get('name') or '').strip()
    desc = (request.form.get('description') or '').strip()
    if name:
        g.group_name = name[:120]
        g.title = name[:200]
    g.group_description = desc[:500] or None
    db.session.commit()
    return jsonify({'ok': True})


@chat_bp.route('/<int:consultation_id>/group/regen-link', methods=['POST'])
@login_required
def regen_link(consultation_id):
    g = Consultation.query.get_or_404(consultation_id)
    if not g.is_group or g.created_by != current_user.id:
        abort(403)
    g.invite_token = _secrets.token_urlsafe(16)
    db.session.commit()
    invite_url = request.host_url.rstrip('/') + url_for('chat.join_via_link', token=g.invite_token)
    return jsonify({'ok': True, 'invite_url': invite_url, 'invite_token': g.invite_token})


def _visible_users():
    """Who the current user may see and add to a group: everyone for an admin;
    otherwise approved consultants and people who already share a conversation."""
    from ...models.consultation import ConsultationParticipant
    query = User.query.filter(User.id != current_user.id, User.is_active == True)  # noqa: E712
    if current_user.is_admin:
        return query
    ids = {u.id for u in User.query.filter_by(role='consultant', is_approved=True).all()}
    for c in _user_conversations():
        ids.update((c.client_id, c.consultant_id))
        ids.update(p.user_id for p in ConsultationParticipant.query.filter_by(consultation_id=c.id).all())
    ids.discard(None)
    return query.filter(User.id.in_(ids))


@chat_bp.route('/contacts')
@login_required
def contacts():
    """List potential members for group creation."""
    q = (request.args.get('q') or '').strip()
    qry = _visible_users()
    if q:
        like = f'%{q}%'
        by_name = User.name.like(like)
        qry = qry.filter(db.or_(by_name, User.email.like(like)) if current_user.is_admin else by_name)
    users = qry.order_by(User.name).limit(50).all()
    return jsonify({'contacts': [{'id': u.id, 'name': u.name, 'email': u.email if current_user.is_admin else '', 'avatar': u.avatar, 'role': u.role} for u in users]})


# ============================================================
# ⭐ STARRED MESSAGES, ➡️ FORWARD, 📊 INSIGHTS, 🔇 PREFS, 🤖 AI TOOLS
# ============================================================
from ...models.starred import StarredMessage, ConversationPref


def _get_pref(consultation_id):
    p = ConversationPref.query.filter_by(
        user_id=current_user.id, consultation_id=consultation_id
    ).first()
    if not p:
        p = ConversationPref(user_id=current_user.id, consultation_id=consultation_id)
        db.session.add(p)
        db.session.commit()
    return p


@chat_bp.route('/message/<int:msg_id>/star', methods=['POST'])
@login_required
def toggle_star(msg_id):
    m = ConsultationMessage.query.get_or_404(msg_id)
    if not _can_access(m.consultation):
        abort(403)
    existing = StarredMessage.query.filter_by(user_id=current_user.id, message_id=msg_id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({'starred': False})
    db.session.add(StarredMessage(user_id=current_user.id, message_id=msg_id))
    db.session.commit()
    return jsonify({'starred': True})


@chat_bp.route('/starred')
@login_required
def starred_list():
    """All messages the current user has starred, across all conversations."""
    rows = db.session.query(ConsultationMessage, Consultation).join(
        StarredMessage, StarredMessage.message_id == ConsultationMessage.id
    ).join(Consultation, Consultation.id == ConsultationMessage.consultation_id).filter(
        StarredMessage.user_id == current_user.id,
        ConsultationMessage.is_deleted == False  # noqa: E712
    ).order_by(StarredMessage.created_at.desc()).limit(100).all()
    out = []
    for m, c in rows:
        if not _can_access(c):  # e.g. a group the user has left
            continue
        d = m.to_dict(current_user.id)
        d['conversation_id'] = c.id
        d['conversation_title'] = (c.group_name or c.title) if c.is_group else c.title
        d['is_group'] = c.is_group
        d['starred'] = True
        out.append(d)
    return jsonify({'items': out})


@chat_bp.route('/message/<int:msg_id>/forward', methods=['POST'])
@login_required
def forward_message(msg_id):
    """Forward a message to one or more conversations the user has access to."""
    m = ConsultationMessage.query.get_or_404(msg_id)
    if m.is_deleted or not _can_access(m.consultation):
        abort(403)
    data = request.get_json(silent=True) or {}
    target_ids = data.get('target_ids') or []
    if not isinstance(target_ids, list) or not target_ids:
        return jsonify({'error': 'no_targets'}), 400
    sent = 0
    for cid in target_ids[:20]:
        try:
            target = Consultation.query.get(int(cid))
        except (TypeError, ValueError):
            continue
        if not target or not _can_access(target):
            continue
        file_url = m.file_url
        if file_url:
            name = os.path.basename(file_url)
            source = os.path.join(_chat_storage_root(), str(m.consultation_id), name)
            if not os.path.isfile(source):
                continue
            folder = os.path.join(_chat_storage_root(), str(target.id))
            os.makedirs(folder, exist_ok=True)
            shutil.copyfile(source, os.path.join(folder, name))
            file_url = url_for('chat.download_file', consultation_id=target.id, filename=name)
        nm = ConsultationMessage(
            consultation_id=target.id,
            sender_id=current_user.id,
            sender_type=current_user.role,
            content=(m.content if m.message_type == 'text' else (m.content or '')),
            message_type=m.message_type,
            file_url=file_url, file_name=m.file_name,
            file_size=m.file_size, file_mime=m.file_mime,
            duration=m.duration,
        )
        db.session.add(nm)
        target.updated_at = datetime.utcnow()
        sent += 1
    db.session.commit()
    return jsonify({'ok': True, 'sent': sent})


@chat_bp.route('/<int:consultation_id>/insights')
@login_required
def insights(consultation_id):
    """Per-conversation analytics: counts, peak hour, response time, types."""
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    msgs = c.messages.filter(ConsultationMessage.is_deleted == False).all()  # noqa: E712
    total = len(msgs)
    by_hour = [0] * 24
    by_type = {'text': 0, 'image': 0, 'video': 0, 'audio': 0, 'file': 0}
    by_sender = {}
    response_deltas = []
    last_other = None
    last_other_time = None
    for m in sorted(msgs, key=lambda x: x.created_at):
        by_hour[m.created_at.hour] += 1
        by_type[m.message_type or 'text'] = by_type.get(m.message_type or 'text', 0) + 1
        sname = 'AI' if m.is_ai else (m.sender.name if m.sender else '?')
        by_sender[sname] = by_sender.get(sname, 0) + 1
        if m.sender_id == current_user.id and last_other_time is not None:
            delta = (m.created_at - last_other_time).total_seconds()
            if 0 < delta < 86400:
                response_deltas.append(delta)
            last_other_time = None
        elif m.sender_id != current_user.id:
            last_other_time = m.created_at
    avg_resp = round(sum(response_deltas) / len(response_deltas)) if response_deltas else 0
    peak_hour = by_hour.index(max(by_hour)) if total else 0
    return jsonify({
        'total': total,
        'by_hour': by_hour,
        'by_type': by_type,
        'by_sender': by_sender,
        'peak_hour': peak_hour,
        'avg_response_seconds': avg_resp,
        'started_at': msgs[0].created_at.isoformat() if msgs else None,
    })


@chat_bp.route('/<int:consultation_id>/prefs', methods=['GET', 'POST'])
@login_required
def prefs(consultation_id):
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    p = _get_pref(consultation_id)
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        if 'is_muted' in data:
            p.is_muted = bool(data['is_muted'])
        if 'is_pinned' in data:
            p.is_pinned = bool(data['is_pinned'])
        if 'wallpaper' in data:
            p.wallpaper = (data.get('wallpaper') or None)
        if 'auto_translate' in data:
            v = data.get('auto_translate')
            p.auto_translate = v if v in ('ar', 'en') else None
        if 'archived' in data:
            p.archived = bool(data['archived'])
        db.session.commit()
    return jsonify({
        'is_muted': bool(p.is_muted),
        'is_pinned': bool(p.is_pinned),
        'wallpaper': p.wallpaper,
        'auto_translate': p.auto_translate,
        'archived': bool(p.archived),
    })


# ----- AI tools (translate / rewrite / suggest reply via OpenAI) -----
AI_UNAVAILABLE = 'خدمة الذكاء الاصطناعي غير متاحة حالياً. تحقق من إعدادات المفتاح والنموذج.'


def _ai_call(messages, max_tokens=300):
    """The model's answer, or None when the provider could not be reached."""
    from ..ai.routes import call_openai
    r = call_openai(messages, max_tokens=max_tokens)
    return r['content'] if r.get('success') else None


@chat_bp.route('/ai/translate', methods=['POST'])
@login_required
def ai_translate():
    data = request.get_json(silent=True) or {}
    text = str(data.get('text') or '')[:2000].strip()
    target = data.get('target', 'en')
    if target not in ('ar', 'en'):
        target = 'en'
    if not text:
        return jsonify({'error': 'empty'}), 400
    target_name = 'Arabic' if target == 'ar' else 'English'
    out = _ai_call([
        {'role': 'system', 'content': f'You are a professional translator. Translate the user message to {target_name}. Reply with ONLY the translation, no preface, no explanation.'},
        {'role': 'user', 'content': text},
    ], max_tokens=400)
    if out is None:
        return jsonify({'error': AI_UNAVAILABLE}), 503
    return jsonify({'translation': out.strip()})


@chat_bp.route('/ai/rewrite', methods=['POST'])
@login_required
def ai_rewrite():
    data = request.get_json(silent=True) or {}
    text = str(data.get('text') or '')[:2000].strip()
    style = data.get('style', 'formal')
    if style not in ('formal', 'friendly', 'concise', 'expand'):
        style = 'formal'
    if not text:
        return jsonify({'error': 'empty'}), 400
    style_map = {
        'formal': 'rewrite in a polite, professional, formal tone',
        'friendly': 'rewrite in a warm, friendly, approachable tone',
        'concise': 'rewrite as concisely as possible while keeping all key info',
        'expand': 'expand with more detail and clarity, but stay on topic',
    }
    out = _ai_call([
        {'role': 'system', 'content': f'You are a writing assistant. {style_map[style]}. Keep the same language as the input. Reply with ONLY the rewritten text.'},
        {'role': 'user', 'content': text},
    ], max_tokens=500)
    if out is None:
        return jsonify({'error': AI_UNAVAILABLE}), 503
    return jsonify({'rewrite': out.strip()})


@chat_bp.route('/<int:consultation_id>/ai/suggest', methods=['POST'])
@login_required
def ai_suggest_reply(consultation_id):
    """AI-generated suggested replies based on real conversation history."""
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    last_msgs = c.messages.filter(
        ConsultationMessage.is_deleted == False  # noqa: E712
    ).order_by(ConsultationMessage.created_at.desc()).limit(8).all()
    if not last_msgs:
        return jsonify({'suggestions': []})
    history = []
    for m in reversed(last_msgs):
        who = 'me' if m.sender_id == current_user.id else (m.sender.name if m.sender else 'Other')
        history.append(f'{who}: {(m.content or "[media]")[:200]}')
    convo = '\n'.join(history)
    out = _ai_call([
        {'role': 'system', 'content': 'You assist a chat user. Given the conversation history, propose 3 short reply options the user could send next. Reply STRICTLY as a JSON array of 3 strings (e.g. ["...","...","..."]). Match the language of the last message. Keep each reply under 80 chars.'},
        {'role': 'user', 'content': convo},
    ], max_tokens=300)
    if out is None:
        return jsonify({'error': AI_UNAVAILABLE}), 503
    suggestions = []
    try:
        import re as _re
        match = _re.search(r'\[.*\]', out, _re.DOTALL)
        if match:
            suggestions = json.loads(match.group())
    except Exception:
        suggestions = []
    if not isinstance(suggestions, list) or not suggestions:
        suggestions = ['شكراً', 'تمام', 'سأتابع معك']
    return jsonify({'suggestions': [str(s)[:120] for s in suggestions[:3]]})


@chat_bp.route('/<int:consultation_id>/summary', methods=['POST'])
@login_required
def ai_summary(consultation_id):
    """AI summary of the entire conversation."""
    c = Consultation.query.get_or_404(consultation_id)
    if not _can_access(c):
        abort(403)
    msgs = c.messages.filter(
        ConsultationMessage.is_deleted == False  # noqa: E712
    ).order_by(ConsultationMessage.created_at.asc()).limit(80).all()
    if not msgs:
        return jsonify({'summary': '—'})
    transcript = []
    for m in msgs:
        who = m.sender.name if m.sender else ('AI' if m.is_ai else '?')
        transcript.append(f'{who}: {(m.content or "[" + (m.message_type or "media") + "]")[:300]}')
    prompt = '\n'.join(transcript)[:6000]
    out = _ai_call([
        {'role': 'system', 'content': 'You are a meeting-notes assistant. Summarize the following chat into: 1) A 2-3 sentence overview, 2) Key points (bullets), 3) Decisions/agreements (if any), 4) Open questions/next steps. Match the dominant language used in the chat (Arabic or English).'},
        {'role': 'user', 'content': prompt},
    ], max_tokens=600)
    if out is None:
        return jsonify({'error': AI_UNAVAILABLE}), 503
    return jsonify({'summary': out.strip()})
