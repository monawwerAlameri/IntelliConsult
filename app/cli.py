"""Maintenance commands:  flask --app run <command>"""
import click

from . import db


def register_cli(app):
    def _user(email):
        from .models.user import User
        user = User.query.filter_by(email=email.strip().lower()).first()
        if not user:
            raise click.ClickException(f'No user with e-mail {email}')
        return user

    @app.cli.command('create-admin')
    @click.argument('email')
    @click.option('--name', default='مدير النظام')
    @click.password_option()
    def create_admin(email, name, password):
        """Create an administrator account."""
        from werkzeug.security import generate_password_hash
        from .models.user import User
        email = email.strip().lower()
        if User.query.filter_by(email=email).first():
            raise click.ClickException(f'{email} is already in use')
        if len(password) < 8:
            raise click.ClickException('Password must be at least 8 characters')
        db.session.add(User(name=name, email=email, password_hash=generate_password_hash(password),
                            role='admin', is_active=True, is_approved=True))
        db.session.commit()
        click.echo('Admin created.')

    @app.cli.command('test-mail')
    @click.argument('to')
    def test_mail(to):
        """Send a test message to check the MAIL_ settings."""
        from .services.mailer import MailError, send_mail
        try:
            status = send_mail(to, 'ICMP test', 'رسالة اختبار من منصة ICMP / ICMP test message')
        except MailError as e:
            raise click.ClickException(str(e))
        click.echo('Sent.' if status == 'sent' else 'SMTP not configured: saved to instance/outbox/')

    @app.cli.command('set-email')
    @click.argument('old')
    @click.argument('new')
    def set_email(old, new):
        """Change a user's e-mail (e.g. replace the demo admin@icmp.com)."""
        from .models.user import User
        user = _user(old)
        new = new.strip().lower()
        if User.query.filter_by(email=new).first():
            raise click.ClickException(f'{new} is already in use')
        user.email = new
        db.session.commit()
        click.echo('Updated.')

    @app.cli.command('reset-2fa')
    @click.argument('email')
    def reset_2fa(email):
        """Return a user to e-mail codes and clear any lockout."""
        from .services import two_factor
        two_factor.reset(_user(email))
        db.session.commit()
        click.echo('Done.')

    @app.cli.command('seed-demo')
    def seed_demo():
        """Populate all tables with comprehensive demo scenario data."""
        from .services.seeder import SEED_FLAG_KEY, seed_all_data
        from .models.setting import SystemSetting
        SystemSetting.set(SEED_FLAG_KEY, '0')
        seed_all_data()
        click.echo('All 12 database tables seeded successfully.')
