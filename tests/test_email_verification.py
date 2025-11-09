import base64
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import pytest
import uuid

@pytest.fixture(autouse=True)
def enable_verification(app):
    """Enable email verification checks for these tests."""
    original = app.config.get('TESTING')
    app.config['TESTING'] = False
    yield
    app.config['TESTING'] = original

def create_auth_header(email, password):
    credentials = base64.b64encode(f"{email}:{password}".encode()).decode()
    return {'Authorization': f'Basic {credentials}'}

def create_verification_token_in_dynamodb(dynamodb_client, email, token, created_at=None):
    """Helper to create verification record in DynamoDB for testing."""
    import os
    table_name = os.getenv('DYNAMODB_VERIFICATION_TABLE', 'verification-tokens')
    
    if created_at is None:
        created_at = datetime.now(timezone.utc)
    
    dynamodb_client.put_item(
        TableName=table_name,
        Item={
            'token': {'S': token},
            'email': {'S': email},
            'created_at': {'S': created_at.isoformat()},
            'email_sent': {'BOOL': False},
            'expiry': {'N': str(int((datetime.now(timezone.utc).timestamp() + 3600)))}
        }
    )

# Test: User gets verification token on creation
def test_user_gets_verification_token(client, clean_db):
    response = client.post('/v1/user', json={
        'username': 'new@test.com',
        'password': 'pass123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    
    assert response.status_code == 201
    assert 'verification_token' not in response.get_json()

# Test: Unverified user blocked from authenticated endpoints
def test_unverified_user_blocked(client, clean_db):
    client.post('/v1/user', json={
        'username': 'blocked@test.com',
        'password': 'pass123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    
    auth = create_auth_header('blocked@test.com', 'pass123')
    response = client.get('/v1/user/self', headers=auth)
    
    assert response.status_code == 403
    assert 'not verified' in response.get_json()['error'].lower()

# Test: Valid token verification works
def test_valid_token_verification(client, clean_db, dynamodb_client):
    client.post('/v1/user', json={
        'username': 'verify@test.com',
        'password': 'pass123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    
    # Create token in DynamoDB manually for test
    token = str(uuid.uuid4())
    create_verification_token_in_dynamodb(dynamodb_client, 'verify@test.com', token)
    
    # Validate email
    response = client.get(f'/v1/user/validateEmail?email=verify@test.com&token={token}')
    
    assert response.status_code == 200
    assert 'verified successfully' in response.get_json()['message'].lower()
    
    # Now user can access authenticated endpoints
    auth = create_auth_header('verify@test.com', 'pass123')
    response = client.get('/v1/user/self', headers=auth)
    assert response.status_code == 200

# Test: Expired token rejected
def test_expired_token_rejected(client, clean_db, dynamodb_client):
    client.post('/v1/user', json={
        'username': 'expired@test.com',
        'password': 'pass123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    
    # Create expired token (2 minutes ago)
    token = str(uuid.uuid4())
    expired_time = datetime.now(timezone.utc) - timedelta(minutes=2)
    create_verification_token_in_dynamodb(dynamodb_client, 'expired@test.com', token, expired_time)
    
    response = client.get(f'/v1/user/validateEmail?email=expired@test.com&token={token}')
    
    assert response.status_code == 400
    assert 'expired' in response.get_json()['error'].lower()

# Test: Invalid token rejected
def test_invalid_token_rejected(client, clean_db):
    client.post('/v1/user', json={
        'username': 'test@test.com',
        'password': 'pass123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    
    response = client.get('/v1/user/validateEmail?email=test@test.com&token=wrong-token-123')
    
    assert response.status_code == 400
    assert 'invalid' in response.get_json()['error'].lower()

# Test: Missing parameters
def test_validation_missing_parameters(client, clean_db):
    response = client.get('/v1/user/validateEmail?email=test@test.com')
    assert response.status_code == 400
    
    response = client.get('/v1/user/validateEmail?token=some-token')
    assert response.status_code == 400

# Test: SNS publishing (mocked)
@patch('utils.sns_service.SNSService.publish_user_verification')
def test_sns_published_on_user_creation(mock_sns, client, clean_db):
    mock_sns.return_value = 'mock-message-id'
    
    response = client.post('/v1/user', json={
        'username': 'sns@test.com',
        'password': 'pass123',
        'first_name': 'SNS',
        'last_name': 'Test'
    })
    
    assert response.status_code == 201
    assert mock_sns.called
    # Token is now generated in Flask, not User model
    assert len(mock_sns.call_args[0][1]) == 36

# Test: Can verify same token twice (idempotent)
def test_double_verification_accepted(client, clean_db, dynamodb_client):
    client.post('/v1/user', json={
        'username': 'double@test.com',
        'password': 'pass123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    
    token = str(uuid.uuid4())
    create_verification_token_in_dynamodb(dynamodb_client, 'double@test.com', token)
    
    # Verify once
    response1 = client.get(f'/v1/user/validateEmail?email=double@test.com&token={token}')
    assert response1.status_code == 200
    
    # Verify again (should still work - user already verified)
    response2 = client.get(f'/v1/user/validateEmail?email=double@test.com&token={token}')
    assert response2.status_code == 200

def test_verified_user_full_access(client, clean_db, dynamodb_client):
    client.post('/v1/user', json={
        'username': 'verified@test.com',
        'password': 'pass123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    
    # Create and verify token
    token = str(uuid.uuid4())
    create_verification_token_in_dynamodb(dynamodb_client, 'verified@test.com', token)
    
    response = client.get(f'/v1/user/validateEmail?email=verified@test.com&token={token}')
    assert response.status_code == 200
    
    # Now user should have full access
    auth = create_auth_header('verified@test.com', 'pass123')
    assert client.get('/v1/user/self', headers=auth).status_code == 200
    assert client.put('/v1/user/self', headers=auth, json={'first_name': 'Updated', 'last_name': 'Name', 'password': 'pass123'}).status_code == 200