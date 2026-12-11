from datetime import datetime
from .. import db


class Payment(db.Model):
    __tablename__ = 'payments'

    id = db.Column(db.Integer, primary_key=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey('consultations.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    amount = db.Column(db.Float, nullable=False, default=0.0)
    currency = db.Column(db.String(5), default='SAR')
    status = db.Column(db.String(20), default='pending')
    payment_method = db.Column(db.String(50))
    transaction_id = db.Column(db.String(255))
    gateway = db.Column(db.String(50))
    gateway_response = db.Column(db.Text)

    paid_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    STATUS_LABELS = {
        'pending': 'بانتظار الدفع',
        'paid': 'مدفوع',
        'failed': 'فشل',
        'refunded': 'مسترد',
        'cancelled': 'ملغى',
    }

    @property
    def status_label(self):
        return self.STATUS_LABELS.get(self.status, self.status)

    @property
    def client_user(self):
        return self.user

    @staticmethod
    def process_payment(consultation_id, user_id, amount, gateway='abstract'):
        """Abstract payment layer — plug in Stripe/Paymob here."""
        payment = Payment(
            consultation_id=consultation_id,
            user_id=user_id,
            amount=amount,
            gateway=gateway,
            status='pending'
        )
        return payment
