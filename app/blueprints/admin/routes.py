import csv
import io

from flask import (render_template, redirect, url_for, flash, request, jsonify, abort, send_file,
                   Response, current_app)
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import func

from . import admin_bp
from ..ai.routes import DEFAULT_ENDPOINT, call_openai
from ...models.user import User
from ...models.consultation import Consultation
from ...models.appointment import Appointment
from ...models.payment import Payment
from ...models.report import Report
from ...models.ai_log import AILog
from ...forms import UserEditForm
from ... import db


def _consultations():
    """Real consultations (group chats share the table but are not consultations)."""
    return Consultation.query.filter(Consultation.is_group.isnot(True))

from ...services import two_factor
from ...services.report_delivery import deliver_report
from ...utils.web import safe_referrer
from ...utils.pdf import generate_report_pdf_bytes, generate_table_pdf_bytes


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    now = datetime.utcnow()
    week_ago = now - timedelta(days=7)
    stats = {
        'total_users': User.query.count(),
        'total_clients': User.query.filter_by(role='client').count(),
        'total_consultants': User.query.filter_by(role='consultant').count(),
        'pending_consultants': User.query.filter_by(role='consultant', is_approved=False).count(),
        'total_consultations': _consultations().count(),
        'active_consultations': _consultations().filter(
            Consultation.status.in_(['scheduled', 'in_progress', 'urgent'])).count(),
        'completed_consultations': _consultations().filter_by(status='completed').count(),
        'ai_resolved': _consultations().filter_by(status='ai_resolved').count(),
        'total_appointments': Appointment.query.count(),
        'new_users_week': User.query.filter(User.created_at >= week_ago).count(),
        'new_consultations_week': _consultations().filter(Consultation.created_at >= week_ago).count(),
        'ai_interactions': AILog.query.count(),
        'total_ai_tokens': int(db.session.query(func.sum(AILog.tokens_used)).scalar() or 0),
    }
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_consultations = _consultations().order_by(Consultation.created_at.desc()).limit(5).all()
    ai_logs = AILog.query.order_by(AILog.created_at.desc()).limit(5).all()
    return render_template('admin/dashboard.html',
                           stats=stats,
                           recent_users=recent_users,
                           recent_consultations=recent_consultations,
                           ai_logs=ai_logs)


@admin_bp.route('/users')
@login_required
@admin_required
def users():
    page = request.args.get('page', 1, type=int)
    role = request.args.get('role', '')
    approved = request.args.get('approved', '')
    search = request.args.get('search', '')
    query = User.query
    if role:
        query = query.filter_by(role=role)
    if approved == '0':
        query = query.filter_by(is_approved=False)
    elif approved == '1':
        query = query.filter_by(is_approved=True)
    if search:
        query = query.filter(
            (User.name.ilike(f'%{search}%')) | (User.email.ilike(f'%{search}%')) | (User.phone.ilike(f'%{search}%')))
    users_list = query.order_by(User.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/users.html', users=users_list, role=role, search=search, approved=approved)


@admin_bp.route('/users/new', methods=['POST'])
@login_required
@admin_required
def add_user():
    data = request.form if request.form else (request.get_json() or {})
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    phone = (data.get('phone') or '').strip() or None
    role = data.get('role') or 'client'
    is_active = True if data.get('is_active') in [True, '1', 'true', 'on'] else False
    is_approved = True if (data.get('is_approved') in [True, '1', 'true', 'on'] or role != 'consultant') else False
    specialty = (data.get('specialty') or '').strip() or None
    bio = (data.get('bio') or '').strip() or None
    try:
        hourly_rate = float(data.get('hourly_rate') or 0.0)
    except (ValueError, TypeError):
        hourly_rate = 0.0
    try:
        years_experience = int(data.get('years_experience') or 0)
    except (ValueError, TypeError):
        years_experience = 0

    if not name or not email or not password:
        return jsonify({'ok': False, 'error': 'الاسم والبريد الإلكتروني وكلمة المرور مطلوبة.'}), 400

    if role not in ('client', 'consultant', 'admin'):
        return jsonify({'ok': False, 'error': 'دور غير صالح.'}), 400
    if len(password) < 8:
        return jsonify({'ok': False, 'error': 'كلمة المرور 8 أحرف على الأقل.'}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({'ok': False, 'error': 'البريد الإلكتروني مسجل بالفعل لمستخدم آخر.'}), 400

    from werkzeug.security import generate_password_hash
    user = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
        phone=phone,
        role=role,
        is_active=is_active,
        is_approved=is_approved,
        specialty=specialty,
        bio=bio,
        hourly_rate=hourly_rate,
        years_experience=years_experience
    )
    db.session.add(user)
    db.session.commit()

    return jsonify({
        'ok': True,
        'id': user.id,
        'name': user.name,
        'email': user.email,
        'role': user.role,
        'message': 'تم إنشاء المستخدم بنجاح'
    })


@admin_bp.route('/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    form = UserEditForm(obj=user)
    if form.validate_on_submit():
        new_email = form.email.data.strip().lower()
        if User.query.filter(User.email == new_email, User.id != user.id).first():
            flash('البريد الإلكتروني مستخدم لحساب آخر.', 'danger')
            return render_template('admin/edit_user.html', form=form, user=user)
        if user.id == current_user.id and (form.role.data != 'admin' or not form.is_active.data):
            flash('لا يمكنك إزالة صلاحيتك أو تعطيل حسابك.', 'danger')
            return render_template('admin/edit_user.html', form=form, user=user)
        user.name = form.name.data
        user.email = new_email
        user.phone = form.phone.data
        user.role = form.role.data
        user.is_active = form.is_active.data
        user.is_approved = form.is_approved.data
        db.session.commit()
        flash('تم تحديث بيانات المستخدم.', 'success')
        return redirect(url_for('admin.users'))
    return render_template('admin/edit_user.html', form=form, user=user)


@admin_bp.route('/users/<int:user_id>/reset-2fa', methods=['POST'])
@login_required
@admin_required
def reset_user_2fa(user_id):
    user = User.query.get_or_404(user_id)
    two_factor.reset(user)
    db.session.commit()
    flash(f'تمت إعادة ضبط التحقق بخطوتين لحساب {user.name} (رمز عبر البريد).', 'success')
    return redirect(url_for('admin.edit_user', user_id=user.id))


@admin_bp.route('/users/<int:user_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_consultant(user_id):
    user = User.query.get_or_404(user_id)
    user.is_approved = True
    db.session.commit()
    flash(f'تم اعتماد المستشار {user.name}.', 'success')
    return redirect(url_for('admin.users', role='consultant'))


@admin_bp.route('/users/<int:user_id>/toggle-active', methods=['POST'])
@login_required
@admin_required
def toggle_active(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('لا يمكنك تعطيل حسابك الخاص.', 'danger')
        return redirect(url_for('admin.users'))
    user.is_active = not user.is_active
    db.session.commit()
    status = 'تفعيل' if user.is_active else 'تعطيل'
    flash(f'تم {status} حساب {user.name}.', 'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/consultations')
@login_required
@admin_required
def consultations():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    query = _consultations()
    if status:
        query = query.filter_by(status=status)
    items = query.order_by(Consultation.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/consultations.html', items=items, status=status)


@admin_bp.route('/appointments')
@login_required
@admin_required
def appointments():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    query = Appointment.query
    if status:
        query = query.filter_by(status=status)
    items = query.order_by(Appointment.scheduled_at.desc()).paginate(page=page, per_page=20)
    counts = {
        'total': Appointment.query.count(),
        'pending': Appointment.query.filter_by(status='pending').count(),
        'confirmed': Appointment.query.filter_by(status='confirmed').count(),
        'completed': Appointment.query.filter_by(status='completed').count(),
        'cancelled': Appointment.query.filter_by(status='cancelled').count(),
    }
    return render_template('admin/appointments.html', appointments=items, status=status, counts=counts)


@admin_bp.route('/appointments/<int:appt_id>/action', methods=['POST'])
@login_required
@admin_required
def appointment_action(appt_id):
    appt = Appointment.query.get_or_404(appt_id)
    action = request.form.get('action')
    if action == 'confirm':
        appt.status = 'confirmed'
        if appt.consultation and not appt.consultation.report:
            appt.consultation.status = 'scheduled'
        flash('تم تأكيد الموعد.', 'success')
    elif action == 'cancel':
        appt.status = 'cancelled'
        if appt.consultation and not appt.consultation.report:
            appt.consultation.status = 'cancelled'
        flash('تم إلغاء الموعد.', 'warning')
    elif action == 'complete':
        appt.status = 'completed'
        if appt.consultation:
            appt.consultation.status = 'completed' if appt.consultation.report else 'in_progress'
        flash('تم وضع الموعد كمكتمل.', 'success')
    db.session.commit()
    return redirect(url_for('admin.appointments'))


@admin_bp.route('/analytics')
@login_required
@admin_required
def analytics():
    total_users = User.query.count()
    clients_count = User.query.filter_by(role='client').count()
    consultants_count = User.query.filter_by(role='consultant', is_approved=True).count()
    admins_count = User.query.filter_by(role='admin').count()

    total_consultations = _consultations().count()
    completed_consultations = _consultations().filter_by(status='completed').count()
    active_consultations = _consultations().filter(Consultation.status.in_(['scheduled', 'in_progress', 'urgent'])).count()
    ai_resolved = _consultations().filter_by(status='ai_resolved').count()
    cancelled = _consultations().filter_by(status='cancelled').count()
    pending_triage = _consultations().filter_by(status='pending_triage').count()

    resolution_rate = round((ai_resolved / total_consultations * 100), 1) if total_consultations > 0 else 0
    completion_rate = round((completed_consultations / total_consultations * 100), 1) if total_consultations > 0 else 0

    categories = ['legal', 'financial', 'medical', 'technical', 'business', 'other']
    cat_counts = {cat: _consultations().filter_by(category=cat).count() for cat in categories}

    ai_logs_count = AILog.query.count()
    total_tokens = int(db.session.query(func.sum(AILog.tokens_used)).scalar() or 0)
    flagged_count = AILog.query.filter_by(is_flagged=True).count()
    estimated_cost = round(float(total_tokens) * 0.000002, 3)

    total_appts = Appointment.query.count()
    confirmed_appts = Appointment.query.filter_by(status='confirmed').count()
    completed_appts = Appointment.query.filter_by(status='completed').count()
    pending_appts = Appointment.query.filter_by(status='pending').count()

    top_consultants = User.query.filter_by(role='consultant', is_approved=True).order_by(User.rating.desc(), User.total_consultations.desc()).limit(5).all()

    stats = {
        'total_users': total_users,
        'clients_count': clients_count,
        'consultants_count': consultants_count,
        'admins_count': admins_count,
        'total_consultations': total_consultations,
        'completed_consultations': completed_consultations,
        'active_consultations': active_consultations,
        'ai_resolved': ai_resolved,
        'cancelled': cancelled,
        'pending_triage': pending_triage,
        'resolution_rate': resolution_rate,
        'completion_rate': completion_rate,
        'cat_counts': cat_counts,
        'ai_logs_count': ai_logs_count,
        'total_tokens': total_tokens,
        'flagged_count': flagged_count,
        'estimated_cost': estimated_cost,
        'total_appts': total_appts,
        'confirmed_appts': confirmed_appts,
        'completed_appts': completed_appts,
        'pending_appts': pending_appts,
    }
    return render_template('admin/analytics.html', stats=stats, top_consultants=top_consultants)


@admin_bp.route('/ai-logs')
@login_required
@admin_required
def ai_logs():
    page = request.args.get('page', 1, type=int)
    flagged_param = request.args.get('flagged', '')
    query = AILog.query
    if flagged_param == '1':
        query = query.filter_by(is_flagged=True)
    logs = query.order_by(AILog.created_at.desc()).paginate(page=page, per_page=20)
    total_tokens = int(db.session.query(func.sum(AILog.tokens_used)).scalar() or 0)
    flagged = AILog.query.filter_by(is_flagged=True).count()
    return render_template('admin/ai_logs.html', logs=logs,
                           total_tokens=total_tokens, flagged=flagged, flagged_param=flagged_param)


@admin_bp.route('/reports')
@login_required
@admin_required
def reports():
    page = request.args.get('page', 1, type=int)
    items = Report.query.order_by(Report.created_at.desc()).paginate(page=page, per_page=20)
    payments = Payment.query.order_by(Payment.created_at.desc()).limit(10).all()
    total_revenue = db.session.query(func.sum(Payment.amount)).filter_by(status='paid').scalar() or 0.0
    paid_count = Payment.query.filter_by(status='paid').count()
    pending_count = Payment.query.filter_by(status='pending').count()
    return render_template('admin/reports.html', items=items, payments=payments,
                           total_revenue=total_revenue, paid_count=paid_count, pending_count=pending_count)


@admin_bp.route('/reports/<int:report_id>/pdf')
@login_required
@admin_required
def download_report_pdf(report_id):
    report = Report.query.get_or_404(report_id)
    return send_file(io.BytesIO(generate_report_pdf_bytes(report)), mimetype='application/pdf',
                     as_attachment=True, download_name=f'report_{report.id}.pdf')


@admin_bp.route('/reports/<int:report_id>/send', methods=['POST'])
@login_required
@admin_required
def send_report(report_id):
    ok, message = deliver_report(Report.query.get_or_404(report_id))
    flash(message, 'success' if ok else 'warning')
    return redirect(url_for('admin.reports'))


@admin_bp.route('/api/stats')
@login_required
@admin_required
def api_stats():
    from datetime import date
    days = []
    counts = []
    for i in range(6, -1, -1):  # the last seven days, today included
        day = datetime.utcnow() - timedelta(days=i)
        count = _consultations().filter(
            func.date(Consultation.created_at) == day.date()
        ).count()
        days.append(day.strftime('%a'))
        counts.append(count)
    return jsonify({'days': days, 'counts': counts})


# -------------------------------------------------------------
# Dedicated Approvals Management
# -------------------------------------------------------------
@admin_bp.route('/approvals')
@login_required
@admin_required
def approvals():
    status = request.args.get('status', 'pending')
    query = User.query.filter_by(role='consultant')
    if status == 'pending':
        query = query.filter_by(is_approved=False)
    elif status == 'approved':
        query = query.filter_by(is_approved=True)

    consultants = query.order_by(User.created_at.desc()).all()
    pending_count = User.query.filter_by(role='consultant', is_approved=False).count()
    approved_count = User.query.filter_by(role='consultant', is_approved=True).count()
    return render_template(
        'admin/approvals.html',
        consultants=consultants,
        current_status=status,
        pending_count=pending_count,
        approved_count=approved_count
    )


@admin_bp.route('/approvals/<int:user_id>/<action>', methods=['POST'])
@login_required
@admin_required
def handle_approval(user_id, action):
    user = User.query.get_or_404(user_id)
    if action == 'approve':
        user.is_approved = True
        db.session.commit()
        flash(f'تم اعتماد المستشار {user.name} بنجاح.', 'success')
    elif action == 'reject':
        user.is_approved = False
        db.session.commit()
        flash(f'تم تحديث حالة المستشار {user.name} إلى غير معتمد.', 'warning')
    return redirect(safe_referrer(request, url_for('admin.approvals')))


# -------------------------------------------------------------
# Dedicated AI Pages: Suspicious Activity & Token Analytics
# -------------------------------------------------------------
@admin_bp.route('/ai/suspicious')
@login_required
@admin_required
def ai_suspicious():
    logs = AILog.query.filter_by(is_flagged=True).order_by(AILog.created_at.desc()).all()
    flagged_count = len(logs)
    injection_count = sum(1 for l in logs if l.flag_reason and 'injection' in l.flag_reason.lower())
    unique_flagged_users = len(set(l.user_id for l in logs if l.user_id))
    return render_template(
        'admin/ai_suspicious.html',
        logs=logs,
        flagged_count=flagged_count,
        injection_count=injection_count,
        unique_flagged_users=unique_flagged_users
    )


@admin_bp.route('/ai/suspicious/<int:log_id>/dismiss', methods=['POST'])
@login_required
@admin_required
def dismiss_ai_flag(log_id):
    log = AILog.query.get_or_404(log_id)
    log.is_flagged = False
    log.flag_reason = None
    db.session.commit()
    flash('تم رفع التنبيه الأمني بنجاح.', 'success')
    return redirect(url_for('admin.ai_suspicious'))


@admin_bp.route('/ai/tokens')
@login_required
@admin_required
def ai_tokens():
    all_logs = AILog.query.all()
    total_tokens = sum(l.tokens_used or 0 for l in all_logs)
    total_cost_usd = sum(l.cost_estimate or 0.0 for l in all_logs)
    avg_tokens = round(total_tokens / len(all_logs)) if all_logs else 0
    timed = [l.processing_time_ms for l in all_logs if l.processing_time_ms is not None]
    avg_latency = round(sum(timed) / len(timed)) if timed else 0

    models_dict = {}
    for l in all_logs:
        m = l.model_used or 'default'
        if m not in models_dict:
            models_dict[m] = {'model': m, 'calls': 0, 'tokens': 0, 'cost': 0.0}
        models_dict[m]['calls'] += 1
        models_dict[m]['tokens'] += (l.tokens_used or 0)
        models_dict[m]['cost'] += (l.cost_estimate or 0.0)

    model_breakdown = list(models_dict.values())
    active_models_count = len(model_breakdown) or 1
    return render_template(
        'admin/ai_tokens.html',
        total_tokens=total_tokens,
        total_cost_usd=total_cost_usd,
        avg_tokens_per_call=avg_tokens,
        avg_latency=avg_latency,
        active_models_count=active_models_count,
        model_breakdown=model_breakdown
    )


# -------------------------------------------------------------
# Dedicated AI Models & Settings
# -------------------------------------------------------------
@admin_bp.route('/ai/settings')
@login_required
@admin_required
def ai_settings():
    from ...models.setting import SystemSetting
    current_provider = SystemSetting.get('ai_provider', 'openrouter')
    has_key = bool(SystemSetting.get('ai_api_key') or current_app.config.get('OPENAI_API_KEY'))
    current_endpoint = SystemSetting.get('ai_endpoint') or DEFAULT_ENDPOINT
    current_model = SystemSetting.get('ai_model', 'google/gemini-2.5-flash')
    current_temperature = SystemSetting.get('ai_temperature', '0.7')
    current_max_tokens = int(SystemSetting.get('ai_max_tokens', 1000))
    return render_template(
        'admin/ai_settings.html',
        current_provider=current_provider,
        has_key=has_key,
        current_endpoint=current_endpoint,
        current_model=current_model,
        current_temperature=current_temperature,
        current_max_tokens=current_max_tokens
    )


@admin_bp.route('/ai/settings/save', methods=['POST'])
@login_required
@admin_required
def save_ai_settings():
    from ...models.setting import SystemSetting
    endpoint = request.form.get('ai_endpoint', '').strip()
    provider = request.form.get('ai_provider', 'openrouter')
    if provider == 'openrouter':
        endpoint = DEFAULT_ENDPOINT
    elif not endpoint.startswith('https://') or endpoint == DEFAULT_ENDPOINT:
        flash('أدخل رابط الواجهة (Endpoint) الخاص بالمزود المختار، ويبدأ بـ https://', 'danger')
        return redirect(url_for('admin.ai_settings'))
    key = request.form.get('ai_api_key', '').strip()
    previous = SystemSetting.get('ai_endpoint') or DEFAULT_ENDPOINT
    if not key and endpoint != previous:
        flash('تغيّر المزود، فأدخل مفتاحه الخاص.', 'danger')
        return redirect(url_for('admin.ai_settings'))
    SystemSetting.set('ai_provider', provider)
    SystemSetting.set('ai_endpoint', endpoint)
    if key:  # an empty field keeps the saved key
        SystemSetting.set('ai_api_key', key)
    SystemSetting.set('ai_model', request.form.get('ai_model', '').strip() or 'google/gemini-2.5-flash')
    SystemSetting.set('ai_temperature', request.form.get('ai_temperature', '0.7'))
    SystemSetting.set('ai_max_tokens', request.form.get('ai_max_tokens', '1000'))
    flash('تم حفظ إعدادات الذكاء الاصطناعي بنجاح.', 'success')
    return redirect(url_for('admin.ai_settings'))


@admin_bp.route('/ai/test-connection', methods=['POST'])
@login_required
@admin_required
def test_ai_connection():
    from ...models.setting import SystemSetting
    data = request.get_json(silent=True) or {}
    prompt = str(data.get('prompt') or 'مرحباً، هل النظام متصل؟')[:1000]
    model = str(data.get('model') or '') or None
    key = str(data.get('api_key') or '').strip() or None
    endpoint = str(data.get('endpoint') or '').strip() or None
    saved = SystemSetting.get('ai_endpoint') or DEFAULT_ENDPOINT
    if endpoint and endpoint != saved and not key:
        return jsonify({'ok': False, 'error': 'أدخل مفتاح المزود الجديد لفحصه.'}), 400

    import time
    start = time.time()
    result = call_openai([{'role': 'user', 'content': prompt}], model=model, api_key=key, endpoint=endpoint)
    elapsed_ms = int((time.time() - start) * 1000)

    if result['success']:
        return jsonify({'ok': True, 'content': result['content'], 'model': result['model'],
                        'latency_ms': elapsed_ms})
    return jsonify({'ok': False, 'error': result['error']}), 400


# -------------------------------------------------------------
# Dedicated Revenue Management
# -------------------------------------------------------------
@admin_bp.route('/revenue')
@login_required
@admin_required
def revenue():
    payments = Payment.query.order_by(Payment.created_at.desc()).all()
    successful_payments = [p for p in payments if p.status in ['paid', 'completed']]
    total_revenue = sum(p.amount for p in successful_payments)
    platform_commission = total_revenue * 0.15
    consultant_payouts = total_revenue * 0.85
    return render_template(
        'admin/revenue.html',
        payments=payments,
        total_revenue=total_revenue,
        platform_commission=platform_commission,
        consultant_payouts=consultant_payouts,
        successful_payments_count=len(successful_payments)
    )


# -------------------------------------------------------------
# Dedicated Export Center & Downloads
# -------------------------------------------------------------
@admin_bp.route('/reports/export')
@login_required
@admin_required
def export_center():
    return render_template('admin/export_center.html')


@admin_bp.route('/reports/export/download')
@login_required
@admin_required
def export_data():
    data_type = request.args.get('data_type', 'reports')
    fmt = request.args.get('format', 'csv')
    lang = 'en' if request.cookies.get('lang') == 'en' else 'ar'
    title, filename, headers, rows = _export_table(data_type, lang)

    if fmt == 'json':
        return jsonify([dict(zip(headers, row)) for row in rows])
    if fmt == 'pdf':
        notes = []
        if data_type == 'financial':
            paid = sum(p.amount for p in Payment.query.filter_by(status='paid').all())
            notes.append(f'{"إجمالي المدفوع" if lang == "ar" else "Total paid"}: {paid:,.2f} SAR')
        pdf = generate_table_pdf_bytes(title, headers, rows, lang, notes)
        return send_file(io.BytesIO(pdf), mimetype='application/pdf', as_attachment=True,
                         download_name=f'{filename}.pdf')

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows([[_csv_safe(v) for v in row] for row in rows])
    return Response(output.getvalue().encode('utf-8-sig'), mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment; filename={filename}.csv'})


def _csv_safe(value):
    """Stop spreadsheet programs from running user text as a formula."""
    if isinstance(value, str) and value[:1] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + value
    return value


def _export_table(data_type, lang):
    ar = lang == 'ar'

    def when(d):
        return d.strftime('%Y-%m-%d %H:%M') if d else ''

    if data_type == 'users':
        return ('سجل المستخدمين' if ar else 'Users registry', 'users_registry',
                ['ID', 'Name', 'Email', 'Role', 'Phone', 'Active', 'Approved', 'Created'],
                [[u.id, u.name, u.email, u.role, u.phone or '', u.is_active, u.is_approved, when(u.created_at)]
                 for u in User.query.all()])
    if data_type == 'financial':
        return ('كشف الحساب المالي' if ar else 'Financial statement', 'financial_records',
                ['ID', 'Consultation', 'User', 'Amount', 'Currency', 'Status', 'Method', 'Date'],
                [[p.id, p.consultation_id, p.user.name if p.user else p.user_id, p.amount, p.currency,
                  p.status, p.payment_method or '', when(p.created_at)] for p in Payment.query.all()])
    if data_type == 'ai_logs':
        return ('سجلات الذكاء الاصطناعي' if ar else 'AI logs', 'ai_logs',
                ['ID', 'Message', 'Response', 'Model', 'Tokens', 'Cost', 'Flagged', 'Date'],
                [[l.id, (l.user_message or '')[:100], (l.ai_response or '')[:100], l.model_used,
                  l.tokens_used, l.cost_estimate, l.is_flagged, when(l.created_at)] for l in AILog.query.all()])
    return ('تقارير الاستشارات' if ar else 'Consultation reports', 'consultation_reports',
            ['ID', 'Consultation', 'Title', 'Consultant', 'Client', 'Sent', 'Date'],
            [[r.id, r.consultation_id, r.title, r.consultant.name if r.consultant else '',
              r.client_user.name if r.client_user else '', bool(r.is_sent_to_client), when(r.created_at)]
             for r in Report.query.order_by(Report.created_at.desc()).all()])


# -------------------------------------------------------------
# Dedicated Security & Activity Logs
# -------------------------------------------------------------
@admin_bp.route('/security-logs')
@login_required
@admin_required
def security_logs():
    active_admins = User.query.filter_by(role='admin', is_active=True).all()
    is_ar = request.cookies.get('lang') != 'en'
    now = datetime.utcnow()

    def event(user, title, status, color, icon, when):
        return {'title': title, 'desc': user.email, 'user_name': user.name, 'user_role': user.role,
                'ip': '—', 'device': '—', 'status_label': status, 'status_color': color, 'color': color,
                'icon': icon, 'time': when.strftime('%Y-%m-%d %H:%M'), 'raw_time': when}

    security_events = [
        event(u, 'آخر تسجيل دخول' if is_ar else 'Last sign-in',
              'ناجح' if is_ar else 'Successful', 'success', 'fa-right-to-bracket', u.last_login)
        for u in User.query.filter(User.last_login.isnot(None)).order_by(User.last_login.desc()).limit(20).all()
    ]
    security_events += [
        event(u, 'قفل التحقق بخطوتين بعد محاولات خاطئة' if is_ar else 'Two-step verification locked',
              'مقفل' if is_ar else 'Locked', 'danger', 'fa-lock', u.otp_locked_until)
        for u in User.query.filter(User.otp_locked_until.isnot(None)).all() if u.otp_locked_until > now
    ]
    security_events.sort(key=lambda e: e['raw_time'], reverse=True)
    return render_template(
        'admin/security_logs.html',
        active_admins_count=len(active_admins),
        security_events=security_events
    )


@admin_bp.route('/activity-logs')
@login_required
@admin_required
def activity_logs():
    current_filter = request.args.get('filter', 'all')
    activities = []

    consultations = _consultations().order_by(Consultation.created_at.desc()).limit(15).all()
    for c in consultations:
        if current_filter in ['all', 'consultations']:
            activities.append({
                'title': f'طلب استشارة جديدة #{c.id}',
                'description': f'تم إنشاء استشارة بعنوان «{c.title}» في تصنيف {c.category or "عام"}.',
                'actor': c.client.name if c.client else 'العميل',
                'badge_text': c.status_label,
                'badge_color': 'primary',
                'bg_color': 'linear-gradient(135deg, #6366f1, #8b5cf6)',
                'icon': 'fa-comments',
                'time_ago': c.created_at.strftime('%Y-%m-%d %H:%M') if c.created_at else 'مؤخراً',
                'raw_time': c.created_at or datetime.utcnow()
            })

    users = User.query.order_by(User.created_at.desc()).limit(10).all()
    for u in users:
        if current_filter in ['all', 'users']:
            role_label = 'مستشار' if u.role == 'consultant' else ('عميل' if u.role == 'client' else 'مدير')
            activities.append({
                'title': f'تسجيل حساب مستخدم جديد: {u.name}',
                'description': f'انضم مستخدم جديد إلى المنصة بدور: {role_label} ({u.email}).',
                'actor': u.name,
                'badge_text': 'معتمد' if u.is_approved else 'بانتظار الاعتماد',
                'badge_color': 'success' if u.is_approved else 'warning',
                'bg_color': 'linear-gradient(135deg, #10b981, #059669)',
                'icon': 'fa-user-plus',
                'time_ago': u.created_at.strftime('%Y-%m-%d %H:%M') if u.created_at else 'مؤخراً',
                'raw_time': u.created_at or datetime.utcnow()
            })

    reports = Report.query.order_by(Report.created_at.desc()).limit(10).all()
    for r in reports:
        if current_filter in ['all', 'reports']:
            activities.append({
                'title': f'اعتماد تقرير استشاري #{r.id}',
                'description': f'قام المستشار {r.consultant.name if r.consultant else ""} بإصدار تقرير جلسة بعنوان «{r.title}».',
                'actor': r.consultant.name if r.consultant else 'مستشار',
                'badge_text': 'تقرير معتمد',
                'badge_color': 'info',
                'bg_color': 'linear-gradient(135deg, #ec4899, #f43f5e)',
                'icon': 'fa-file-signature',
                'time_ago': r.created_at.strftime('%Y-%m-%d %H:%M') if r.created_at else 'مؤخراً',
                'raw_time': r.created_at or datetime.utcnow()
            })

    activities.sort(key=lambda x: x['raw_time'], reverse=True)
    return render_template(
        'admin/activity_logs.html',
        activities=activities,
        current_filter=current_filter
    )


