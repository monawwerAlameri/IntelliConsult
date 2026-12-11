from urllib.parse import urlparse


def is_safe_next(target) -> bool:
    """Only allow redirects to a path on this site."""
    if not target or not target.startswith('/') or target.startswith('//') or '\\' in target:
        return False
    if any(ord(c) < 32 for c in target):
        return False
    parts = urlparse(target)
    return not parts.scheme and not parts.netloc


def safe_referrer(request, fallback):
    ref = request.referrer
    if ref and urlparse(ref).netloc == request.host:
        return ref
    return fallback
