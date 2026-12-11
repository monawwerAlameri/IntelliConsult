import time

from flask import render_template, redirect, url_for, flash, request, make_response, session, current_app
from itsdangerous import BadData, URLSafeTimedSerializer
from markupsafe import Markup
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta

from . import auth_bp
from ...models.user import User
from ...forms import (LoginForm, RegisterClientForm, RegisterConsultantForm,
                      ForgotPasswordForm, ResetPasswordForm)
from ... import db
from ...services import two_factor
from ...services.mailer import MailError, send_mail
from ...utils.web import is_safe_next, safe_referrer


@auth_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('auth.dashboard_redirect'))
    return redirect(url_for('auth.login'))


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('auth.dashboard_redirect'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower().strip()).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            if not user.is_active:
                flash('حسابك موقوف. تواصل مع الإدارة.', 'danger')
                return render_template('auth/login.html', form=form)
            if user.is_consultant and not user.is_approved:
                flash('حسابك قيد المراجعة من قِبل الإدارة.', 'warning')
                return render_template('auth/login.html', form=form)
            return _start_second_step(user, form.remember.data, request.args.get('next'))
        flash('البريد الإلكتروني أو كلمة المرور غير صحيحة.', 'danger')
    return render_template('auth/login.html', form=form)


# ------------------------------------------------------------------
# Two-step verification
# ------------------------------------------------------------------
PENDING_KEY = 'pending_2fa'
PENDING_TTL = 15 * 60


def _finish_login(user, remember, next_page):
    session.pop(PENDING_KEY, None)
    login_user(user, remember=remember)
    user.last_login = datetime.utcnow()
    db.session.commit()
    flash(user.name, 'login_success')
    if is_safe_next(next_page):
        return redirect(next_page)
    return redirect(url_for('auth.dashboard_redirect'))


def _start_second_step(user, remember, next_page):
    if not current_app.config.get('TWO_FACTOR_ENABLED', True):
        return _finish_login(user, remember, next_page)
    session[PENDING_KEY] = {
        'uid': user.id, 'remember': bool(remember), 'ts': int(time.time()),
        'next': next_page if is_safe_next(next_page) else None,
        'pw': user.password_hash[-16:],  # a password change invalidates the pending step
    }
    if two_factor.method_for(user) == 'email' and not two_factor.locked_minutes(user):
        _send_login_code(user)
    return redirect(url_for('auth.verify_2fa'))


def _pending_user():
    data = session.get(PENDING_KEY)
    if not data or time.time() - data.get('ts', 0) > PENDING_TTL:
        session.pop(PENDING_KEY, None)
        return None, None
    user = User.query.get(data['uid'])
    if not user or not user.is_active or user.password_hash[-16:] != data.get('pw'):
        session.pop(PENDING_KEY, None)
        return None, None
    return user, data


def _send_login_code(user):
    if two_factor.resend_wait_seconds(user):
        return  # a valid code was sent moments ago
    code = two_factor.new_email_code(user)
    db.session.commit()
    if user.language == 'en':
        subject, body = 'Your ICMP verification code', (
            f'Your verification code is: {code}\nIt expires in 10 minutes. '
            'If you did not try to sign in, change your password.')
    else:
        subject, body = 'رمز التحقق — منصة ICMP', (
            f'رمز التحقق الخاص بك هو: {code}\nينتهي خلال 10 دقائق. '
            'إذا لم تحاول تسجيل الدخول فغيّر كلمة مرورك.')
    try:
        if send_mail(user.email, subject, body) == 'outbox':
            flash('وضع التطوير: البريد غير مضبوط، ستجد الرمز في مجلد instance/outbox وفي نافذة الخادم.', 'info')
        else:
            flash('أرسلنا رمز التحقق إلى بريدك الإلكتروني.', 'info')
    except MailError as e:
        current_app.logger.error('Failed to send 2FA code to %s: %s', user.email, e)
        user.otp_hash = None
        user.otp_expires_at = None
        user.otp_sent_at = None
        db.session.commit()
        flash('تعذّر إرسال رمز التحقق. حاول لاحقاً أو تواصل مع الإدارة.', 'danger')


def _mask_email(email):
    name, _, domain = email.partition('@')
    return f'{name[:2]}***@{domain}'


@auth_bp.route('/verify-2fa', methods=['GET', 'POST'])
def verify_2fa():
    user, data = _pending_user()
    if not user:
        flash('انتهت مهلة التحقق، سجّل الدخول من جديد.', 'warning')
        return redirect(url_for('auth.login'))
    if request.method == 'POST':
        ok = two_factor.verify(user, request.form.get('code', ''))
        db.session.commit()
        if ok:
            return _finish_login(user, data['remember'], data['next'])
        if not two_factor.locked_minutes(user):
            flash('الرمز غير صحيح أو منتهي الصلاحية.', 'danger')
    return render_template('auth/verify_2fa.html', method=two_factor.method_for(user),
                           masked_email=_mask_email(user.email),
                           wait=two_factor.resend_wait_seconds(user),
                           locked=two_factor.locked_minutes(user))


@auth_bp.route('/verify-2fa/resend', methods=['POST'])
def resend_2fa():
    user, _ = _pending_user()
    if not user:
        return redirect(url_for('auth.login'))
    if two_factor.method_for(user) == 'email' and not two_factor.locked_minutes(user):
        if two_factor.resend_wait_seconds(user):
            flash('انتظر دقيقة قبل طلب رمز جديد.', 'warning')
        else:
            _send_login_code(user)
    return redirect(url_for('auth.verify_2fa'))


@auth_bp.route('/security', methods=['GET'])
@login_required
def security():
    secret = session.get('totp_setup')
    qr = None
    if secret:
        qr = Markup(two_factor.qr_svg(two_factor.totp_uri(secret, current_user.email)))
    return render_template('auth/security.html', method=two_factor.method_for(current_user),
                           secret=secret, qr=qr, codes=None,
                           enabled=current_app.config.get('TWO_FACTOR_ENABLED', True))


def _password_ok():
    if check_password_hash(current_user.password_hash, request.form.get('password') or ''):
        return True
    flash('كلمة المرور الحالية غير صحيحة.', 'danger')
    return False


def _show_codes(codes):
    return render_template('auth/security.html', method='totp', secret=None, qr=None, codes=codes,
                           enabled=current_app.config.get('TWO_FACTOR_ENABLED', True))


@auth_bp.route('/security/totp/start', methods=['POST'])
@login_required
def totp_start():
    if _password_ok():
        session['totp_setup'] = two_factor.new_totp_secret()
    return redirect(url_for('auth.security'))


@auth_bp.route('/security/totp/confirm', methods=['POST'])
@login_required
def totp_confirm():
    secret = session.get('totp_setup')
    code = (request.form.get('code') or '').replace(' ', '')
    step = two_factor.match_totp(secret, code) if secret and code.isascii() else None
    if step is None:
        flash('الرمز غير صحيح. تأكد من وقت هاتفك وأعد المحاولة.', 'danger')
        return redirect(url_for('auth.security'))
    current_user.two_factor_method = 'totp'
    current_user.totp_secret = secret
    current_user.totp_last_step = step
    codes = two_factor.new_recovery_codes(current_user)
    db.session.commit()
    session.pop('totp_setup', None)
    return _show_codes(codes)


@auth_bp.route('/security/recovery-codes', methods=['POST'])
@login_required
def new_recovery_codes():
    if two_factor.method_for(current_user) != 'totp' or not _password_ok():
        return redirect(url_for('auth.security'))
    codes = two_factor.new_recovery_codes(current_user)
    db.session.commit()
    return _show_codes(codes)


@auth_bp.route('/security/email', methods=['POST'])
@login_required
def use_email_codes():
    session.pop('totp_setup', None)
    if _password_ok():
        two_factor.reset(current_user)
        db.session.commit()
        flash('التحقق بخطوتين أصبح عبر البريد الإلكتروني.', 'success')
    return redirect(url_for('auth.security'))


# ------------------------------------------------------------------
# Password reset
# ------------------------------------------------------------------
def _serializer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='password-reset')


def _reset_link(token):
    path = url_for('auth.reset_password', token=token)
    base = current_app.config.get('APP_BASE_URL')
    if base:
        return base + path
    # never trust the Host header in production: it can be forged to steal the token
    if current_app.debug:
        return url_for('auth.reset_password', token=token, _external=True)
    return None


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('auth.dashboard_redirect'))
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower().strip()).first()
        recently = user and user.reset_sent_at and datetime.utcnow() - user.reset_sent_at < timedelta(minutes=2)
        if user and user.is_active and not recently:
            link = _reset_link(_serializer().dumps([user.id, user.password_hash[-16:]]))
            if link:
                user.reset_sent_at = datetime.utcnow()
                db.session.commit()
                try:
                    send_mail(user.email, 'إعادة تعيين كلمة المرور — ICMP / Password reset',
                              f'لإعادة تعيين كلمة المرور (الرابط صالح 30 دقيقة):\n'
                              f'Reset your password (valid for 30 minutes):\n\n{link}')
                except MailError:
                    pass  # already logged; do not reveal whether the account exists
            else:
                current_app.logger.error('Set APP_BASE_URL in .env to enable password reset e-mails')
        flash('إذا كان البريد مسجلاً فستصلك رسالة خلال دقائق.', 'info')
        return redirect(url_for('auth.login'))
    return render_template('auth/forgot_password.html', form=form)


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        uid, fingerprint = _serializer().loads(token, max_age=30 * 60)
        user = User.query.get(uid)
    except (BadData, ValueError, TypeError):
        user = None
    if not user or user.password_hash[-16:] != fingerprint:
        flash('رابط إعادة التعيين غير صالح أو منتهي.', 'danger')
        return redirect(url_for('auth.forgot_password'))
    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.password_hash = generate_password_hash(form.password.data)
        db.session.commit()
        flash('تم تعيين كلمة المرور الجديدة. سجّل الدخول.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/reset_password.html', form=form)


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('تم تسجيل الخروج بنجاح.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/register/client', methods=['GET', 'POST'])
def register_client():
    if current_user.is_authenticated:
        return redirect(url_for('auth.dashboard_redirect'))
    form = RegisterClientForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data.lower()).first():
            flash('هذا البريد الإلكتروني مسجل مسبقاً.', 'danger')
            return render_template('auth/register_client.html', form=form)
        user = User(
            name=form.name.data,
            email=form.email.data.lower().strip(),
            password_hash=generate_password_hash(form.password.data),
            phone=form.phone.data,
            role='client',
            is_active=True,
            is_approved=True
        )
        db.session.add(user)
        db.session.commit()
        flash(user.name, 'register_success')
        return _start_second_step(user, False, None)
    return render_template('auth/register_client.html', form=form)


@auth_bp.route('/register/consultant', methods=['GET', 'POST'])
def register_consultant():
    if current_user.is_authenticated:
        return redirect(url_for('auth.dashboard_redirect'))
    form = RegisterConsultantForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data.lower()).first():
            flash('هذا البريد الإلكتروني مسجل مسبقاً.', 'danger')
            return render_template('auth/register_consultant.html', form=form)
        user = User(
            name=form.name.data,
            email=form.email.data.lower().strip(),
            password_hash=generate_password_hash(form.password.data),
            phone=form.phone.data,
            role='consultant',
            specialty=form.specialty.data,
            bio=form.bio.data,
            years_experience=form.years_experience.data or 0,
            hourly_rate=form.hourly_rate.data or 0.0,
            is_active=True,
            is_approved=False
        )
        db.session.add(user)
        db.session.commit()
        flash('تم إرسال طلبك! سيتم مراجعته من قِبل الإدارة.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register_consultant.html', form=form)


@auth_bp.route('/dashboard-redirect')
@login_required
def dashboard_redirect():
    if current_user.is_admin:
        return redirect(url_for('admin.dashboard'))
    elif current_user.is_consultant:
        return redirect(url_for('consultant.dashboard'))
    else:
        return redirect(url_for('client.dashboard'))


@auth_bp.route('/set-language/<lang>')
def set_language(lang):
    if lang not in ['ar', 'en']:
        lang = 'ar'
    response = make_response(redirect(safe_referrer(request, url_for('auth.login'))))
    response.set_cookie('lang', lang, max_age=60 * 60 * 24 * 365, samesite='Lax')
    return response


import os as _os
import uuid as _uuid


@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        # Avatar upload
        f = request.files.get('avatar')
        if f and f.filename:
            ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else 'png'
            if ext in {'png', 'jpg', 'jpeg', 'webp', 'gif'}:
                from flask import current_app
                avatars_dir = _os.path.join(current_app.root_path, 'static', 'uploads', 'avatars')
                _os.makedirs(avatars_dir, exist_ok=True)
                fname = f"{_uuid.uuid4().hex}.{ext}"
                f.save(_os.path.join(avatars_dir, fname))
                current_user.avatar = url_for('static', filename=f'uploads/avatars/{fname}')
        name = (request.form.get('name') or '').strip()
        if name:
            current_user.name = name[:120]
        current_user.phone = (request.form.get('phone') or '').strip()[:30] or None
        current_user.bio = (request.form.get('bio') or '').strip()[:500] or None
        if current_user.is_consultant:
            current_user.specialty = (request.form.get('specialty') or '').strip()[:120] or None
            try:
                current_user.years_experience = int(request.form.get('years_experience') or 0)
            except ValueError:
                pass
            try:
                current_user.hourly_rate = float(request.form.get('hourly_rate') or 0)
            except ValueError:
                pass
        lang = request.form.get('language')
        if lang in ('ar', 'en'):
            current_user.language = lang
        db.session.commit()
        flash('تم حفظ التغييرات بنجاح' if current_user.language == 'ar' else 'Profile updated successfully', 'success')
        return redirect(url_for('auth.profile'))
    return render_template('auth/profile.html')


@auth_bp.route('/update-avatar', methods=['POST'])
@login_required
def update_avatar():
    from flask import current_app, jsonify

    if request.form.get('remove_avatar') == '1':
        old = current_user.avatar
        current_user.avatar = None
        db.session.commit()
        if old and 'uploads/avatars/' in old:
            try:
                old_path = _os.path.join(current_app.root_path, 'static', old.split('/static/')[-1])
                if _os.path.isfile(old_path):
                    _os.remove(old_path)
            except Exception:
                pass
        return jsonify({'ok': True, 'avatar': None})

    f = request.files.get('avatar')
    if not f or not f.filename:
        return jsonify({'error': 'no file'}), 400
    ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else 'jpg'
    if ext not in {'png', 'jpg', 'jpeg', 'webp', 'gif'}:
        return jsonify({'error': 'invalid type'}), 400
    data = f.read()
    if len(data) > 5 * 1024 * 1024:
        return jsonify({'error': 'too large'}), 400
    avatars_dir = _os.path.join(current_app.root_path, 'static', 'uploads', 'avatars')
    _os.makedirs(avatars_dir, exist_ok=True)
    fname = f"{_uuid.uuid4().hex}.{ext}"
    with open(_os.path.join(avatars_dir, fname), 'wb') as fh:
        fh.write(data)
    old = current_user.avatar
    current_user.avatar = url_for('static', filename=f'uploads/avatars/{fname}')
    db.session.commit()
    if old and 'uploads/avatars/' in old:
        try:
            old_path = _os.path.join(current_app.root_path, 'static', old.split('/static/')[-1])
            if _os.path.isfile(old_path):
                _os.remove(old_path)
        except Exception:
            pass
    return jsonify({'ok': True, 'avatar': current_user.avatar})


@auth_bp.route('/change-password', methods=['POST'])
@login_required
def change_password():
    cur = request.form.get('current_password') or ''
    new = request.form.get('new_password') or ''
    conf = request.form.get('confirm_password') or ''
    if not check_password_hash(current_user.password_hash, cur):
        flash('كلمة المرور الحالية غير صحيحة' if current_user.language == 'ar' else 'Current password is incorrect', 'danger')
    elif new != conf:
        flash('كلمتا المرور غير متطابقتين' if current_user.language == 'ar' else 'Passwords do not match', 'danger')
    elif len(new) < 8:
        flash('كلمة المرور قصيرة جداً (8 أحرف على الأقل)' if current_user.language == 'ar' else 'Password too short', 'danger')
    else:
        current_user.password_hash = generate_password_hash(new)
        db.session.commit()
        flash('تم تحديث كلمة المرور' if current_user.language == 'ar' else 'Password updated', 'success')
    return redirect(url_for('auth.profile'))
