import pytest
import os
import sys
from dotenv import load_dotenv

# Add src directory to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_path = os.path.join(project_root, 'src')
sys.path.insert(0, src_path)

# Load test environment BEFORE importing your app
load_dotenv('.env.test', override=True)

from app import create_app
from models import db

@pytest.fixture(scope='session')
def app():
    """Create application - test database already exists from Docker init."""
    app = create_app()
    app.config['TESTING'] = True
    
    with app.app_context():
        # Database and tables already created by create_app()
        print("Test database 'webapp_test_db' ready!")
    
    yield app

@pytest.fixture(scope='function')
def client(app):
    """Create test client."""
    return app.test_client()

@pytest.fixture(scope='function')
def clean_db(app):
    """Clean database before each test."""
    with app.app_context():
        # Clean up data before each test
        db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 0'))
        db.session.execute(db.text('TRUNCATE TABLE products'))
        db.session.execute(db.text('TRUNCATE TABLE health_checks'))  
        db.session.execute(db.text('TRUNCATE TABLE users'))
        db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 1'))
        db.session.commit()
        yield