import os
from flask import Flask, request, g
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_migrate import Migrate
from flask_babel import Babel

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
migrate = Migrate()
babel = Babel()


def get_locale():
    lang = request.cookies.get('lang')
    if lang in ['ar', 'en']:
        return lang
    return request.accept_languages.best_match(['ar', 'en'], default='ar')


def create_app(config_name=None):
    app = Flask(__name__, template_folder='templates', static_folder='static')

    from .config import config
    cfg = config.get(config_name or os.getenv('FLASK_ENV', 'development'), config['development'])
    app.config.from_object(cfg)
    cfg.init_app(app)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    babel.init_app(app, locale_selector=get_locale)

    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'يرجى تسجيل الدخول للوصول إلى هذه الصفحة'
    login_manager.login_message_category = 'warning'

    from .models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    from .blueprints.auth import auth_bp
    from .blueprints.client import client_bp
    from .blueprints.consultant import consultant_bp
    from .blueprints.admin import admin_bp
    from .blueprints.ai import ai_bp
    from .blueprints.chat import chat_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(client_bp, url_prefix='/client')
    app.register_blueprint(consultant_bp, url_prefix='/consultant')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(ai_bp, url_prefix='/ai')
    app.register_blueprint(chat_bp, url_prefix='/chat')

    from flask_wtf.csrf import CSRFError

    @app.errorhandler(CSRFError)
    def csrf_error(e):
        from flask import flash, jsonify, redirect, url_for
        from .utils.web import safe_referrer
        message = 'انتهت صلاحية الصفحة، حدّثها وأعد المحاولة.'
        if request.is_json or request.headers.get('X-CSRFToken') or request.headers.get('X-Requested-With'):
            return jsonify({'ok': False, 'error': message}), 400
        flash(message, 'warning')
        return redirect(safe_referrer(request, url_for('auth.login')))

    @app.errorhandler(413)
    def too_large(e):
        from flask import jsonify
        return jsonify({'ok': False, 'error': 'الملف أكبر من الحد المسموح (25 ميجابايت)'}), 413

    if not app.debug and app.config['SECRET_KEY'] == 'icmp-secret-key-change-in-production-2024':
        app.logger.warning('SECRET_KEY is the public default: set a private one in .env')

    from .cli import register_cli
    register_cli(app)

    @app.context_processor
    def inject_globals():
        from flask import request
        lang = request.cookies.get('lang', 'ar')
        valid_themes = ['royal', 'ocean', 'emerald', 'sunset', 'rose', 'midnight', 'aurora', 'forest', 'galaxy']
        from .models.setting import SystemSetting
        system_theme = SystemSetting.get('theme', 'royal')
        if system_theme not in valid_themes:
            system_theme = 'royal'
        theme = request.cookies.get('theme', system_theme)
        if theme not in valid_themes:
            theme = system_theme
        from datetime import datetime
        return dict(
            current_year=datetime.now().year,
            current_lang=lang,
            rtl=(lang == 'ar'),
            current_theme=theme
        )

    @app.errorhandler(404)
    def not_found(e):
        from flask import render_template
        return render_template('errors/404.html'), 404

    @app.errorhandler(403)
    def forbidden(e):
        from flask import render_template
        return render_template('errors/403.html'), 403

    @app.errorhandler(500)
    def server_error(e):
        from flask import render_template
        return render_template('errors/500.html'), 500

    @app.route('/')
    def root():
        from flask import render_template
        return render_template('landing.html')

    @app.route('/settings/theme')
    @app.route('/theme-settings')
    def theme_settings():
        from flask import render_template, abort, redirect, url_for, request
        from flask_login import current_user
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login', next=request.url))
        if current_user.role != 'admin':
            abort(403)
        return render_template('theme_settings.html')

    @app.route('/set-theme/<theme>')
    def set_theme(theme):
        from flask import redirect, request, make_response, url_for
        from flask_login import current_user
        valid_themes = ['royal', 'ocean', 'emerald', 'sunset', 'rose', 'midnight', 'aurora', 'forest', 'galaxy']
        if theme not in valid_themes:
            theme = 'royal'
        
        # If admin, update system-wide default in DB so guests/landing see it
        if current_user.is_authenticated and current_user.role == 'admin':
            from .models.setting import SystemSetting
            SystemSetting.set('theme', theme)
            
        from .utils.web import safe_referrer
        redirect_url = safe_referrer(request, url_for('theme_settings'))
        response = make_response(redirect(redirect_url))
        response.set_cookie('theme', theme, max_age=60 * 60 * 24 * 365, path='/', samesite='Lax')
        return response

    with app.app_context():
        _ensure_mysql_database(app)
        from . import models  # noqa: F401
        from .models import starred, setting  # noqa: F401
        db.create_all()
        _migrate_chat_columns()
        _migrate_new_columns()
        if os.environ.get('AUTO_SEED_DATA', 'true').strip().lower() not in ('0', 'false', 'no', 'off'):
            _seed_data()
        elif User.query.count() == 0:
            app.logger.warning('No users yet: run  flask --app run create-admin <email>')
        _backfill_consultants()

    return app


def _ensure_mysql_database(app):
    uri = app.config.get('SQLALCHEMY_DATABASE_URI', '')
    if not uri.startswith('mysql'):
        return
    conn = None
    try:
        import pymysql
        from sqlalchemy.engine import make_url
        url = make_url(uri)
        host = url.host or 'localhost'
        port = int(url.port or 8889)
        user = url.username or 'root'
        password = url.password or ''
        db_name = (url.database or 'icmp').strip('`')
        conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            charset='utf8mb4',
            autocommit=True,
        )
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    except Exception as e:
        print(f"[ICMP] تحذير: تعذّر إنشاء قاعدة البيانات تلقائياً: {e}")
    finally:
        if conn is not None:
            conn.close()


def _migrate_chat_columns():
    """Add WhatsApp-like chat columns to existing consultation_messages table (SQLite-safe)."""
    from sqlalchemy import text, inspect
    insp = inspect(db.engine)
    # Group / participant columns on consultations
    if 'consultations' in insp.get_table_names():
        existing_c = {c['name'] for c in insp.get_columns('consultations')}
        for name, ddl in [
            ("is_group", "BOOLEAN DEFAULT 0"),
            ("group_name", "VARCHAR(120)"),
            ("group_avatar", "VARCHAR(255)"),
            ("group_description", "TEXT"),
            ("invite_token", "VARCHAR(64)"),
            ("created_by", "INTEGER"),
        ]:
            if name not in existing_c:
                try:
                    with db.engine.begin() as conn:
                        conn.execute(text(f"ALTER TABLE consultations ADD COLUMN {name} {ddl}"))
                except Exception:
                    pass
    if 'consultation_messages' not in insp.get_table_names():
        return
    existing = {c['name'] for c in insp.get_columns('consultation_messages')}
    new_cols = [
        ("message_type", "VARCHAR(20) DEFAULT 'text'"),
        ("file_url", "VARCHAR(500)"),
        ("file_name", "VARCHAR(255)"),
        ("file_size", "INTEGER"),
        ("file_mime", "VARCHAR(100)"),
        ("duration", "FLOAT"),
        ("reply_to_id", "INTEGER"),
        ("is_read", "BOOLEAN DEFAULT 0"),
        ("read_at", "DATETIME"),
        ("is_deleted", "BOOLEAN DEFAULT 0"),
        ("edited_at", "DATETIME"),
        ("reactions", "TEXT"),
        ("is_pinned", "BOOLEAN DEFAULT 0"),
    ]
    with db.engine.begin() as conn:
        for name, ddl in new_cols:
            if name not in existing:
                try:
                    conn.execute(text(f"ALTER TABLE consultation_messages ADD COLUMN {name} {ddl}"))
                except Exception:
                    pass


def _migrate_new_columns():
    """Add columns introduced after the first release (SQLite and MySQL)."""
    from sqlalchemy import text, inspect
    wanted = {
        'users': [
            ('two_factor_method', "VARCHAR(10) DEFAULT 'email'"), ('totp_secret', 'VARCHAR(64)'),
            ('totp_last_step', 'BIGINT'), ('recovery_codes', 'TEXT'), ('otp_hash', 'VARCHAR(64)'),
            ('otp_expires_at', 'DATETIME'), ('otp_sent_at', 'DATETIME'), ('otp_attempts', 'INTEGER DEFAULT 0'),
            ('otp_locked_until', 'DATETIME'), ('reset_sent_at', 'DATETIME'),
        ],
        'reports': [('email_error', 'VARCHAR(500)')],
    }
    insp = inspect(db.engine)
    for table, columns in wanted.items():
        existing = {c['name'] for c in insp.get_columns(table)}
        for name, ddl in columns:
            if name not in existing:
                # failures must be loud: the app cannot work without these columns
                with db.engine.begin() as conn:
                    conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {name} {ddl}'))


def _backfill_consultants():
    """Older bookings never stored the consultant on the consultation, which hid it
    from the consultant and made writing its report impossible."""
    from .models.appointment import Appointment
    from .models.consultation import Consultation
    orphans = Consultation.query.filter(Consultation.consultant_id.is_(None),
                                        Consultation.is_group.isnot(True)).all()
    for c in orphans:
        appt = Appointment.query.filter_by(consultation_id=c.id).order_by(Appointment.id.desc()).first()
        if appt:
            c.consultant_id = appt.consultant_id
    db.session.commit()


def _seed_data():
    from .services.seeder import seed_all_data
    seed_all_data()
