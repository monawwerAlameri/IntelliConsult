import io
import os
from flask import render_template, redirect, url_for, flash, request, send_file, abort
from flask_login import login_required, current_user, logout_user
from datetime import datetime

from . import consultant_bp
from ...models.user import User
from ...models.consultation import Consultation, ConsultationMessage
from ...models.appointment import Appointment, ConsultantAvailability
from ...models.report import Report
from ...forms import ReportForm, AvailabilityForm
from ... import db
from ...services.report_delivery import deliver_report
from ...utils.pdf import generate_report_pdf_bytes


def consultant_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'consultant':
            abort(403)
        if not current_user.is_approved:
            logout_user()  # staying logged in here caused an endless redirect loop
            flash('حسابك قيد المراجعة من قِبل الإدارة.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@consultant_bp.route('/dashboard')
@login_required
@consultant_required
def dashboard():
    appointments = Appointment.query.filter_by(
        consultant_id=current_user.id
    ).order_by(Appointment.scheduled_at).all()
    pending = Appointment.query.filter_by(consultant_id=current_user.id, status='pending').count()
    active_cons = current_user.consultant_consultations.filter(
        Consultation.status.in_(['in_progress', 'scheduled'])).count()
    completed = current_user.consultant_consultations.filter_by(status='completed').count()
    stats = {
        'pending_appointments': pending,
        'active_consultations': active_cons,
        'completed': completed,
        'rating': current_user.rating,
    }
    recent_consultations = current_user.consultant_consultations.order_by(
        Consultation.updated_at.desc()).limit(5).all()
    return render_template('consultant/dashboard.html',
                           appointments=appointments[:5],
                           stats=stats,
                           recent_consultations=recent_consultations)


@consultant_bp.route('/appointments')
@login_required
@consultant_required
def appointments():
    items = Appointment.query.filter_by(consultant_id=current_user.id).order_by(
        Appointment.scheduled_at.desc()).all()
    return render_template('consultant/appointments.html', appointments=items)


@consultant_bp.route('/appointment/<int:appt_id>/action', methods=['POST'])
@login_required
@consultant_required
def appointment_action(appt_id):
    appt = Appointment.query.filter_by(id=appt_id, consultant_id=current_user.id).first_or_404()
    action = request.form.get('action')
    if action == 'confirm':
        appt.status = 'confirmed'
        if not appt.consultation.report:
            appt.consultation.status = 'scheduled'
        flash('تم تأكيد الموعد.', 'success')
    elif action == 'cancel':
        appt.status = 'cancelled'
        if not appt.consultation.report:
            appt.consultation.status = 'cancelled'
        flash('تم إلغاء الموعد.', 'warning')
    elif action == 'complete':
        appt.status = 'completed'
        appt.consultation.status = 'completed' if appt.consultation.report else 'in_progress'
        flash('تم وضع الموعد كمكتمل. يمكنك الآن كتابة التقرير.', 'success')
    db.session.commit()
    return redirect(url_for('consultant.appointments'))


@consultant_bp.route('/consultations')
@login_required
@consultant_required
def consultations():
    page = request.args.get('page', 1, type=int)
    items = current_user.consultant_consultations.order_by(
        Consultation.updated_at.desc()).paginate(page=page, per_page=10)
    return render_template('consultant/consultations.html', items=items)


@consultant_bp.route('/consultation/<int:consultation_id>/report', methods=['GET', 'POST'])
@login_required
@consultant_required
def write_report(consultation_id):
    c = Consultation.query.filter_by(
        id=consultation_id, consultant_id=current_user.id).first_or_404()
    if c.status == 'cancelled':
        flash('لا يمكن كتابة تقرير لاستشارة ملغاة.', 'warning')
        return redirect(url_for('consultant.consultations'))
    form = ReportForm()
    report = c.report
    if form.validate_on_submit():
        # stored as plain text: templates escape on output, so no HTML cleaning here
        if not report:
            report = Report(consultation_id=c.id, consultant_id=current_user.id, client_id=c.client_id)
            db.session.add(report)
        report.title = form.title.data.strip()
        report.summary = form.summary.data.strip()
        report.recommendations = (form.recommendations.data or '').strip()
        report.next_steps = (form.next_steps.data or '').strip()
        report.updated_at = datetime.utcnow()
        report.is_sent_to_client = False
        c.status = 'completed'
        db.session.commit()
        ok, message = deliver_report(report)
        flash(message, 'success' if ok else 'warning')
        return redirect(url_for('consultant.consultations'))
    if report and request.method == 'GET':
        form.title.data = report.title
        form.summary.data = report.summary
        form.recommendations.data = report.recommendations
        form.next_steps.data = report.next_steps
    return render_template('consultant/write_report.html', form=form, consultation=c)


@consultant_bp.route('/report/<int:report_id>/pdf')
@login_required
@consultant_required
def generate_pdf(report_id):
    report = Report.query.filter_by(id=report_id, consultant_id=current_user.id).first_or_404()
    return send_file(io.BytesIO(generate_report_pdf_bytes(report)), mimetype='application/pdf',
                     as_attachment=True, download_name=f'report_{report.id}.pdf')


@consultant_bp.route('/report/<int:report_id>/send', methods=['POST'])
@login_required
@consultant_required
def send_report(report_id):
    report = Report.query.filter_by(id=report_id, consultant_id=current_user.id).first_or_404()
    ok, message = deliver_report(report)
    flash(message, 'success' if ok else 'warning')
    return redirect(url_for('consultant.consultations'))


def _valid_range(start, end):
    try:
        return datetime.strptime(start, '%H:%M') < datetime.strptime(end, '%H:%M')
    except (TypeError, ValueError):
        return False


@consultant_bp.route('/availability', methods=['GET', 'POST'])
@login_required
@consultant_required
def availability():
    form = AvailabilityForm()
    if form.validate_on_submit():
        if not _valid_range(form.start_time.data, form.end_time.data):
            flash('أدخل وقتاً صحيحاً بحيث تكون النهاية بعد البداية.', 'danger')
        else:
            db.session.add(ConsultantAvailability(
                consultant_id=current_user.id,
                day_of_week=int(form.day_of_week.data),
                start_time=form.start_time.data,
                end_time=form.end_time.data))
            db.session.commit()
            flash('تم إضافة وقت التوفر.', 'success')
            return redirect(url_for('consultant.availability'))
    availabilities = ConsultantAvailability.query.filter_by(
        consultant_id=current_user.id).all()
    days = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']
    return render_template('consultant/availability.html',
                           form=form, availabilities=availabilities, days=days)


@consultant_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@consultant_required
def profile():
    if request.method == 'POST':
        current_user.name = (request.form.get('name', '').strip()[:120] or current_user.name)
        current_user.phone = request.form.get('phone', '').strip()[:30]
        current_user.bio = request.form.get('bio', '').strip()[:1000]
        current_user.specialty = request.form.get('specialty', '').strip()[:120]
        try:
            current_user.hourly_rate = float(request.form.get('hourly_rate', 0))
            current_user.years_experience = int(request.form.get('years_experience', 0))
        except ValueError:
            pass
        db.session.commit()
        flash('تم تحديث الملف الشخصي.', 'success')
    return render_template('consultant/profile.html')
