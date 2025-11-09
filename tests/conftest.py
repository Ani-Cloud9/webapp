import pytest
import os
import sys
import pymysql
import boto3
from dotenv import load_dotenv
from unittest.mock import Mock, patch

# Add src directory to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_path = os.path.join(project_root, 'src')
sys.path.insert(0, src_path)

# Load test environment
load_dotenv('.env.test', override=True)

from app import create_app
from models import db

@pytest.fixture(scope='session', autouse=True)
def ensure_dynamodb_table():
    """Create DynamoDB table if it doesn't exist."""
    import boto3
    
    client = boto3.client('dynamodb',
                         endpoint_url='http://localhost:8000',
                         region_name='us-east-1',
                         aws_access_key_id='dummy',
                         aws_secret_access_key='dummy')
    
    table_name = 'verification-tokens-test'
    
    try:
        client.describe_table(TableName=table_name)
        print(f"Table {table_name} already exists")
    except:
        # Create table
        client.create_table(
            TableName=table_name,
            KeySchema=[{'AttributeName': 'token', 'KeyType': 'HASH'}],
            AttributeDefinitions=[{'AttributeName': 'token', 'AttributeType': 'S'}],
            BillingMode='PAY_PER_REQUEST'
        )
        print(f"Created DynamoDB table: {table_name}")

@pytest.fixture(scope='session', autouse=True)
def ensure_test_database():
    """Ensure test database exists before running any tests."""
    db_host = os.getenv('MYSQL_HOST')
    db_port = int(os.getenv('MYSQL_PORT'))
    root_user = os.getenv('MYSQL_ROOT_USER')
    root_password = os.getenv('MYSQL_ROOT_PASSWORD')
    app_user = os.getenv('MYSQL_USER')
    test_db_name = os.getenv('MYSQL_TEST_DATABASE')
    
    connection = pymysql.connect(
        host=db_host,
        user=root_user,
        password=root_password,
        port=db_port
    )
    
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {test_db_name}")
            cursor.execute(f"GRANT ALL PRIVILEGES ON {test_db_name}.* TO '{app_user}'@'%'")
            cursor.execute("FLUSH PRIVILEGES")
        connection.commit()
        print(f"Test database '{test_db_name}' ensured to exist!")
    finally:
        connection.close()

@pytest.fixture(scope='session')
def app():
    """Create application with test database."""
    app = create_app()
    app.config['TESTING'] = True
    
    with app.app_context():
        db.create_all()
        print("Test application and tables ready!")
    
    yield app
    
    with app.app_context():
        db.drop_all()

@pytest.fixture(scope='function')
def client(app):
    """Create test client."""
    return app.test_client()

@pytest.fixture(scope='function')
def s3_mock():
    """Mock S3Service to avoid real AWS/moto overhead."""
    with patch('routes.image_routes.S3Service') as mock_s3_class:
        mock_s3_instance = Mock()
        mock_s3_instance.upload_file.return_value = 'users/1/products/1/fake-uuid_test.jpg'
        mock_s3_instance.delete_file.return_value = None
        mock_s3_class.return_value = mock_s3_instance
        yield mock_s3_instance

@pytest.fixture(scope='function')
def dynamodb_client():
    """Provide DynamoDB client for local testing (no credentials needed)."""
    import boto3
    
    # Use local DynamoDB with dummy credentials
    return boto3.client('dynamodb',
                       endpoint_url='http://localhost:8000',
                       region_name='us-east-1',
                       aws_access_key_id='dummy',
                       aws_secret_access_key='dummy')

@pytest.fixture(scope='function', autouse=True)
def clean_db(app, dynamodb_client):
    """Clean database AND DynamoDB before each test."""
    with app.app_context():
        db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 0'))
        db.session.execute(db.text('TRUNCATE TABLE images'))
        db.session.execute(db.text('TRUNCATE TABLE products'))
        db.session.execute(db.text('TRUNCATE TABLE health_checks'))  
        db.session.execute(db.text('TRUNCATE TABLE users'))
        db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 1'))
        db.session.commit()
    
    # Clean DynamoDB table
    table_name = os.getenv('DYNAMODB_VERIFICATION_TABLE', 'verification-tokens')
    try:
        scan = dynamodb_client.scan(TableName=table_name)
        for item in scan.get('Items', []):
            dynamodb_client.delete_item(
                TableName=table_name,
                Key={'token': item['token']}
            )
    except:
        pass  # Table might not exist in test
    
    yield