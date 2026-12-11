"""Outgoing e-mail over SMTP (standard library only)."""
import os
import smtplib
import ssl
import uuid
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from flask import current_app


class MailError(Exception):
    pass


def is_configured() -> bool:
    cfg = current_app.config
    return bool(cfg.get('MAIL_SERVER') and (cfg.get('MAIL_FROM') or cfg.get('MAIL_USERNAME')))


def send_mail(to, subject, text, html=None, attachments=()):
    """Send one message.

    Returns ``'sent'`` after the SMTP server accepted it, or ``'outbox'`` when SMTP is not
    configured and the app runs in debug mode (the message is saved to instance/outbox/).
    Raises ``MailError`` otherwise. ``attachments`` = [(filename, bytes, mimetype), ...]
    """
    cfg = current_app.config
    sender = cfg.get('MAIL_FROM') or cfg.get('MAIL_USERNAME') or 'no-reply@localhost'
    try:
        msg = EmailMessage()
        msg['Subject'] = ' '.join(str(subject).split())
        msg['From'] = formataddr((cfg.get('MAIL_FROM_NAME') or 'ICMP', sender))
        msg['To'] = to
        msg['Date'] = formatdate()
        msg['Message-ID'] = make_msgid(domain=sender.rsplit('@', 1)[-1])
        msg.set_content(text)
        if html:
            msg.add_alternative(html, subtype='html')
        for filename, data, mimetype in attachments:
            maintype, subtype = mimetype.split('/', 1)
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    except (ValueError, TypeError) as e:
        raise MailError(f'invalid message: {e}') from e

    if not is_configured():
        if not current_app.debug:
            raise MailError('SMTP is not configured (set MAIL_SERVER in .env)')
        outbox = os.path.join(current_app.instance_path, 'outbox')
        os.makedirs(outbox, exist_ok=True)
        path = os.path.join(outbox, f'{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}.eml')
        with open(path, 'wb') as fh:
            fh.write(bytes(msg))
        current_app.logger.warning('SMTP not configured; message saved to %s\n%s', path, text)
        return 'outbox'

    host, port = cfg['MAIL_SERVER'], int(cfg.get('MAIL_PORT') or 587)
    timeout = int(cfg.get('MAIL_TIMEOUT') or 20)
    password = cfg.get('MAIL_PASSWORD') or ''
    if host.lower() == 'smtp.gmail.com':
        password = password.replace(' ', '')
    try:
        context = ssl.create_default_context()
        if cfg.get('MAIL_USE_SSL'):
            server = smtplib.SMTP_SSL(host, port, timeout=timeout, context=context)
        else:
            server = smtplib.SMTP(host, port, timeout=timeout)
        with server:
            server.ehlo()
            if not cfg.get('MAIL_USE_SSL') and cfg.get('MAIL_USE_TLS'):
                server.starttls(context=context)
                server.ehlo()
            if cfg.get('MAIL_USERNAME'):
                server.login(cfg['MAIL_USERNAME'], password)
            server.send_message(msg)
    except (smtplib.SMTPException, OSError, ValueError) as e:
        current_app.logger.error('Mail to %s failed: %s', to, e)
        raise MailError(f'{type(e).__name__}: {e}') from e
    return 'sent'
