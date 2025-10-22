from datetime import datetime, timezone
from . import db

class Image(db.Model):
    __tablename__ = 'images'
    
    image_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete='CASCADE'), nullable=False, index=True)
    file_name = db.Column(db.String(255), nullable=False)
    date_created = db.Column(db.TIMESTAMP, nullable=False, default=lambda: datetime.now(timezone.utc))
    s3_bucket_path = db.Column(db.String(512), nullable=False, unique=True)
    
    def __init__(self, product_id, file_name, s3_bucket_path):
        self.product_id = product_id
        self.file_name = file_name
        self.s3_bucket_path = s3_bucket_path
    
    def to_dict(self):
        return {
            'image_id': self.image_id,
            'product_id': self.product_id,
            'file_name': self.file_name,
            'date_created': self.date_created.isoformat(),
            's3_bucket_path': self.s3_bucket_path
        }