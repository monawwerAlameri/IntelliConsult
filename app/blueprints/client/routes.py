import io
from flask import render_template, redirect, url_for, flash, request, jsonify, abort, send_file
from flask_login import login_required, current_user
from datetime import datetime, timedelta

from . import client_bp
from ...models.user import User
from ...models.consultation import Consultation, ConsultationMessage
from ...models.appointment import Appointment
from ...forms import ConsultationForm, AppointmentForm
from ...models.report import Report
from ...utils.pdf import generate_report_pdf_bytes
from ... import db


def _own_consultations():
    return current_user.client_consultations.filter(Consultation.is_group.isnot(True))


def client_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'client':
            abort(403)
        return f(*args, **kwargs)
    return decorated


@client_bp.route('/dashboard')
@login_required
@client_required
def dashboard():
    consultations = _own_consultations().order_by(
        Consultation.created_at.desc()).limit(5).all()
    appointments = Appointment.query.filter_by(
        client_id=current_user.id, status='confirmed'
    ).order_by(Appointment.scheduled_at).limit(3).all()
    stats = {
        'total': _own_consultations().count(),
        'active': _own_consultations().filter(
            Consultation.status.in_(['scheduled', 'in_progress', 'urgent'])).count(),
        'completed': _own_consultations().filter_by(status='completed').count(),
        'ai_resolved': _own_consultations().filter_by(status='ai_resolved').count(),
    }
    return render_template('client/dashboard.html',
                           consultations=consultations,
                           appointments=appointments,
                           stats=stats)


@client_bp.route('/new-consultation', methods=['GET', 'POST'])
@login_required
@client_required
def new_consultation():
    form = ConsultationForm()
    if form.validate_on_submit():
        title = form.title.data.strip()
        description = form.description.data.strip()
        c = Consultation(
            client_id=current_user.id,
            title=title,
            description=description,
            category=form.category.data,
            status='pending_triage'
        )
        db.session.add(c)
        db.session.commit()
        flash('تم إنشاء الاستشارة. ستبدأ الآن مرحلة التقييم الذكي.', 'success')
        return redirect(url_for('client.triage', consultation_id=c.id))
    return render_template('client/new_consultation.html', form=form)


@client_bp.route('/triage/<int:consultation_id>')
@login_required
@client_required
def triage(consultation_id):
    c = Consultation.query.filter_by(id=consultation_id, client_id=current_user.id).first_or_404()
    history = c.messages.filter(
        db.or_(ConsultationMessage.is_ai == True, ConsultationMessage.sender_id == current_user.id),  # noqa: E712
        ConsultationMessage.is_deleted.isnot(True)
    ).order_by(ConsultationMessage.id).all()
    return render_template('client/triage.html', consultation=c, history=history)


@client_bp.route('/consultations')
@login_required
@client_required
def consultations():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', '')
    query = _own_consultations()
    if status_filter:
        query = query.filter_by(status=status_filter)
    items = query.order_by(Consultation.created_at.desc()).paginate(page=page, per_page=10)
    return render_template('client/consultations.html', items=items, status_filter=status_filter)


@client_bp.route('/consultation/<int:consultation_id>')
@login_required
@client_required
def consultation_detail(consultation_id):
    c = Consultation.query.filter_by(id=consultation_id, client_id=current_user.id).first_or_404()
    messages = c.messages.filter(ConsultationMessage.is_deleted.isnot(True)).order_by(
        ConsultationMessage.created_at).all()
    return render_template('client/consultation_detail.html', consultation=c, messages=messages)


@client_bp.route('/book-appointment', methods=['GET', 'POST'])
@login_required
@client_required
def book_appointment():
    form = AppointmentForm()
    consultants = User.query.filter_by(role='consultant', is_active=True, is_approved=True).all()
    form.consultant_id.choices = [(c.id, f"{c.name} - {c.specialty}") for c in consultants]
    # an existing consultation (e.g. after AI triage) can be carried into the booking
    existing = None
    consultation_id = request.args.get('consultation_id', type=int)
    if consultation_id:
        existing = Consultation.query.filter_by(id=consultation_id, client_id=current_user.id).first_or_404()
        if existing.appointment or existing.status in ('completed', 'cancelled'):
            existing = None
    if form.validate_on_submit():
        local_now = datetime.utcnow() + timedelta(hours=3)  # Asia/Riyadh
        if form.scheduled_at.data <= local_now:
            flash('اختر موعداً في المستقبل.', 'danger')
        else:
            c = existing
            if not c:
                c = Consultation(client_id=current_user.id,
                                 title=f"جلسة استشارية - {form.scheduled_at.data:%Y-%m-%d}",
                                 category='other')
                db.session.add(c)
            c.consultant_id = form.consultant_id.data
            c.status = 'scheduled'
            db.session.flush()
            db.session.add(Appointment(
                consultation_id=c.id,
                consultant_id=form.consultant_id.data,
                client_id=current_user.id,
                scheduled_at=form.scheduled_at.data,
                duration_minutes=int(form.duration_minutes.data),
                notes=(form.notes.data or '').strip(),
                status='pending'))
            db.session.commit()
            flash('تم حجز موعدك بنجاح! في انتظار تأكيد المستشار.', 'success')
            return redirect(url_for('client.appointments'))
    return render_template('client/book_appointment.html', form=form, consultants=consultants)


@client_bp.route('/appointments')
@login_required
@client_required
def appointments():
    items = Appointment.query.filter_by(client_id=current_user.id).order_by(
        Appointment.scheduled_at.desc()).all()
    return render_template('client/appointments.html', appointments=items)


@client_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@client_required
def profile():
    if request.method == 'POST':
        current_user.name = (request.form.get('name', '').strip()[:120] or current_user.name)
        current_user.phone = request.form.get('phone', '').strip()[:30]
        db.session.commit()
        flash('تم تحديث الملف الشخصي.', 'success')
    return render_template('client/profile.html')


@client_bp.route('/report/<int:report_id>/pdf')
@login_required
@client_required
def download_report(report_id):
    report = Report.query.filter_by(id=report_id, client_id=current_user.id).first_or_404()
    return send_file(io.BytesIO(generate_report_pdf_bytes(report)), mimetype='application/pdf',
                     as_attachment=True, download_name=f'report_{report.id}.pdf')


@client_bp.route('/reports')
@login_required
@client_required
def reports():
    items = Report.query.filter_by(client_id=current_user.id).order_by(Report.created_at.desc()).all()
    return render_template('client/reports.html', reports=items)
