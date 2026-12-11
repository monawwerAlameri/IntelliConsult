"""Two-step verification: e-mail one-time codes, authenticator apps (TOTP) and recovery codes."""
import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
from datetime import datetime, timedelta
from urllib.parse import quote

from flask import current_app

CODE_TTL = timedelta(minutes=10)
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_ATTEMPTS = 5
LOCK_TIME = timedelta(minutes=15)
TOTP_STEP = 30


def _digest(value: str, purpose: str) -> str:
    key = current_app.config['SECRET_KEY'].encode()
    return hmac.new(key, f'{purpose}:{value}'.encode(), hashlib.sha256).hexdigest()


def method_for(user) -> str:
    return 'totp' if user.two_factor_method == 'totp' and user.totp_secret else 'email'


# ---- lockout ----
def locked_minutes(user) -> int:
    until = user.otp_locked_until
    if until and until > datetime.utcnow():
        return int((until - datetime.utcnow()).total_seconds() // 60) + 1
    return 0


def _register_failure(user):
    user.otp_attempts = (user.otp_attempts or 0) + 1
    if user.otp_attempts >= MAX_ATTEMPTS:
        user.otp_locked_until = datetime.utcnow() + LOCK_TIME
        user.otp_attempts = 0
        user.otp_hash = None


def _register_success(user):
    user.otp_attempts = 0
    user.otp_locked_until = None
    user.otp_hash = None
    user.otp_expires_at = None
    user.otp_sent_at = None


# ---- e-mail codes ----
def resend_wait_seconds(user) -> int:
    if not user.otp_sent_at or not user.otp_hash:
        return 0
    left = (user.otp_sent_at + RESEND_COOLDOWN - datetime.utcnow()).total_seconds()
    return max(0, int(left + 0.999))


def new_email_code(user) -> str:
    code = f'{secrets.randbelow(10 ** 6):06d}'
    user.otp_hash = _digest(f'{user.id}:{code}', 'otp')
    user.otp_expires_at = datetime.utcnow() + CODE_TTL
    user.otp_sent_at = datetime.utcnow()
    return code


# ---- TOTP (RFC 6238, SHA-1, 6 digits, 30 s) ----
def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def totp_code(secret: str, step: int) -> str:
    key = base64.b32decode(secret)
    mac = hmac.new(key, struct.pack('>Q', step), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    number = struct.unpack('>I', mac[offset:offset + 4])[0] & 0x7FFFFFFF
    return f'{number % 10 ** 6:06d}'


def match_totp(secret: str, code: str, last_step=None, now=None):
    """Return the matching time step (±1 step of clock drift) or None. Used steps are rejected."""
    current = int((now if now is not None else time.time()) // TOTP_STEP)
    for step in (current - 1, current, current + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(totp_code(secret, step), code):
            return step
    return None


def totp_uri(secret: str, email: str) -> str:
    return f'otpauth://totp/ICMP:{quote(email)}?secret={secret}&issuer=ICMP'


def qr_svg(data: str, size: int = 220) -> str:
    """QR code as inline SVG, using the encoder that ships with ReportLab."""
    from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
    qr = QRCode(None, QRErrorCorrectLevel.M)
    qr.addData(data)
    qr.make()
    n = qr.getModuleCount()
    path = ''.join(f'M{c + 4},{r + 4}h1v1h-1z' for r in range(n) for c in range(n) if qr.isDark(r, c))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {n + 8} {n + 8}" '
            f'shape-rendering="crispEdges" role="img" aria-label="QR"><rect width="100%" height="100%" fill="#fff"/>'
            f'<path d="{path}" fill="#000"/></svg>')


# ---- recovery codes ----
def new_recovery_codes(user, count: int = 8):
    codes = [f'{secrets.token_hex(3)}-{secrets.token_hex(3)}' for _ in range(count)]
    user.recovery_codes = json.dumps([_digest(c.replace('-', ''), 'recovery') for c in codes])
    return codes


def _use_recovery_code(user, code: str) -> bool:
    stored = json.loads(user.recovery_codes or '[]')
    digest = _digest(code.lower().replace('-', ''), 'recovery')
    if digest not in stored:
        return False
    stored.remove(digest)
    user.recovery_codes = json.dumps(stored)
    return True


# ---- verification ----
_ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')


def verify(user, code: str) -> bool:
    """Check a login code. Mutates ``user``; the caller commits."""
    if locked_minutes(user):
        return False
    code = (code or '').translate(_ARABIC_DIGITS).replace(' ', '').strip()
    ok = False
    if code.isascii() and code:
        if method_for(user) == 'totp':
            if len(code) == 6 and code.isdigit():
                step = match_totp(user.totp_secret, code, user.totp_last_step)
                if step is not None:
                    user.totp_last_step = step
                    ok = True
            else:
                ok = _use_recovery_code(user, code)
        elif user.otp_hash and user.otp_expires_at and user.otp_expires_at > datetime.utcnow():
            ok = hmac.compare_digest(user.otp_hash, _digest(f'{user.id}:{code}', 'otp'))
    if ok:
        _register_success(user)
    else:
        _register_failure(user)
    return ok


def reset(user):
    """Back to e-mail codes (used by admins / CLI when a phone is lost)."""
    user.two_factor_method = 'email'
    user.totp_secret = None
    user.totp_last_step = None
    user.recovery_codes = None
    _register_success(user)
