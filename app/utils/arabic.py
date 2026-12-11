"""Arabic shaping + bidirectional reordering in pure Python (no external C libraries).

ReportLab draws glyphs left-to-right exactly as given, so Arabic text must be
(1) joined into its contextual forms and (2) reordered to visual order.
Wrap lines on the *logical* text first, then call ``display()`` on each line.
"""
import unicodedata

# ---- shaping tables, derived from the Unicode presentation-forms block ----
_FORMS = {}      # base char -> {'isolated': ch, 'initial': ch, 'medial': ch, 'final': ch}
_LIGATURES = {}  # (lam, alef) -> {'isolated': ch, 'final': ch}
for _cp in range(0xFE70, 0xFEFD):
    _parts = unicodedata.decomposition(chr(_cp)).split()
    if not _parts or not _parts[0].startswith('<'):
        continue
    _kind, _bases = _parts[0][1:-1], [chr(int(p, 16)) for p in _parts[1:]]
    if len(_bases) == 1:
        _FORMS.setdefault(_bases[0], {})[_kind] = chr(_cp)
    elif len(_bases) == 2 and _bases[0] == 'ل':
        _LIGATURES.setdefault(tuple(_bases), {})[_kind] = chr(_cp)


def _transparent(ch):
    return unicodedata.category(ch) in ('Mn', 'Me', 'Cf') and ch not in '‌‍'


def _joins_next(ch):   # connects to the following letter
    return ch in 'ـ‍' or 'initial' in _FORMS.get(ch, {})


def _joins_prev(ch):   # connects to the preceding letter
    return ch in 'ـ‍' or 'final' in _FORMS.get(ch, {})


def reshape(text):
    """Replace Arabic letters by their contextual presentation forms (logical order kept)."""
    out, i, n = [], 0, len(text)
    prev = ''  # previous non-transparent source char
    while i < n:
        ch = text[i]
        if _transparent(ch):
            out.append(ch)
            i += 1
            continue
        j = i + 1
        while j < n and _transparent(text[j]):
            j += 1
        nxt = text[j] if j < n else ''
        with_prev = bool(prev) and _joins_next(prev) and _joins_prev(ch)
        if ch == 'ل' and (ch, nxt) in _LIGATURES:
            lig = _LIGATURES[(ch, nxt)]
            out.append(lig['final' if with_prev else 'isolated'])
            out.extend(text[i + 1:j])  # marks between lam and alef
            prev = nxt                 # alef never joins forward
            i = j + 1
            continue
        forms = _FORMS.get(ch)
        if forms:
            with_next = bool(nxt) and _joins_next(ch) and _joins_prev(nxt)
            key = ('medial' if with_prev and with_next else
                   'final' if with_prev else
                   'initial' if with_next else 'isolated')
            out.append(forms.get(key, ch))
        else:
            out.append(ch)
        prev = ch
        i += 1
    return ''.join(out)


# ---- Unicode Bidirectional Algorithm (implicit levels; no explicit embeddings) ----
_MIRROR = dict(zip('()[]{}<>«»‹›', ')(][}{><»«›‹'))
_BRACKETS = {'(': ')', '[': ']', '{': '}'}


def base_direction(text, default='R'):
    for ch in text:
        cls = unicodedata.bidirectional(ch)
        if cls == 'L':
            return 'L'
        if cls in ('R', 'AL'):
            return 'R'
    return default


def _levels(text, base):
    base_level = 1 if base == 'R' else 0
    sor = base
    types = [unicodedata.bidirectional(c) or 'L' for c in text]
    orig = list(types)
    n = len(types)
    # explicit formatting characters are not supported: treat as boundary-neutral
    types = ['BN' if t in ('LRE', 'RLE', 'LRO', 'RLO', 'PDF', 'LRI', 'RLI', 'FSI', 'PDI') else t for t in types]
    # W1
    prev = sor
    for i, t in enumerate(types):
        if t == 'NSM':
            types[i] = prev
        prev = types[i]
    # W2, W3
    strong = sor
    for i, t in enumerate(types):
        if t in ('L', 'R', 'AL'):
            strong = t
        elif t == 'EN' and strong == 'AL':
            types[i] = 'AN'
    types = ['R' if t == 'AL' else t for t in types]
    # W4
    for i in range(1, n - 1):
        a, t, b = types[i - 1], types[i], types[i + 1]
        if t == 'ES' and a == b == 'EN':
            types[i] = 'EN'
        elif t == 'CS' and a == b and a in ('EN', 'AN'):
            types[i] = a
    # W5
    i = 0
    while i < n:
        if types[i] == 'ET':
            j = i
            while j < n and types[j] == 'ET':
                j += 1
            if (i > 0 and types[i - 1] == 'EN') or (j < n and types[j] == 'EN'):
                types[i:j] = ['EN'] * (j - i)
            i = j
        else:
            i += 1
    # W6, W7
    types = ['ON' if t in ('ES', 'ET', 'CS') else t for t in types]
    strong = sor
    for i, t in enumerate(types):
        if t in ('L', 'R'):
            strong = t
        elif t == 'EN' and strong == 'L':
            types[i] = 'L'

    def direction(t):
        return 'R' if t in ('R', 'EN', 'AN') else ('L' if t == 'L' else None)

    # N0: paired brackets
    stack, pairs = [], []
    for i, c in enumerate(text):
        if types[i] != 'ON':
            continue
        if c in _BRACKETS:
            stack.append((_BRACKETS[c], i))
        else:
            for k in range(len(stack) - 1, -1, -1):
                if stack[k][0] == c:
                    pairs.append((stack[k][1], i))
                    del stack[k:]
                    break
    embedding, opposite = base, ('L' if base == 'R' else 'R')
    for start, end in sorted(pairs):
        inside = {direction(types[k]) for k in range(start + 1, end)}
        if embedding in inside:
            new = embedding
        elif opposite in inside:
            before = next((direction(types[k]) for k in range(start - 1, -1, -1) if direction(types[k])), sor)
            new = opposite if before == opposite else embedding
        else:
            continue
        for pos in (start, end):
            types[pos] = new
            k = pos + 1
            while k < n and orig[k] == 'NSM':
                types[k] = new
                k += 1
    # N1, N2
    neutral = ('B', 'S', 'WS', 'ON', 'BN')
    i = 0
    while i < n:
        if types[i] in neutral:
            j = i
            while j < n and types[j] in neutral:
                j += 1
            before = direction(types[i - 1]) if i > 0 else sor
            after = direction(types[j]) if j < n else sor
            types[i:j] = [before if before == after else embedding] * (j - i)
            i = j
        else:
            i += 1
    # I1, I2
    levels = []
    for t in types:
        if base_level == 0:
            levels.append(1 if t == 'R' else 2 if t in ('AN', 'EN') else 0)
        else:
            levels.append(2 if t in ('L', 'EN', 'AN') else 1)
    # L1: trailing whitespace returns to the paragraph level
    for i in range(n - 1, -1, -1):
        if orig[i] in ('WS', 'S', 'B', 'BN'):
            levels[i] = base_level
        else:
            break
    return levels


def visual_order(text, base):
    """Return the indices of ``text`` in left-to-right display order, plus levels."""
    levels = _levels(text, base)
    order = list(range(len(text)))
    for level in range(max(levels, default=0), 0, -1):
        i = 0
        while i < len(order):
            if levels[order[i]] >= level:
                j = i
                while j < len(order) and levels[order[j]] >= level:
                    j += 1
                order[i:j] = order[i:j][::-1]
                i = j
            else:
                i += 1
    return order, levels


def display(line, base=None):
    """Shape one already-wrapped line and return it in visual order."""
    if not line:
        return ''
    base = base or base_direction(line)
    shaped = reshape(line)
    order, levels = visual_order(shaped, base)
    return ''.join(_MIRROR.get(shaped[i], shaped[i]) if levels[i] % 2 else shaped[i] for i in order)
