# النشر على Render.com — دليل كامل خطوة بخطوة

## ✅ المتطلبات

1. **مستودع GitHub** يحتوي على المشروع (يجب رفعه أولاً)
2. **حساب Render** مجاني على [render.com](https://render.com)
3. لا حاجة لأي إعدادات محلية إضافية — كل شيء جاهز في المشروع

---

## 📦 الملفات الجاهزة للنشر

تم تضمين هذه الملفات في المشروع:

| الملف | الوظيفة |
|---|---|
| `render.yaml` | Blueprint للنشر بنقرة واحدة (يُنشئ قاعدة البيانات + الخدمة) |
| `requirements.txt` | حزم Python بما فيها `psycopg2-binary` و`gunicorn` |
| `app/config.py` | مُعدّل لدعم PostgreSQL تلقائياً (يقرأ `DATABASE_URL` من Render) |
| `build.sh` | سكربت بناء يتحقق من استيراد التطبيق بنجاح |
| `run.py` | نقطة الدخول: `run:app` للـ Gunicorn |

---

## 🚀 الطريقة الأولى: النشر عبر Blueprint (الأسرع)

### الخطوة 1: ارفع المشروع إلى GitHub

```bash
cd IntelliConsult
git add .
git commit -m "Add Render deployment config"
git push origin main
```

> إذا لم تكن قد رفعت المشروع بعد، استخدم:
> ```bash
> bash /home/z/my-project/scripts/push_to_github.sh ghp_توكنك_هنا
> ```

### الخطوة 2: اربط Render بـ GitHub

1. اذهب إلى [render.com](https://render.com) وسجّل حساب مجاني
2. اضغط **Sign Up** أو **Log In**
3. اذهب إلى **Dashboard → New → Blueprint**
4. اختر مستودع `monawwerAlameri/IntelliConsult` من GitHub
5. اربط حساب GitHub إذا طُلب منك

### الخطوة 3: نفّذ الـ Blueprint

1. Render سيكتشف `render.yaml` تلقائياً
2. سيعرض لك:
   - **Database**: `intelliconsult-db` (PostgreSQL مجاني)
   - **Web Service**: `intelliconsult` (Python على Render free)
3. اضغط **Apply**

### الخطوة 4: انتظر النشر (5-10 دقائق)

- Render يُنشئ PostgreSQL database (≈ 30 ثانية)
- Render يبني Python web service (≈ 3-5 دقائق)
- Render يفحص الصحة: `GET /` يجب أن يرجع HTTP 200
- عند النجاح، ستحصل على رابط مثل:
  ```
  https://intelliconsult-xxxx.onrender.com
  ```

### الخطوة 5: استخدم المنصة

افتح الرابط في المتصفح، ستجد:
- قاعدة البيانات أُنشئت تلقائياً (db.create_all())
- المستخدمون التجريبيون زُرعوا (AUTO_SEED_DATA=true)
- تسجيل الدخول يعمل فوراً

---

## 🔧 الطريقة الثانية: النشر اليدوي (للتحكم الكامل)

### 1) أنشئ قاعدة بيانات PostgreSQL

1. **Dashboard → New → PostgreSQL**
2. الاسم: `intelliconsult-db`
3. Database: `intelliconsult`
4. User: `intelliconsult_user`
5. Plan: **Free**
6. Region: الأقرب لمستخدميك (Oregon / Frankfurt / Singapore)
7. اضغط **Create Database**

### 2) أنشئ Web Service

1. **Dashboard → New → Web Service**
2. اختر مستودع GitHub: `monawwerAlameri/IntelliConsult`
3. الاسم: `intelliconsult`
4. Runtime: **Python 3**
5. Region: نفس منطقة قاعدة البيانات
6. Branch: `main`
7. Root Directory: (اتركه فارغاً)
8. Build Command:
   ```
   pip install --upgrade pip && pip install -r requirements.txt
   ```
9. Start Command:
   ```
   gunicorn --bind 0.0.0.0:$PORT --workers 2 --timeout 90 --access-logfile - --error-logfile - "run:app"
   ```
10. Plan: **Free**

### 3) اضبط متغيرات البيئة

في صفحة **Environment** للـ Web Service، أضف:

| Key | Value | ملاحظة |
|---|---|---|
| `FLASK_ENV` | `production` | إلزامي |
| `SECRET_KEY` | (اضغط Generate) | إلزامي — قيمة عشوائية طويلة |
| `TWO_FACTOR_ENABLED` | `false` | لتسهيل التجربة |
| `AUTO_SEED_DATA` | `true` | يزرع المستخدمين التجريبيين |
| `APP_BASE_URL` | `https://intelliconsult-xxxx.onrender.com` | رابطك بعد النشر |
| `PYTHON_VERSION` | `3.12.16` | إلزامي |
| `DATABASE_URL` | (تلقائي) | Render يربطه تلقائياً من قاعدة البيانات |

### 4) اربط قاعدة البيانات بالخدمة

1. في صفحة الـ Web Service، اذهب إلى **Environment**
2. ابحث عن **Add Environment Variable**
3. بدلاً من إضافتها يدوياً، اذهب إلى:
   - صفحة قاعدة البيانات → **Connections**
   - اضغط **Connect to a Service**
   - اختر `intelliconsult` Web Service
   - سيُضاف `DATABASE_URL` تلقائياً

### 5) انشر

- اضغط **Create Web Service** أو **Manual Deploy → Deploy latest commit**
- انتظر 5-10 دقائق حتى يكتمل البناء والنشر
- ستظهر الحالة **Live** عند النجاح

---

## 🌐 قيود الـ Free Tier على Render

| المورد | الحد المجاني |
|---|---|
| **Web Service** | 750 ساعة/شهر (ينام بعد 15 دقيقة من الخمول) |
| **PostgreSQL** | 90 يوماً مجاناً (ثم تُحذف البيانات، قاعدة البيانات تبقى) |
| **الحجم** | 512 MB رام / 1 GB قرص |
| **النطاق** | `*.onrender.com` فقط (لا نطاق مخصص) |

> 💤 **عند النوم**: أول طلب بعد الخمول يستغرق ~30 ثانية لإيقاظ الخدمة.
> الطلبات التالية سريعة.

> ⚠️ **قاعدة بيانات 90 يوماً**: Render يُحذف البيانات بعد 90 يوماً مجاناً.
> أعد النشر لإعادة زرع البيانات التجريبية (`AUTO_SEED_DATA=true`).

---

## 🔑 الحسابات التجريبية بعد النشر

بمجرد نشر المنصة، سيعمل تسجيل الدخول بهذه الحسابات:

| الدور | البريد | كلمة المرور |
|---|---|---|
| 🛡️ مدير النظام | `admin@icmp.com` | `Admin@123` |
| 👔 مستشار | `consultant@icmp.com` | `Consult@123` |
| 👤 عميل | `client@icmp.com` | `Client@123` |

> تم تعطيل التحقق بخطوتين افتراضياً (`TWO_FACTOR_ENABLED=false`).
> لتفعيله: اضبط إعدادات `MAIL_*` في Environment ثم غيّر القيمة إلى `true`.

---

## 🐛 استكشاف الأخطاء

### المشكلة: التطبيق لا يبدأ (`WARMUP_FAILED`)

**السبب الأرجح**: خطأ في إعدادات قاعدة البيانات أو الاستيراد.

**الحل**:
1. اذهب إلى **Logs** في صفحة الـ Web Service
2. ابحث عن آخر الأسطر قبل الـ crash
3. تأكد أن `DATABASE_URL` مربوط بشكل صحيح

### المشكلة: `ModuleNotFoundError: No module named 'psycopg2'`

**الحل**: تأكد أن `requirements.txt` يحتوي على:
```
psycopg2-binary>=2.9.9,<3
```

### المشكلة: `ModuleNotFoundError: No module named 'flask'`

**الحل**: تحقق من Build Command:
```
pip install --upgrade pip && pip install -r requirements.txt
```

### المشكلة: `disk I/O error` على قاعدة البيانات

**السبب**: قاعدة البيانات انتهت صلاحيتها (بعد 90 يوماً).

**الحل**: أنشئ قاعدة بيانات PostgreSQL جديدة وأعد ربطها.

### المشكلة: `404` على المسارات

**السبب**: قد لا يكون Gunicorn يستلم الـ requests بشكل صحيح.

**الحل**: تحقق من Start Command:
```
gunicorn --bind 0.0.0.0:$PORT --workers 2 --timeout 90 "run:app"
```

### المشكلة: الطلبات بطيئة بعد فترة خمول

**السبب**: الـ Free Tier ينام بعد 15 دقيقة.

**الحلول**:
- الترقية إلى خطة مدفوعة ($7/شهر)
- استخدام خدمة خارجية مثل [cron-job.org](https://cron-job.org) لإرسال طلب كل 10 دقائق

---

## 🔄 التحديثات اللاحقة

عند تعديل الكود ودفع (`git push`) إلى GitHub:
- إذا كان `autoDeploy: true` (افتراضياً) في `render.yaml`، Render سيعيد النشر تلقائياً
- يمكنك أيضاً النشر يدوياً من Dashboard: **Manual Deploy → Deploy latest commit**

---

## 📞 الدعم

- **وثائق Render**: [render.com/docs](https://render.com/docs)
- **Blueprints**: [render.com/docs/blueprint-spec](https://render.com/docs/blueprint-spec)
- **PostgreSQL على Render**: [render.com/docs/postgresql](https://render.com/docs/postgresql)

---

## 🎯 ملخص سريع (TL;DR)

```bash
# 1. على جهازك
git add . && git commit -m "Render deployment" && git push

# 2. على render.com
# Dashboard → New → Blueprint → اختر المستودع → Apply

# 3. انتظر 5-10 دقائق

# 4. افتح الرابط الذي يُعطيك إياه Render
# 5. سجّل دخول بـ admin@icmp.com / Admin@123
```

---

<p align="center">
  <sub>© 2026 IntelliConsult — منصة الاستشارات الذكية ICMP</sub>
</p>
