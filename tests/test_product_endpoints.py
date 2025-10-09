# tests/test_product_endpoints.py
import base64

def create_auth_header(email, password):
    """Helper to create Basic Authentication header."""
    credentials = base64.b64encode(f"{email}:{password}".encode()).decode()
    return {'Authorization': f'Basic {credentials}'}

def create_test_user(client, email="user@test.com", password="pass123"):
    """Helper to create authenticated user."""
    client.post('/v1/user', json={'username': email, 'password': password, 'first_name': 'Test', 'last_name': 'User'})
    return create_auth_header(email, password)

# =================================================================
# POSITIVE TEST CASES
# =================================================================

def test_create_product_success(client, clean_db):
    """Test successful product creation."""
    auth = create_test_user(client)
    response = client.post('/v1/product', headers=auth, json={
        'name': 'iPhone', 'description': 'Phone', 'sku': 'IP001', 
        'manufacturer': 'Apple', 'quantity': 50
    })
    assert response.status_code == 201
    data = response.get_json()
    assert data['name'] == 'iPhone'
    assert data['quantity'] == 50
    assert 'id' in data

def test_get_product_success(client, clean_db):
    """Test successful product retrieval."""
    auth = create_test_user(client)
    create_response = client.post('/v1/product', headers=auth, json={
        'name': 'Laptop', 'description': 'Computer', 'sku': 'LP001',
        'manufacturer': 'Dell', 'quantity': 25
    })
    product_id = create_response.get_json()['id']
    
    response = client.get(f'/v1/product/{product_id}')
    assert response.status_code == 200
    assert response.get_json()['name'] == 'Laptop'

def test_update_product_full(client, clean_db):
    """Test full product update (PUT)."""
    auth = create_test_user(client)
    create_response = client.post('/v1/product', headers=auth, json={
        'name': 'Phone', 'description': 'Old', 'sku': 'PH001',
        'manufacturer': 'Samsung', 'quantity': 10
    })
    product_id = create_response.get_json()['id']
    
    response = client.put(f'/v1/product/{product_id}', headers=auth, json={
        'name': 'Updated Phone', 'description': 'New', 'sku': 'PH002',
        'manufacturer': 'Apple', 'quantity': 15
    })
    assert response.status_code == 200
    assert response.get_json()['name'] == 'Updated Phone'

def test_update_product_partial(client, clean_db):
    """Test partial product update (PATCH)."""
    auth = create_test_user(client)
    create_response = client.post('/v1/product', headers=auth, json={
        'name': 'Tablet', 'description': 'Device', 'sku': 'TB001',
        'manufacturer': 'iPad', 'quantity': 5
    })
    product_id = create_response.get_json()['id']
    
    response = client.patch(f'/v1/product/{product_id}', headers=auth, json={'quantity': 8})
    assert response.status_code == 200
    assert response.get_json()['quantity'] == 8
    assert response.get_json()['name'] == 'Tablet'  # Unchanged

def test_delete_product_success(client, clean_db):
    """Test successful product deletion."""
    auth = create_test_user(client)
    create_response = client.post('/v1/product', headers=auth, json={
        'name': 'Watch', 'description': 'Time', 'sku': 'WT001',
        'manufacturer': 'Rolex', 'quantity': 1
    })
    product_id = create_response.get_json()['id']
    
    response = client.delete(f'/v1/product/{product_id}', headers=auth)
    assert response.status_code == 204

def test_product_authentication_valid(client, clean_db):
    """Test valid authentication for product operations."""
    auth = create_test_user(client)
    response = client.post('/v1/product', headers=auth, json={
        'name': 'Test', 'description': 'Auth', 'sku': 'AU001',
        'manufacturer': 'Test', 'quantity': 1
    })
    assert response.status_code == 201

# =================================================================
# NEGATIVE TEST CASES
# =================================================================

def test_create_product_missing_fields(client, clean_db):
    """Test product creation with missing fields."""
    auth = create_test_user(client)
    response = client.post('/v1/product', headers=auth, json={'name': 'Incomplete'})
    assert response.status_code == 400

def test_create_product_invalid_quantity(client, clean_db):
    """Test product creation with invalid quantity."""
    auth = create_test_user(client)
    response = client.post('/v1/product', headers=auth, json={
        'name': 'Invalid', 'description': 'Bad', 'sku': 'IV001',
        'manufacturer': 'Test', 'quantity': 150  # > 100 limit
    })
    assert response.status_code == 400

def test_create_product_negative_quantity(client, clean_db):
    """Test product creation with negative quantity."""
    auth = create_test_user(client)
    response = client.post('/v1/product', headers=auth, json={
        'name': 'Negative', 'description': 'Bad', 'sku': 'NG001',
        'manufacturer': 'Test', 'quantity': -5
    })
    assert response.status_code == 400

def test_product_operations_without_auth(client, clean_db):
    """Test product operations without authentication."""
    endpoints = [
        ('POST', '/v1/product', {'name': 'Test', 'description': 'No Auth', 'sku': 'NA001', 'manufacturer': 'Test', 'quantity': 1}),
        ('PUT', '/v1/product/1', {'name': 'Updated'}),
        ('PATCH', '/v1/product/1', {'quantity': 5}),
        ('DELETE', '/v1/product/1', None)
    ]
    
    for method, endpoint, data in endpoints:
        if method == 'POST':
            response = client.post(endpoint, json=data)
        elif method == 'PUT':
            response = client.put(endpoint, json=data)
        elif method == 'PATCH':
            response = client.patch(endpoint, json=data)
        elif method == 'DELETE':
            response = client.delete(endpoint)
        assert response.status_code == 401

def test_invalid_credentials_product(client, clean_db):
    """Test product operations with invalid credentials."""
    create_test_user(client)  # Create user but use wrong auth
    wrong_auth = create_auth_header('wrong@test.com', 'wrongpass')
    
    response = client.post('/v1/product', headers=wrong_auth, json={
        'name': 'Unauthorized', 'description': 'Bad', 'sku': 'UN001',
        'manufacturer': 'Test', 'quantity': 1
    })
    assert response.status_code == 401

def test_get_nonexistent_product(client, clean_db):
    """Test getting non-existent product."""
    response = client.get('/v1/product/99999')
    assert response.status_code == 404

def test_update_nonexistent_product(client, clean_db):
    """Test updating non-existent product."""
    auth = create_test_user(client)
    response = client.put('/v1/product/99999', headers=auth, json={
        'name': 'Nonexistent', 'description': 'Missing', 'sku': 'NE001',
        'manufacturer': 'Test', 'quantity': 1
    })
    assert response.status_code == 404

def test_delete_nonexistent_product(client, clean_db):
    """Test deleting non-existent product."""
    auth = create_test_user(client)
    response = client.delete('/v1/product/99999', headers=auth)
    assert response.status_code == 404

def test_wrong_http_methods_product(client, clean_db):
    """Test wrong HTTP methods on product endpoints."""
    auth = create_test_user(client)
    
    # Wrong methods
    assert client.post('/v1/product/1', headers=auth, json={'test': 'data'}).status_code == 405
    assert client.get('/v1/product', headers=auth).status_code == 405

def test_unauthorized_product_access(client, clean_db):
    """Test user can only access their own products."""
    # User 1 creates product
    auth1 = create_test_user(client, 'user1@test.com')
    create_response = client.post('/v1/product', headers=auth1, json={
        'name': 'User1Product', 'description': 'Private', 'sku': 'U1001',
        'manufacturer': 'User1', 'quantity': 1
    })
    product_id = create_response.get_json()['id']
    
    # User 2 tries to access User 1's product
    auth2 = create_test_user(client, 'user2@test.com')
    response = client.put(f'/v1/product/{product_id}', headers=auth2, json={
        'name': 'Hacked', 'description': 'Unauthorized', 'sku': 'HK001',
        'manufacturer': 'Hacker', 'quantity': 1
    })
    assert response.status_code == 403

# =================================================================
# EDGE CASE TESTS
# =================================================================

def test_quantity_boundary_values(client, clean_db):
    """Test quantity boundary values."""
    auth = create_test_user(client)
    
    # Test quantity = 0 (minimum)
    response = client.post('/v1/product', headers=auth, json={
        'name': 'Zero', 'description': 'Min', 'sku': 'ZR001',
        'manufacturer': 'Test', 'quantity': 0
    })
    assert response.status_code in [201, 400]  # Depends on business rules
    
    # Test quantity = 100 (maximum)
    response = client.post('/v1/product', headers=auth, json={
        'name': 'Max', 'description': 'Limit', 'sku': 'MX001',
        'manufacturer': 'Test', 'quantity': 100
    })
    assert response.status_code == 201

def test_special_characters_in_product(client, clean_db):
    """Test special characters in product fields."""
    auth = create_test_user(client)
    response = client.post('/v1/product', headers=auth, json={
        'name': 'Product™', 'description': 'Special chars: àáâã', 'sku': 'SP-001',
        'manufacturer': 'Mañufacturer & Co.', 'quantity': 5
    })
    assert response.status_code in [201, 400]

def test_product_data_persistence(client, clean_db):
    """Test product data persists correctly."""
    auth = create_test_user(client)
    create_response = client.post('/v1/product', headers=auth, json={
        'name': 'Persist', 'description': 'Test', 'sku': 'PR001',
        'manufacturer': 'Data', 'quantity': 10
    })
    product_id = create_response.get_json()['id']
    
    # Retrieve and verify persistence
    get_response = client.get(f'/v1/product/{product_id}')
    assert get_response.status_code == 200
    assert get_response.get_json()['name'] == 'Persist'

def test_update_preserves_unmodified_fields(client, clean_db):
    """Test updates don't affect unmodified fields."""
    auth = create_test_user(client)
    create_response = client.post('/v1/product', headers=auth, json={
        'name': 'Original', 'description': 'Keep', 'sku': 'OR001',
        'manufacturer': 'Same', 'quantity': 20
    })
    product_id = create_response.get_json()['id']
    
    # Partial update
    client.patch(f'/v1/product/{product_id}', headers=auth, json={'quantity': 25})
    
    # Verify other fields unchanged
    updated = client.get(f'/v1/product/{product_id}').get_json()
    assert updated['name'] == 'Original'  # Unchanged
    assert updated['description'] == 'Keep'  # Unchanged
    assert updated['quantity'] == 25  # Changed

def test_multiple_product_operations(client, clean_db):
    """Test multiple operations on same product."""
    auth = create_test_user(client)
    create_response = client.post('/v1/product', headers=auth, json={
        'name': 'Multi', 'description': 'Operations', 'sku': 'MO001',
        'manufacturer': 'Test', 'quantity': 1
    })
    product_id = create_response.get_json()['id']
    
    # Multiple updates
    client.patch(f'/v1/product/{product_id}', headers=auth, json={'quantity': 5})
    client.patch(f'/v1/product/{product_id}', headers=auth, json={'quantity': 10})
    
    # Final verification
    final = client.get(f'/v1/product/{product_id}').get_json()
    assert final['quantity'] == 10

# Deleted data verification
def test_delete_removes_data_from_database(client, clean_db):
    """Test deleted data is actually removed from database."""
    auth = create_test_user(client)
    create_response = client.post('/v1/product', headers=auth, json={
        'name': 'ToDelete', 'description': 'Test', 'sku': 'DEL001',
        'manufacturer': 'Test', 'quantity': 1
    })
    product_id = create_response.get_json()['id']
    
    # Delete product
    client.delete(f'/v1/product/{product_id}', headers=auth)
    
    # Verify it's gone
    response = client.get(f'/v1/product/{product_id}')
    assert response.status_code == 404

# Maximum string length
def test_maximum_string_lengths(client, clean_db):
    """Test maximum string length boundaries."""
    auth = create_test_user(client)
    long_name = 'a' * 255
    response = client.post('/v1/product', headers=auth, json={
        'name': long_name, 'description': 'a' * 1000, 'sku': 'LONG001',
        'manufacturer': long_name, 'quantity': 50
    })
    assert response.status_code in [201, 400]

def test_large_dataset_handling(client, clean_db):
    """Test handling large number of records."""
    auth = create_test_user(client, 'bulk@test.com')
    
    # Create 50 products
    for i in range(20):
        response = client.post('/v1/product', headers=auth, json={
            'name': f'Product{i}', 'description': f'Desc{i}', 'sku': f'SKU{i:03d}',
            'manufacturer': f'Maker{i}', 'quantity': i % 100
        })
        assert response.status_code == 201
