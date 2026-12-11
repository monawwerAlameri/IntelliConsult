from .. import db


class SystemSetting(db.Model):
    __tablename__ = 'system_settings'

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=False)

    @classmethod
    def get(cls, key: str, default: str = None) -> str:
        try:
            row = cls.query.filter_by(key=key).first()
            if row and row.value:
                return row.value
        except Exception:
            pass
        return default

    @classmethod
    def set(cls, key: str, value: str):
        try:
            row = cls.query.filter_by(key=key).first()
            if row:
                row.value = value
            else:
                row = cls(key=key, value=value)
                db.session.add(row)
            db.session.commit()
            return row
        except Exception:
            db.session.rollback()
            return None
