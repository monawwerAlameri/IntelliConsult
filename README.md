# IntelliConsult — منصة الاستشارات الذكية

<p align="center">
  <strong>🚀 منشور على الإنترنت:</strong>
  <a href="https://intelliconsult-1c2c.zai-ai.site">https://intelliconsult-1c2c.zai-ai.site</a>
</p>

<p align="center">
  <strong>📋 النشر على Render.com:</strong>
  اقرأ <a href="RENDER_DEPLOYMENT.md">RENDER_DEPLOYMENT.md</a> للنشر على Render مع PostgreSQL مجاني
</p>

## 🚀 خيارات النشر

| المنصة | الحالة | القاعدة | الدليل |
|---|---|---|---|
| **ZCode Sites** | ✅ منشور ومفعّل | SQLite (مؤقت) | مدمج في الـ README |
| **Render.com** | 📦 جاهز للنشر | PostgreSQL (مجاني 90 يوماً) | [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md) |

للنشر على Render (موصى به للإنتاج): ارفع المشروع لـ GitHub ثم اتبع الخطوات في `RENDER_DEPLOYMENT.md`.

## 🔑 الحسابات التجريبية

| الدور | البريد | كلمة المرور | رابط الدخول |
|---|---|---|---|
| 🛡️ مدير النظام | `admin@icmp.com` | `Admin@123` | [/admin/dashboard](https://intelliconsult-1c2c.zai-ai.site/admin/dashboard) |
| 👔 مستشار | `consultant@icmp.com` | `Consult@123` | [/consultant/dashboard](https://intelliconsult-1c2c.zai-ai.site/consultant/dashboard) |
| 👤 عميل | `client@icmp.com` | `Client@123` | [/client/dashboard](https://intelliconsult-1c2c.zai-ai.site/client/dashboard) |

> في النسخة المنشورة، التحقق بخطوتين (2FA) معطّل لتسهيل التجربة. قاعدة البيانات تُعاد تلقائياً لكل جلسة جديدة (تخزين مؤقت).

## 📋 نظرة عامة

منصة IntelliConsult (ICMP) هي نظام ويب متكامل لإدارة الاستشارات المهنية يربط العملاء بمستشارين معتمدين عبر مسار رقمي ذكي:

1. **العميل** يصف مشكلته عبر نموذج تفصيلي
2. **محرك التقييم الذكي** يحلل الطلب ويوصي بالمسار الأمثل
3. **العميل** يحجز موعداً مع مستشار متخصص
4. **المستشار** يكتب تقريراً احترافياً بصيغة PDF
5. **العميل** يستلم التقرير ويحمّله
6. **مدير النظام** يراقب العملية بالكامل عبر لوحة تحكم تحليلية وأمنية

## 🛠️ التقنيات المستخدمة

### الواجهة الخلفية (Backend)
- **Flask 3.x** (Python) — إطار العمل الأساسي
- **SQLAlchemy ORM** — إدارة قاعدة البيانات (SQLite/MySQL)
- **Flask-Login** — إدارة الجلسات
- **Flask-WTF** — حماية CSRF والنماذج
- **Flask-Babel** — دعم اللغتين العربية والإنجليزية
- **Blueprints** — فصل المسارات حسب الدور

### الواجهة الأمامية (Frontend)
- **Jinja2** — قوالب ديناميكية
- **Bootstrap 5 RTL** — تصميم متجاوب
- **خط Cairo** — دعم عربي كامل
- **Font Awesome 6** — الأيقونات
- **9 ثيمات** قابلة للتبديل

### الذكاء الاصطناعي
- **OpenRouter / OpenAI compatible** — مزودات ذكاء
- **محرك تقييم ذكي** — تحليل تفاعلي لاستشارات العملاء
- **مساعد ذكي** — إجابات فورية للأسئلة

### الأمان
- **CSRF Protection** عبر Flask-WTF
- **تشفير كلمات المرور** بـ Werkzeug
- **التحقق بخطوتين (2FA)** عبر البريد أو TOTP
- **تقييد الصلاحيات** بناءً على الدور

## 🚀 النشر على ZCode Sites

المشروع منشور على استضافة ZCode Sites المجانية:

```
URL:      https://intelliconsult-1c2c.zai-ai.site
المنصة:   ZCode Sites (Linux x86-64, Python 3.12)
الخادم:   Gunicorn (2 workers)
قاعدة البيانات: SQLite (تخزين مؤقت - تُعاد كل جلسة)
الحجم:    28MB مضغوط / 89MB غير مضغوط
```

### إعدادات النشر
```bash
# .env مضمن في start.sh
PORT=3000
HOST=0.0.0.0
FLASK_ENV=production
ICMP_DATABASE_URL=sqlite:///$DATA_DIR/intelliconsult.db
TWO_FACTOR_ENABLED=false
AUTO_SEED_DATA=true
```

## 💻 التشغيل محلياً

### المتطلبات
- Python 3.10+
- pip

### الخطوات
```bash
# 1. تثبيت الحزم
pip install -r requirements.txt

# 2. إعداد ملف .env (انسخ من .env.example)
cp .env.example .env
# عدّل الإعدادات حسب بيئتك

# 3. تشغيل المشروع
python run.py
# أو: flask --app run run --host=0.0.0.0 --port=5000

# 4. افتح المتصفح
# http://127.0.0.1:5000
```

### قاعدة البيانات
- **SQLite** (افتراضي في التطوير): `icmp_dev.db`
- **MySQL** (للإنتاج): عدّل `ICMP_DATABASE_URL` في `.env`

## 📁 هيكل المشروع

```
IntelliConsult/
├── app/
│   ├── __init__.py           # مصنع التطبيق (create_app)
│   ├── config.py             # الإعدادات
│   ├── forms.py              # نماذج WTForms
│   ├── cli.py                # أوامر CLI
│   ├── blueprints/           # مسارات منفصلة لكل دور
│   │   ├── auth/             # المصادقة (login, register, 2FA)
│   │   ├── admin/            # لوحة الأدمن (17 صفحة)
│   │   ├── consultant/       # لوحة المستشار
│   │   ├── client/           # لوحة العميل
│   │   ├── ai/               # مسارات الذكاء الاصطناعي
│   │   └── chat/             # المحادثات المباشرة
│   ├── models/               # نماذج SQLAlchemy (11 جدول)
│   ├── services/             # الخدمات (2FA، Mailer، PDF، Reports)
│   ├── templates/            # قوالب Jinja2
│   ├── static/               # ملفات ثابتة (CSS, JS, fonts)
│   ├── utils/                # أدوات مساعدة (PDF, Arabic, Web)
│   └── assets/fonts/         # خطوط (Cairo، DejaVu)
├── run.py                    # نقطة الدخول
├── requirements.txt          # حزم Python
├── .env.example              # مثال للإعدادات
├── icmp.sql                  # نسخة MySQL من قاعدة البيانات
└── intelliconsult_scenario_report/  # تقرير سيناريو الاختبار
    ├── intelliconsult_scenario_report.html  # تقرير تفاعلي
    ├── intelliconsult_scenario_report.docx  # تقرير Word
    ├── intelliconsult_scenario_report.pdf   # تقرير PDF
    ├── screenshots/          # 78 لقطة شاشة
    └── assets/               # رسوم بيانية ومخططات
```

## 📚 الوثائق

### تقرير سيناريو الاختبار الكامل
يحتوي مجلد `intelliconsult_scenario_report/` على:
- **تقرير HTML تفاعلي** (self-contained، 7.2MB) مع:
  - 78 لقطة شاشة (admin/consultant/client + قضية متكاملة)
  - 39 واجهة موصوفة بالتفصيل (5 أسطر لكل واجهة)
  - 10 قصاصات كود مع تلوين الصيغة وأزرار النسخ
  - 5 رسوم بيانية ومخططات (معمارية، بيانات، زمني، توزيع، رادار)
  - تصميم responsive مع topbar/sidebar/bottom-nav
- **تقرير DOCX** (59 صفحة، 81 صورة، RTL)
- **تقرير PDF** (نسخة من DOCX)

## 🔒 الأمان في الإنتاج

عند النشر في بيئة إنتاج حقيقية:
1. **فعّل التحقق بخطوتين** (`TWO_FACTOR_ENABLED=true`)
2. **استخدم SECRET_KEY قوي** (50+ حرف عشوائي)
3. **استخدم MySQL/PostgreSQL** بدلاً من SQLite
4. **اضبط إعدادات البريد** لإرسال رموز التحقق
5. **استخدم HTTPS** مع شهادة SSL صالحة
6. **أعد مفتاح OpenRouter API** (الحالي مُلغى لأسباب أمنية)

## 📞 الدعم والمساهمة

- **المستودع**: [github.com/monawwerAlameri/IntelliConsult](https://github.com/monawwerAlameri/IntelliConsult)
- **النسخة المنشورة**: [intelliconsult-1c2c.zai-ai.site](https://intelliconsult-1c2c.zai-ai.site)

## 📄 الترخيص

هذا المشروع مُرخّص للاستخدام التعليمي والتجاري ضمن الحدود المنصوص عليها في اتفاقية الاستخدام.

---

<p align="center">
  <sub>© 2026 IntelliConsult — منصة الاستشارات الذكية ICMP</sub>
</p>
