from datetime import datetime, timezone
from email_validator import validate_email, EmailNotValidError
import uuid
from . import db, bcrypt

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    account_created = db.Column(db.TIMESTAMP, nullable=False, default=lambda: datetime.now(timezone.utc))
    account_updated = db.Column(db.TIMESTAMP, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Email verification fields
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    verification_token = db.Column(db.String(36), nullable=True, index=True)
    verification_token_created_at = db.Column(db.TIMESTAMP, nullable=True)
    verification_email_sent_at = db.Column(db.TIMESTAMP, nullable=True)
    
    products = db.relationship('Product', backref='owner', lazy=True, cascade='all, delete-orphan')
    
    def __init__(self, username, password, first_name, last_name):
        if not username or not password or not first_name or not last_name:
            raise ValueError("All fields are required")
        
        if len(first_name.strip()) == 0 or len(last_name.strip()) == 0:
            raise ValueError("First name and last name cannot be empty")
        
        try:
            validated = validate_email(username, check_deliverability=False)
            self.username = validated.email.lower()
        except EmailNotValidError:
            raise ValueError("Invalid email format")
        
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        self.first_name = first_name.strip()
        self.last_name = last_name.strip()
        self.account_created = datetime.now(timezone.utc)
        self.account_updated = datetime.now(timezone.utc)
        
        # Generate verification token
        self.email_verified = False
        self.verification_token = str(uuid.uuid4())
        self.verification_token_created_at = datetime.now(timezone.utc)
    
    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)
    
    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        self.account_updated = datetime.now(timezone.utc)
    
    def update_info(self, **kwargs):
        allowed_fields = {'first_name', 'last_name', 'password'}
        disallowed = set(kwargs.keys()) - allowed_fields
        if disallowed:
            raise ValueError(f"Cannot update fields: {', '.join(disallowed)}")
        
        for key, value in kwargs.items():
            if key == 'password':
                self.set_password(value)
            elif key in {'first_name', 'last_name'}:
                if not value or len(value.strip()) == 0:
                    raise ValueError(f"{key} cannot be empty")
                setattr(self, key, value.strip())
        
        self.account_updated = datetime.now(timezone.utc)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'account_created': self.account_created.isoformat(),
            'account_updated': self.account_updated.isoformat()
        }
    
    def __repr__(self):
        return f'<User {self.username}>'