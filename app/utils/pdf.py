"""PDF generation (ReportLab only) with full Arabic support on Windows, Linux and macOS."""
import io
import os
import unicodedata
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .arabic import base_direction, display, reshape

_FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'fonts')
FONT, BOLD = 'ICMP', 'ICMP-Bold'
PAGE_W, PAGE_H = A4
MARGIN = 42
WIDTH = PAGE_W - 2 * MARGIN
BOTTOM = 62

PRIMARY = colors.HexColor('#312e81')
ACCENT = colors.HexColor('#6366f1')
TEXT = colors.HexColor('#1e293b')
MUTED = colors.HexColor('#64748b')
SOFT = colors.HexColor('#f8fafc')
LINE = colors.HexColor('#e2e8f0')

LABELS = {
    'ar': {'brand': 'منصة ICMP للاستشارات الذكية', 'subtitle': 'تقرير استشارة رسمي',
           'id': 'رقم التقرير', 'date': 'التاريخ', 'consultant': 'المستشار', 'client': 'العميل',
           'category': 'التصنيف', 'consultation': 'رقم الاستشارة',
           'summary': 'ملخص الجلسة', 'recommendations': 'التوصيات', 'next_steps': 'الخطوات التالية',
           'signature': 'توقيع المستشار', 'page': 'صفحة', 'confidential': 'سري — خاص بالعميل المذكور أعلاه'},
    'en': {'brand': 'ICMP Smart Consultation Platform', 'subtitle': 'Official Consultation Report',
           'id': 'Report ID', 'date': 'Date', 'consultant': 'Consultant', 'client': 'Client',
           'category': 'Category', 'consultation': 'Consultation #',
           'summary': 'Session Summary', 'recommendations': 'Recommendations', 'next_steps': 'Next Steps',
           'signature': 'Consultant signature', 'page': 'Page', 'confidential': 'Confidential — for the client named above'},
}
CATEGORIES = {
    'legal': ('قانوني', 'Legal'), 'financial': ('مالي', 'Financial'), 'medical': ('طبي', 'Medical'),
    'technical': ('تقني', 'Technical'), 'business': ('أعمال', 'Business'), 'other': ('أخرى', 'Other'),
}


def _register_fonts():
    if FONT not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(FONT, os.path.join(_FONT_DIR, 'DejaVuSans.ttf')))
        pdfmetrics.registerFont(TTFont(BOLD, os.path.join(_FONT_DIR, 'DejaVuSans-Bold.ttf')))


def _clean(text):
    """Drop characters the embedded font cannot draw (emoji etc.) instead of printing boxes."""
    glyphs = pdfmetrics.getFont(FONT).face.charToGlyph
    text = str('' if text is None else text).replace('\r\n', '\n').replace('\r', '\n').replace('\t', '    ')
    return ''.join(c for c in text
                   if c == '\n' or ord(c) in glyphs or unicodedata.category(c) == 'Cf')


def _width(text, font, size):
    return pdfmetrics.stringWidth(reshape(text), font, size)


def _wrap(text, font, size, max_width):
    """Wrap logical-order text into lines that fit ``max_width``."""
    lines = []
    for paragraph in _clean(text).split('\n'):
        direction = base_direction(paragraph)
        current = ''
        for word in paragraph.split():
            candidate = f'{current} {word}' if current else word
            if _width(candidate, font, size) <= max_width:
                current = candidate
                continue
            if current:
                lines.append((current, direction))
            while _width(word, font, size) > max_width:  # very long token (URL...)
                cut = len(word) - 1
                while cut > 1 and _width(word[:cut], font, size) > max_width:
                    cut -= 1
                lines.append((word[:cut], direction))
                word = word[cut:]
            current = word
        lines.append((current, direction))
    return lines


class _Doc:
    def __init__(self, lang, title):
        _register_fonts()
        self.lang = 'en' if lang == 'en' else 'ar'
        self.rtl = self.lang == 'ar'
        self.t = LABELS[self.lang]
        self.buffer = io.BytesIO()
        self.c = canvas.Canvas(self.buffer, pagesize=A4)
        self.c.setTitle(title)
        self.c.setAuthor('ICMP')
        self.page = 1
        self.y = PAGE_H - MARGIN

    def text(self, x, y, value, font=FONT, size=10, color=TEXT, align=None, direction=None):
        value = _clean(value).replace('\n', ' ')
        align = align or ('right' if self.rtl else 'left')
        self.c.setFont(font, size)
        self.c.setFillColor(color)
        draw = {'right': self.c.drawRightString, 'left': self.c.drawString,
                'center': self.c.drawCentredString}[align]
        draw(x, y, display(value, direction or base_direction(value, 'R' if self.rtl else 'L')))

    @property
    def start_x(self):
        return PAGE_W - MARGIN if self.rtl else MARGIN

    def footer(self):
        self.c.setStrokeColor(LINE)
        self.c.line(MARGIN, 44, PAGE_W - MARGIN, 44)
        end_x = MARGIN if self.rtl else PAGE_W - MARGIN
        self.text(self.start_x, 30, self.t['confidential'], size=8, color=MUTED)
        self.text(end_x, 30, f"{self.t['page']} {self.page}", size=8, color=MUTED,
                  align='left' if self.rtl else 'right')

    def new_page(self):
        self.footer()
        self.c.showPage()
        self.page += 1
        self.y = PAGE_H - MARGIN

    def ensure(self, height):
        if self.y - height < BOTTOM:
            self.new_page()

    def header(self, subtitle):
        self.c.setFillColor(PRIMARY)
        self.c.roundRect(MARGIN, self.y - 66, WIDTH, 66, 10, fill=1, stroke=0)
        x = PAGE_W - MARGIN - 18 if self.rtl else MARGIN + 18
        self.text(x, self.y - 29, self.t['brand'], BOLD, 16, colors.white)
        self.text(x, self.y - 50, subtitle, size=10.5, color=colors.HexColor('#c7d2fe'))
        self.y -= 86

    def meta(self, pairs):
        """Two-column grid of (label, value) boxes, filled in reading order."""
        gap, col = 10, (WIDTH - 10) / 2
        for row in range(0, len(pairs), 2):
            cells = pairs[row:row + 2]
            wrapped = [_wrap('—' if v in (None, '') else v, BOLD, 10, col - 20) for _, v in cells]
            height = 28 + 14 * max(len(w) for w in wrapped)
            self.ensure(height + 8)
            for i, ((label, _), lines) in enumerate(zip(cells, wrapped)):
                slot = 1 - i if self.rtl else i
                left = MARGIN + slot * (col + gap)
                self.c.setFillColor(SOFT)
                self.c.setStrokeColor(LINE)
                self.c.roundRect(left, self.y - height, col, height, 6, fill=1, stroke=1)
                x = left + col - 10 if self.rtl else left + 10
                self.text(x, self.y - 15, label, size=8, color=MUTED)
                for n, (line, direction) in enumerate(lines):
                    self.text(x, self.y - 31 - 14 * n, line, BOLD, 10, direction=direction)
            self.y -= height + 8

    def paragraph(self, text, font=FONT, size=10.5, leading=18, color=TEXT):
        for line, direction in _wrap(text, font, size, WIDTH):
            self.ensure(leading)
            if line:
                x = PAGE_W - MARGIN if direction == 'R' else MARGIN
                self.text(x, self.y - size, line, font, size, color,
                          align='right' if direction == 'R' else 'left', direction=direction)
            self.y -= leading

    def section(self, heading, body):
        self.ensure(62)  # keep the heading with at least one line of body
        self.y -= 8
        self.text(self.start_x, self.y - 12, heading, BOLD, 12.5, PRIMARY)
        self.c.setStrokeColor(ACCENT)
        self.c.setLineWidth(1.5)
        self.c.line(MARGIN, self.y - 20, PAGE_W - MARGIN, self.y - 20)
        self.c.setLineWidth(1)
        self.y -= 30
        self.paragraph(body)

    def finish(self):
        self.footer()
        self.c.save()
        return self.buffer.getvalue()


def generate_report_pdf_bytes(report, lang=None) -> bytes:
    """Render a consultation ``Report`` to PDF bytes. Every field is printed in full."""
    client = report.client_user
    lang = lang or getattr(client, 'language', None) or 'ar'
    doc = _Doc(lang, f'ICMP report #{report.id}')
    t = doc.t
    consultation = report.consultation
    category = getattr(consultation, 'category', None)
    category = CATEGORIES.get(category, (category, category))[0 if doc.lang == 'ar' else 1]
    created = (report.updated_at or report.created_at or datetime.utcnow()) + timedelta(hours=3)  # Asia/Riyadh

    doc.header(t['subtitle'])
    doc.paragraph(report.title, BOLD, 15, 23, PRIMARY)
    doc.y -= 6
    doc.meta([
        (t['id'], f'#{report.id}'),
        (t['date'], created.strftime('%Y-%m-%d %H:%M')),
        (t['consultant'], getattr(report.consultant, 'name', None)),
        (t['client'], getattr(client, 'name', None)),
        (t['consultation'], f'#{report.consultation_id}'),
        (t['category'], category),
    ])
    for key in ('summary', 'recommendations', 'next_steps'):
        body = getattr(report, key, None)
        if body and body.strip():
            doc.section(t[key], body)
    doc.ensure(40)
    doc.y -= 20
    doc.text(doc.start_x, doc.y - 12,
             f"{t['signature']}: {getattr(report.consultant, 'name', '') or ''}", BOLD, 10, MUTED)
    return doc.finish()


def generate_table_pdf_bytes(title, headers, rows, lang='ar', notes=()) -> bytes:
    """Tabular export (financial statement, reports digest). Cells wrap, header repeats."""
    doc = _Doc(lang, title)
    doc.header(title)
    for note in notes:
        doc.paragraph(note, BOLD, 10.5)
    doc.y -= 6
    col = WIDTH / len(headers)

    def draw_row(cells, header=False):
        font, size = (BOLD if header else FONT), 8.5
        wrapped = [_wrap(c if c not in (None, '') else '—', font, size, col - 8) for c in cells]
        height = 8 + 12 * max(len(w) for w in wrapped)
        if doc.y - height < BOTTOM:
            doc.new_page()
            if not header:
                draw_row(headers, header=True)
        if header:
            doc.c.setFillColor(colors.HexColor('#e0e7ff'))
            doc.c.rect(MARGIN, doc.y - height, WIDTH, height, fill=1, stroke=0)
        for i, lines in enumerate(wrapped):
            slot = len(cells) - 1 - i if doc.rtl else i
            left = MARGIN + slot * col
            x = left + col - 4 if doc.rtl else left + 4
            for n, (line, direction) in enumerate(lines):
                doc.text(x, doc.y - 12 - 12 * n, line, font, size, direction=direction)
        doc.c.setStrokeColor(LINE)
        doc.c.line(MARGIN, doc.y - height, PAGE_W - MARGIN, doc.y - height)
        doc.y -= height

    draw_row(headers, header=True)
    for row in rows:
        draw_row(row)
    if not rows:
        doc.paragraph('لا توجد بيانات' if doc.rtl else 'No data')
    return doc.finish()
