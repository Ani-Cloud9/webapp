from models import db
from datetime import datetime, timezone

class HealthCheck(db.Model):
    __tablename__ = 'health_checks'
    
    check_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    check_datetime = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    
    def __init__(self):
        self.check_datetime = datetime.now(timezone.utc)