"""E-mail a consultation report (with its PDF) to the client and record the outcome."""
from datetime import datetime

from flask import current_app
from markupsafe import escape

from .. import db
from ..utils.pdf import generate_report_pdf_bytes
from .mailer import MailError, send_mail


def deliver_report(report):
    """Returns ``(ok, arabic_message)``. Never raises: the saved report must survive mail errors."""
    client = report.client_user
    ok, error = False, None
    try:
        pdf = generate_report_pdf_bytes(report)
        if client.language == 'en':
            subject = f'Your consultation report #{report.id}: {report.title}'
            body = (f'Hello {client.name},\n\nYour consultation report "{report.title}" is attached '
                    f'as a PDF.\n\nConsultant: {report.consultant.name}\n\nICMP')
            direction = 'ltr'
        else:
            subject = f'تقرير استشارتك رقم {report.id}: {report.title}'
            body = (f'مرحباً {client.name}،\n\nتجد مرفقاً تقرير استشارتك «{report.title}» بصيغة PDF.\n\n'
                    f'المستشار: {report.consultant.name}\n\nمنصة ICMP')
            direction = 'rtl'
        html = (f'<div dir="{direction}" style="font-family:Tahoma,Arial,sans-serif;line-height:1.8">'
                f'{str(escape(body)).replace(chr(10), "<br>")}</div>')
        status = send_mail(client.email, subject, body, html,
                           [(f'report_{report.id}.pdf', pdf, 'application/pdf')])
        ok = status == 'sent'
        if not ok:
            error = 'SMTP not configured'
    except MailError as e:
        error = str(e)
    except Exception as e:  # PDF failure etc.
        current_app.logger.exception('Report %s delivery failed', report.id)
        error = f'{type(e).__name__}: {e}'

    report.is_sent_to_client = ok
    report.sent_at = datetime.utcnow() if ok else None
    report.email_error = error[:500] if error else None
    # keep "last edited" meaningful: sending must not bump it
    report.updated_at = report.updated_at
    db.session.commit()
    if ok:
        return True, f'تم إرسال التقرير إلى {client.email}'
    if error == 'SMTP not configured':
        return False, 'تم حفظ التقرير، لكن لم يُرسل: البريد غير مضبوط (أضف إعدادات MAIL_ في ملف .env).'
    return False, 'تم حفظ التقرير، لكن تعذّر إرساله بالبريد. يمكنك إعادة الإرسال لاحقاً.'
