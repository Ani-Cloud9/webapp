import base64

def create_auth_header(email, password):
    """Helper to create Basic Authentication header."""
    credentials = base64.b64encode(f"{email}:{password}".encode()).decode()
    return {'Authorization': f'Basic {credentials}'}

# =================================================================
# POSITIVE TEST CASES
# =================================================================

def test_create_user_success(client, clean_db):
    """Test successful user creation."""
    response = client.post('/v1/user', json={
        'username': 'john@example.com',
        'password': 'password123',
        'first_name': 'John',
        'last_name': 'Doe'
    })
    
    assert response.status_code == 201
    data = response.get_json()
    assert data['username'] == 'john@example.com'
    assert data['first_name'] == 'John'
    assert 'password' not in data
    assert 'id' in data

def test_get_user_by_id(client, clean_db):
    """Test getting user by ID."""
    # Create user
    create_response = client.post('/v1/user', json={
        'username': 'test@example.com',
        'password': 'password123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    user_id = create_response.get_json()['id']
    
    # Get user
    auth_headers = create_auth_header('test@example.com', 'password123')
    response = client.get(f'/v1/user/{user_id}', headers=auth_headers)
    
    assert response.status_code == 200
    assert response.get_json()['username'] == 'test@example.com'

def test_update_user_success(client, clean_db):
    """Test successful user update."""
    # Create user
    create_response = client.post('/v1/user', json={
        'username': 'update@example.com',
        'password': 'password123',
        'first_name': 'Original',
        'last_name': 'Name'
    })
    user_id = create_response.get_json()['id']

    # Update user - Remove username field completely
    auth_headers = create_auth_header('update@example.com', 'password123')
    response = client.put(f'/v1/user/{user_id}',
                        headers=auth_headers,
                        json={
                            # 'username': removed - not allowed to update
                            'password': 'newpassword',
                            'first_name': 'Updated',
                            'last_name': 'Name'
                        })
    
    assert response.status_code == 204

def test_user_authentication_valid(client, clean_db):
    """Test valid authentication."""
    # Create user
    client.post('/v1/user', json={
        'username': 'auth@example.com',
        'password': 'password123',
        'first_name': 'Auth',
        'last_name': 'Test'
    })
    
    # Test auth works
    auth_headers = create_auth_header('auth@example.com', 'password123')
    response = client.get('/v1/user/1', headers=auth_headers)
    assert response.status_code in [200, 403, 404]  # Any non-401 means auth worked

# =================================================================
# NEGATIVE TEST CASES
# =================================================================

def test_create_user_missing_fields(client, clean_db):
    """Test user creation with missing required fields."""
    response = client.post('/v1/user', json={
        'username': 'incomplete@example.com'
        # Missing password, first_name, last_name
    })
    assert response.status_code == 400

def test_create_user_invalid_email(client, clean_db):
    """Test user creation with invalid email."""
    response = client.post('/v1/user', json={
        'username': 'invalid-email',
        'password': 'password123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    assert response.status_code == 400

def test_create_user_duplicate_email(client, clean_db):
    """Test duplicate email prevention."""
    # Create first user
    client.post('/v1/user', json={
        'username': 'duplicate@example.com',
        'password': 'password123',
        'first_name': 'First',
        'last_name': 'User'
    })
    
    # Try duplicate
    response = client.post('/v1/user', json={
        'username': 'duplicate@example.com',
        'password': 'different123',
        'first_name': 'Second',
        'last_name': 'User'
    })
    assert response.status_code == 400

def test_access_without_auth(client, clean_db):
    """Test accessing protected endpoints without auth."""
    response = client.get('/v1/user/1')
    assert response.status_code == 401

def test_invalid_credentials(client, clean_db):
    """Test authentication with wrong credentials."""
    # Create user
    client.post('/v1/user', json={
        'username': 'valid@example.com',
        'password': 'correctpass',
        'first_name': 'Valid',
        'last_name': 'User'
    })
    
    # Wrong password
    wrong_auth = create_auth_header('valid@example.com', 'wrongpass')
    response = client.get('/v1/user/1', headers=wrong_auth)
    assert response.status_code == 401

def test_get_nonexistent_user(client, clean_db):
    """Test getting non-existent user."""
    # Create user for auth
    client.post('/v1/user', json={
        'username': 'tester@example.com',
        'password': 'password123',
        'first_name': 'Tester',
        'last_name': 'User'
    })
    
    auth_headers = create_auth_header('tester@example.com', 'password123')
    response = client.get('/v1/user/99999', headers=auth_headers)
    assert response.status_code == 403

def test_update_nonexistent_user(client, clean_db):
    """Test updating non-existent user."""
    # Create user for auth
    client.post('/v1/user', json={
        'username': 'tester@example.com',
        'password': 'password123',
        'first_name': 'Tester',
        'last_name': 'User'
    })
    
    auth_headers = create_auth_header('tester@example.com', 'password123')
    response = client.put('/v1/user/99999',
                        headers=auth_headers,
                        json={
                            'username': 'updated@example.com',
                            'password': 'newpass',
                            'first_name': 'Updated',
                            'last_name': 'User'
                        })
    assert response.status_code == 403

def test_wrong_http_methods(client, clean_db):
    """Test wrong HTTP methods on user endpoints."""
    # Create user for auth
    client.post('/v1/user', json={
        'username': 'method@example.com',
        'password': 'password123',
        'first_name': 'Method',
        'last_name': 'Test'
    })
    
    auth_headers = create_auth_header('method@example.com', 'password123')
    
    # POST on user ID endpoint (should be GET/PUT only)
    response = client.post('/v1/user/1', headers=auth_headers, json={'test': 'data'})
    assert response.status_code == 405

# =================================================================
# EDGE CASE TESTS
# =================================================================

def test_special_characters_in_names(client, clean_db):
    """Test special characters in user names."""
    response = client.post('/v1/user', json={
        'username': 'special@example.com',
        'password': 'password123',
        'first_name': 'José',
        'last_name': "O'Connor"
    })
    # Should handle gracefully
    assert response.status_code in [201, 400]

def test_data_persistence(client, clean_db):
    """Test data persists correctly."""
    # Create user
    create_response = client.post('/v1/user', json={
        'username': 'persist@example.com',
        'password': 'password123',
        'first_name': 'Persist',
        'last_name': 'Test'
    })
    user_id = create_response.get_json()['id']
    
    # Verify data persisted by retrieving
    auth_headers = create_auth_header('persist@example.com', 'password123')
    get_response = client.get(f'/v1/user/{user_id}', headers=auth_headers)
    
    assert get_response.status_code == 200
    assert get_response.get_json()['username'] == 'persist@example.com'

def test_password_not_in_response(client, clean_db):
    """Test password never appears in API responses."""
    response = client.post('/v1/user', json={
        'username': 'password@example.com',
        'password': 'secret123',
        'first_name': 'Password',
        'last_name': 'Test'
    })
    
    assert response.status_code == 201
    assert 'password' not in response.get_json()

##########################################################################################
    

def test_update_persistence(client, clean_db):
    """Test that updates actually persist to database."""
    # Create user
    create_response = client.post('/v1/user', json={
        'username': 'update_persist@example.com',
        'password': 'password123',
        'first_name': 'Original',
        'last_name': 'Name'
    })
    user_id = create_response.get_json()['id']
    
    # Update user
    auth_headers = create_auth_header('update_persist@example.com', 'password123')
    client.put(f'/v1/user/{user_id}', headers=auth_headers, json={
        'password': 'newpass456',
        'first_name': 'Updated',
        'last_name': 'NewName'
    })
    
    # Use NEW password for verification
    new_auth = create_auth_header('update_persist@example.com', 'newpass456')
    get_response = client.get(f'/v1/user/{user_id}', headers=new_auth)
    data = get_response.get_json()
    assert data['first_name'] == 'Updated'
    assert data['last_name'] == 'NewName'

def test_concurrent_user_operations(client, clean_db):
    """Test multiple operations on same user data."""
    # Create user
    create_response = client.post('/v1/user', json={
        'username': 'concurrent@example.com',
        'password': 'password123',
        'first_name': 'Start',
        'last_name': 'State'
    })
    user_id = create_response.get_json()['id']
    auth_headers = create_auth_header('concurrent@example.com', 'password123')
    
    # Multiple updates
    client.put(f'/v1/user/{user_id}', headers=auth_headers, json={
        'password': 'password123', 'first_name': 'First', 'last_name': 'Update'})
    client.put(f'/v1/user/{user_id}', headers=auth_headers, json={
        'password': 'finalpass789', 'first_name': 'Final', 'last_name': 'State'})
    
    # Use FINAL password for verification
    final_auth = create_auth_header('concurrent@example.com', 'finalpass789')
    final_data = client.get(f'/v1/user/{user_id}', headers=final_auth).get_json()
    assert final_data['first_name'] == 'Final'
    assert final_data['last_name'] == 'State'   

############################################################################################################################
##### user/self testing ###########################################################################################################

def test_get_user_self(client, clean_db):
    """Test GET /v1/user/self."""
    client.post('/v1/user', json={
        'username': 'self@test.com',
        'password': 'pass123',
        'first_name': 'Self',
        'last_name': 'Test'
    })
    
    auth = create_auth_header('self@test.com', 'pass123')
    response = client.get('/v1/user/self', headers=auth)
    assert response.status_code == 200
    assert response.get_json()['username'] == 'self@test.com'

def test_update_user_self(client, clean_db):
    """Test PUT /v1/user/self."""
    client.post('/v1/user', json={
        'username': 'self@test.com',
        'password': 'pass123',
        'first_name': 'Original',
        'last_name': 'Name'
    })
    
    auth = create_auth_header('self@test.com', 'pass123')
    response = client.put('/v1/user/self', headers=auth, json={
        'password': 'pass123',
        'first_name': 'Updated',
        'last_name': 'Name'
    })
    assert response.status_code in [200, 204]


def test_auth_malformed_header(client, clean_db):
    """Test malformed authorization header."""
    # Create user first
    client.post('/v1/user', json={
        'username': 'test@example.com',
        'password': 'pass123',
        'first_name': 'Test',
        'last_name': 'User'
    })
    
    # Invalid base64
    response = client.get('/v1/user/1', headers={'Authorization': 'Basic !!invalid!!'})
    assert response.status_code == 401
    
    # Missing password (only email)
    import base64
    invalid_creds = base64.b64encode(b'test@example.com').decode()
    response = client.get('/v1/user/1', headers={'Authorization': f'Basic {invalid_creds}'})
    assert response.status_code == 401

def test_concurrent_user_creation(client, clean_db):
    """Test handling multiple simultaneous operations."""
    import threading
    results = []
    
    def create_user(email):
        response = client.post('/v1/user', json={
            'username': email, 'password': 'pass123',
            'first_name': 'Test', 'last_name': 'User'
        })
        results.append(response.status_code)
    
    threads = [threading.Thread(target=create_user, args=(f'user{i}@test.com',)) for i in range(3)]
    for t in threads: t.start()
    for t in threads: t.join()
    
    assert all(code == 201 for code in results)

def test_user_creation_valid_combinations(client, clean_db):
    """Test user creation with various valid input combinations."""
    valid_combinations = [
        {'username': 'short@x.co', 'password': 'pass', 'first_name': 'A', 'last_name': 'B'},
        {'username': 'long.email.address@subdomain.example.com', 'password': 'VeryLongPassword123!', 'first_name': 'VeryLongFirstName', 'last_name': 'VeryLongLastName'},
        {'username': 'numbers123@test456.com', 'password': 'pass123', 'first_name': 'First123', 'last_name': 'Last456'}
    ]
    
    for combo in valid_combinations:
        response = client.post('/v1/user', json=combo)
        assert response.status_code == 201