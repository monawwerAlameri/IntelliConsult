from flask_wtf import FlaskForm
from wtforms import (StringField, PasswordField, TextAreaField, SelectField,
                     BooleanField, FloatField, IntegerField, DateTimeLocalField,
                     HiddenField, SubmitField)
from wtforms.validators import DataRequired, Email, Length, EqualTo, Optional, NumberRange


class LoginForm(FlaskForm):
    email = StringField('البريد الإلكتروني', validators=[DataRequired(), Email()])
    password = PasswordField('كلمة المرور', validators=[DataRequired()])
    remember = BooleanField('تذكرني')
    submit = SubmitField('تسجيل الدخول')


class RegisterClientForm(FlaskForm):
    name = StringField('الاسم الكامل', validators=[DataRequired(), Length(2, 120)])
    email = StringField('البريد الإلكتروني', validators=[DataRequired(), Email()])
    phone = StringField('رقم الهاتف', validators=[Optional(), Length(max=30)])
    password = PasswordField('كلمة المرور', validators=[DataRequired(), Length(8, 64)])
    password2 = PasswordField('تأكيد كلمة المرور', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('إنشاء حساب')


class RegisterConsultantForm(FlaskForm):
    name = StringField('الاسم الكامل', validators=[DataRequired(), Length(2, 120)])
    email = StringField('البريد الإلكتروني', validators=[DataRequired(), Email()])
    phone = StringField('رقم الهاتف', validators=[Optional(), Length(max=30)])
    specialty = StringField('التخصص', validators=[DataRequired(), Length(2, 120)])
    bio = TextAreaField('نبذة تعريفية', validators=[Optional(), Length(max=1000)])
    years_experience = IntegerField('سنوات الخبرة', validators=[Optional(), NumberRange(0, 60)])
    hourly_rate = FloatField('السعر في الساعة (ر.س)', validators=[Optional(), NumberRange(0)])
    password = PasswordField('كلمة المرور', validators=[DataRequired(), Length(8, 64)])
    password2 = PasswordField('تأكيد كلمة المرور', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('التقديم كمستشار')


class ConsultationForm(FlaskForm):
    title = StringField('عنوان الاستشارة', validators=[DataRequired(), Length(2, 255)])
    category = SelectField('التصنيف', choices=[
        ('legal', 'قانوني'), ('financial', 'مالي'), ('medical', 'طبي'),
        ('technical', 'تقني'), ('business', 'أعمال'), ('other', 'أخرى')
    ])
    description = TextAreaField('تفاصيل الاستشارة', validators=[DataRequired(), Length(10, 5000)])
    submit = SubmitField('بدء التقييم الذكي')


class AppointmentForm(FlaskForm):
    consultant_id = SelectField('المستشار', coerce=int, validators=[DataRequired()])
    scheduled_at = DateTimeLocalField('موعد الجلسة', format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    duration_minutes = SelectField('المدة', choices=[
        ('30', '30 دقيقة'), ('60', 'ساعة'), ('90', 'ساعة ونصف'), ('120', 'ساعتان')
    ], default='60')
    notes = TextAreaField('ملاحظات', validators=[Optional(), Length(max=500)])
    submit = SubmitField('حجز الموعد')


class ReportForm(FlaskForm):
    title = StringField('عنوان التقرير', validators=[DataRequired(), Length(2, 255)])
    summary = TextAreaField('ملخص الجلسة', validators=[DataRequired(), Length(10, 5000)])
    recommendations = TextAreaField('التوصيات', validators=[Optional(), Length(max=3000)])
    next_steps = TextAreaField('الخطوات التالية', validators=[Optional(), Length(max=2000)])
    submit = SubmitField('حفظ وإرسال التقرير للعميل')


class AvailabilityForm(FlaskForm):
    day_of_week = SelectField('اليوم', choices=[
        ('0', 'الاثنين'), ('1', 'الثلاثاء'), ('2', 'الأربعاء'),
        ('3', 'الخميس'), ('4', 'الجمعة'), ('5', 'السبت'), ('6', 'الأحد')
    ])
    start_time = StringField('من', validators=[DataRequired()])
    end_time = StringField('إلى', validators=[DataRequired()])
    submit = SubmitField('حفظ')


class UserEditForm(FlaskForm):
    name = StringField('الاسم', validators=[DataRequired(), Length(2, 120)])
    email = StringField('البريد الإلكتروني', validators=[DataRequired(), Email()])
    phone = StringField('الهاتف', validators=[Optional()])
    role = SelectField('الدور', choices=[('client', 'عميل'), ('consultant', 'مستشار'), ('admin', 'مدير')])
    is_active = BooleanField('نشط')
    is_approved = BooleanField('معتمد')
    submit = SubmitField('حفظ التغييرات')


class AIMessageForm(FlaskForm):
    message = TextAreaField('رسالتك', validators=[DataRequired(), Length(1, 2000)])
    consultation_id = HiddenField()
    context_page = HiddenField()
    submit = SubmitField('إرسال')


class ForgotPasswordForm(FlaskForm):
    email = StringField('البريد الإلكتروني', validators=[DataRequired(), Email()])


class ResetPasswordForm(FlaskForm):
    password = PasswordField('كلمة المرور الجديدة', validators=[DataRequired(), Length(8, 64)])
    password2 = PasswordField('تأكيد كلمة المرور', validators=[DataRequired(), EqualTo('password')])
