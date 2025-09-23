import sys
import os
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
os.chdir(project_root)

import pytest
from flask import Flask

class TestRealModels:
    
    @pytest.fixture
    def app(self):
        app = Flask(__name__)
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['SECRET_KEY'] = 'test'
        
        from src.models import db, bcrypt
        db.init_app(app)
        bcrypt.init_app(app)
        
        with app.app_context():
            # Import both models to resolve relationships
            from src.models.user import User
            from src.models.product import Product
            db.create_all()
            yield app
    
    def test_user_creation_real(self, app):
        with app.app_context():
            from src.models.user import User
            user = User('test@gmail.com', 'password123', 'John', 'Doe')
            assert user.email == 'test@gmail.com'
            assert user.check_password('password123')
    
    def test_user_invalid_email_real(self, app):
        with app.app_context():
            from src.models.user import User
            with pytest.raises(ValueError):
                User('invalid', 'password123', 'John', 'Doe')
    
    def test_product_creation_real(self, app):
        with app.app_context():
            from src.models.product import Product
            product = Product('Phone', 'Desc', 'SKU1', 'Apple', 5, 1)
            assert product.quantity == 5
    
    def test_product_negative_quantity_real(self, app):
        with app.app_context():
            from src.models.product import Product
            with pytest.raises(ValueError):
                Product('Phone', 'Desc', 'SKU1', 'Apple', -1, 1)