from datetime import datetime, timezone
from . import db
from sqlalchemy.orm import relationship


class Product(db.Model):
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    sku = db.Column(db.String(100), unique=True, nullable=False)
    manufacturer = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    date_added = db.Column(db.TIMESTAMP, nullable=False, default=lambda: datetime.now(timezone.utc))
    date_last_updated = db.Column(db.TIMESTAMP, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    owner_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    images = db.relationship('Image', backref='product', lazy=True, cascade='all, delete-orphan')
    
    def __init__(self, name, description, sku, manufacturer, quantity, owner_user_id):
        if not name or not sku or not manufacturer:
            raise ValueError("Name, SKU, and manufacturer are required")
        
        if quantity < 0:
            raise ValueError("Product quantity cannot be less than 0")
        
        self.name = name.strip()
        self.description = description.strip() if description else None
        self.sku = sku.strip()
        self.manufacturer = manufacturer.strip()
        self.quantity = quantity
        self.owner_user_id = owner_user_id
        self.date_added = datetime.now(timezone.utc)
        self.date_last_updated = datetime.now(timezone.utc)
    
    def update_product(self, **kwargs):
        allowed_fields = {'name', 'description', 'sku', 'manufacturer', 'quantity'}
        disallowed = set(kwargs.keys()) - allowed_fields
        if disallowed:
            raise ValueError(f"Cannot update fields: {', '.join(disallowed)}")
        
        for key, value in kwargs.items():
            if key == 'quantity' and value < 0:
                raise ValueError("Product quantity cannot be less than 0")
            if key in {'name', 'sku', 'manufacturer'} and (not value or len(value.strip()) == 0):
                raise ValueError(f"{key} cannot be empty")
            
            if key == 'description':
                setattr(self, key, value.strip() if value else None)
            elif key in {'name', 'sku', 'manufacturer'}:
                setattr(self, key, value.strip())
            else:
                setattr(self, key, value)
        
        self.date_last_updated = datetime.now(timezone.utc)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'sku': self.sku,
            'manufacturer': self.manufacturer,
            'quantity': self.quantity,
            'date_added': self.date_added.isoformat(),
            'date_last_updated': self.date_last_updated.isoformat(),
            'owner_user_id': self.owner_user_id
        }
    
    def __repr__(self):
        return f'<Product {self.sku}: {self.name}>'