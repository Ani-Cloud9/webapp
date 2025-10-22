import base64
import io

def create_auth_header(email, password):
    """Helper to create Basic Authentication header."""
    credentials = base64.b64encode(f"{email}:{password}".encode()).decode()
    return {'Authorization': f'Basic {credentials}'}

def create_test_user(client, email="user@test.com", password="pass123"):
    """Helper to create and authenticate user."""
    client.post('/v1/user', json={
        'username': email, 
        'password': password, 
        'first_name': 'Test', 
        'last_name': 'User'
    })
    return create_auth_header(email, password)

def create_test_product(client, auth, sku='SKU001'):
    """Helper to create a product."""
    response = client.post('/v1/product', headers=auth, json={
        'name': 'Test Product',
        'description': 'Description',
        'sku': sku,
        'manufacturer': 'Manufacturer',
        'quantity': 10
    })
    return response.get_json()['id']

def create_test_image(filename='test.jpg'):
    """Helper to create a fake image file."""
    return (io.BytesIO(b"fake image content"), filename)

# =============================================================================
# POSITIVE TESTS - Happy Path Scenarios
# =============================================================================

def test_upload_image_success(client, clean_db):
    """Test successful image upload by product owner."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 201
    data = response.get_json()
    assert 'image_id' in data
    assert data['product_id'] == product_id
    assert data['file_name'] == 'test.jpg'
    assert 's3_bucket_path' in data
    assert 'date_created' in data
    assert 'users/' in data['s3_bucket_path']  # Check partitioning exists

def test_upload_jpeg_extension(client, clean_db):
    """Test upload with .jpeg extension (assignment requires jpeg, jpg, png)."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': create_test_image('photo.jpeg')},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 201
    assert response.get_json()['file_name'] == 'photo.jpeg'

def test_upload_png_extension(client, clean_db):
    """Test upload with .png extension."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': create_test_image('image.png')},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 201
    assert response.get_json()['file_name'] == 'image.png'

def test_get_all_product_images(client, clean_db):
    """Test retrieving list of all images for a product."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    # Upload 3 images
    for i in range(3):
        client.post(
            f'/v1/product/{product_id}/image',
            headers=auth,
            data={'image': create_test_image(f'img{i}.jpg')},
            content_type='multipart/form-data'
        )
    
    response = client.get(f'/v1/product/{product_id}/image')
    
    assert response.status_code == 200
    images = response.get_json()
    assert len(images) == 3
    assert all('image_id' in img for img in images)
    assert all(img['product_id'] == product_id for img in images)

def test_get_empty_image_list(client, clean_db):
    """Test getting images for product with no images returns empty list."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.get(f'/v1/product/{product_id}/image')
    
    assert response.status_code == 200
    assert response.get_json() == []

def test_get_specific_image_details(client, clean_db):
    """Test retrieving details of a specific image."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    upload_response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    image_id = upload_response.get_json()['image_id']
    
    response = client.get(f'/v1/product/{product_id}/image/{image_id}')
    
    assert response.status_code == 200
    data = response.get_json()
    assert data['image_id'] == image_id
    assert data['product_id'] == product_id
    assert data['file_name'] == 'test.jpg'

def test_delete_image_success(client, clean_db):
    """Test successful hard delete of image (from both DB and S3)."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    upload_response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    image_id = upload_response.get_json()['image_id']
    
    response = client.delete(f'/v1/product/{product_id}/image/{image_id}', headers=auth)
    
    assert response.status_code == 204
    assert response.data == b''
    
    # Verify image is actually deleted
    get_response = client.get(f'/v1/product/{product_id}/image/{image_id}')
    assert get_response.status_code == 404

def test_multiple_users_same_filename(client, clean_db):
    """Test UUID partitioning - different users can upload files with same name."""
    # User 1 uploads photo.jpg
    auth1 = create_test_user(client, 'user1@test.com')
    product1_id = create_test_product(client, auth1, 'SKU001')
    response1 = client.post(
        f'/v1/product/{product1_id}/image',
        headers=auth1,
        data={'image': create_test_image('photo.jpg')},
        content_type='multipart/form-data'
    )
    
    # User 2 uploads photo.jpg (same filename)
    auth2 = create_test_user(client, 'user2@test.com')
    product2_id = create_test_product(client, auth2, 'SKU002')
    response2 = client.post(
        f'/v1/product/{product2_id}/image',
        headers=auth2,
        data={'image': create_test_image('photo.jpg')},
        content_type='multipart/form-data'
    )
    
    # Both uploads should succeed
    assert response1.status_code == 201
    assert response2.status_code == 201
    
    # S3 paths must be different (UUID ensures uniqueness)
    path1 = response1.get_json()['s3_bucket_path']
    path2 = response2.get_json()['s3_bucket_path']
    assert path1 != path2
    
    # Verify different user partitioning in paths
    assert 'users/' in path1 and 'users/' in path2
    assert path1.split('/')[1] != path2.split('/')[1]  # Different user IDs

def test_multiple_images_per_product(client, clean_db):
    """Test uploading multiple images to the same product."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    # Upload 5 images to same product
    image_ids = []
    for i in range(5):
        response = client.post(
            f'/v1/product/{product_id}/image',
            headers=auth,
            data={'image': create_test_image(f'image{i}.jpg')},
            content_type='multipart/form-data'
        )
        assert response.status_code == 201
        image_ids.append(response.get_json()['image_id'])
    
    # Verify all 5 exist
    list_response = client.get(f'/v1/product/{product_id}/image')
    assert len(list_response.get_json()) == 5
    
    # Verify each has unique image_id
    assert len(set(image_ids)) == 5

# =============================================================================
# NEGATIVE TESTS - Authentication & Authorization
# =============================================================================

def test_upload_image_no_authentication(client, clean_db):
    """Test upload without authentication fails."""
    response = client.post(
        '/v1/product/1/image',
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 401

def test_upload_image_not_product_owner(client, clean_db):
    """Test user cannot upload images to products they don't own."""
    # User 1 creates product
    auth1 = create_test_user(client, 'owner@test.com')
    product_id = create_test_product(client, auth1)
    
    # User 2 tries to upload to User 1's product
    auth2 = create_test_user(client, 'hacker@test.com')
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth2,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 403

def test_delete_image_no_authentication(client, clean_db):
    """Test delete without authentication fails."""
    response = client.delete('/v1/product/1/image/1')
    assert response.status_code == 401

def test_delete_image_not_product_owner(client, clean_db):
    """Test user cannot delete images from products they don't own."""
    # User 1 creates product and uploads image
    auth1 = create_test_user(client, 'owner@test.com')
    product_id = create_test_product(client, auth1)
    upload_response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth1,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    image_id = upload_response.get_json()['image_id']
    
    # User 2 tries to delete User 1's image
    auth2 = create_test_user(client, 'hacker@test.com')
    response = client.delete(f'/v1/product/{product_id}/image/{image_id}', headers=auth2)
    
    assert response.status_code == 403

# =============================================================================
# NEGATIVE TESTS - Invalid Inputs
# =============================================================================

def test_upload_invalid_file_extension_txt(client, clean_db):
    """Test .txt file is rejected."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': (io.BytesIO(b"content"), 'document.txt')},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 400

def test_upload_invalid_file_extension_pdf(client, clean_db):
    """Test .pdf file is rejected."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': (io.BytesIO(b"content"), 'file.pdf')},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 400

def test_upload_invalid_file_extension_gif(client, clean_db):
    """Test .gif file is rejected (not in allowed list)."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': (io.BytesIO(b"content"), 'animation.gif')},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 400

def test_upload_no_file_provided(client, clean_db):
    """Test upload with no file in request fails."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 400

def test_upload_empty_filename(client, clean_db):
    """Test upload with empty filename fails."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': (io.BytesIO(b"content"), '')},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 400

def test_upload_no_extension(client, clean_db):
    """Test file without extension is rejected."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': (io.BytesIO(b"content"), 'noextension')},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 400

def test_upload_product_not_found(client, clean_db):
    """Test upload to non-existent product fails."""
    auth = create_test_user(client)
    
    response = client.post(
        '/v1/product/99999/image',
        headers=auth,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 404

def test_get_images_product_not_found(client, clean_db):
    """Test getting images for non-existent product fails."""
    response = client.get('/v1/product/99999/image')
    assert response.status_code == 404

def test_get_image_details_image_not_found(client, clean_db):
    """Test getting non-existent image fails."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.get(f'/v1/product/{product_id}/image/99999')
    assert response.status_code == 404

def test_get_image_details_product_not_found(client, clean_db):
    """Test getting image for non-existent product fails."""
    response = client.get('/v1/product/99999/image/1')
    assert response.status_code == 404

def test_get_image_wrong_product(client, clean_db):
    """Test accessing image via wrong product_id fails."""
    auth = create_test_user(client)
    
    # Create two products
    product1_id = create_test_product(client, auth, 'SKU001')
    product2_id = create_test_product(client, auth, 'SKU002')
    
    # Upload image to product1
    upload_response = client.post(
        f'/v1/product/{product1_id}/image',
        headers=auth,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    image_id = upload_response.get_json()['image_id']
    
    # Try to access via product2
    response = client.get(f'/v1/product/{product2_id}/image/{image_id}')
    assert response.status_code == 400

def test_delete_image_not_found(client, clean_db):
    """Test deleting non-existent image fails."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    response = client.delete(f'/v1/product/{product_id}/image/99999', headers=auth)
    assert response.status_code == 404

def test_delete_image_product_not_found(client, clean_db):
    """Test deleting image from non-existent product fails."""
    auth = create_test_user(client)
    
    response = client.delete('/v1/product/99999/image/1', headers=auth)
    assert response.status_code == 404

def test_delete_image_wrong_product(client, clean_db):
    """Test deleting image via wrong product_id fails."""
    auth = create_test_user(client)
    
    product1_id = create_test_product(client, auth, 'SKU001')
    product2_id = create_test_product(client, auth, 'SKU002')
    
    upload_response = client.post(
        f'/v1/product/{product1_id}/image',
        headers=auth,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    image_id = upload_response.get_json()['image_id']
    
    response = client.delete(f'/v1/product/{product2_id}/image/{image_id}', headers=auth)
    assert response.status_code == 400

# =============================================================================
# EDGE CASES - Database Relationships & Cascading
# =============================================================================

def test_product_deletion_cascades_to_images(client, clean_db):
    """Test deleting product also deletes all its images (CASCADE)."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    # Upload 3 images
    for i in range(3):
        client.post(
            f'/v1/product/{product_id}/image',
            headers=auth,
            data={'image': create_test_image(f'img{i}.jpg')},
            content_type='multipart/form-data'
        )
    
    # Delete product
    delete_response = client.delete(f'/v1/product/{product_id}', headers=auth)
    assert delete_response.status_code == 204
    
    # Verify images endpoint also fails (product gone)
    images_response = client.get(f'/v1/product/{product_id}/image')
    assert images_response.status_code == 404

def test_image_metadata_fields_readonly(client, clean_db):
    """Test all image fields are read-only (no update endpoint should exist)."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    upload_response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': create_test_image()},
        content_type='multipart/form-data'
    )
    image_id = upload_response.get_json()['image_id']
    
    # Try PUT (should not be allowed)
    put_response = client.put(
        f'/v1/product/{product_id}/image/{image_id}',
        headers=auth,
        json={'file_name': 'hacked.jpg'}
    )
    assert put_response.status_code in [404, 405]  # No such endpoint
    
    # Try PATCH (should not be allowed)
    patch_response = client.patch(
        f'/v1/product/{product_id}/image/{image_id}',
        headers=auth,
        json={'file_name': 'hacked.jpg'}
    )
    assert patch_response.status_code in [404, 405]  # No such endpoint

def test_special_characters_in_filename_sanitized(client, clean_db):
    """Test secure_filename sanitizes dangerous filenames."""
    auth = create_test_user(client)
    product_id = create_test_product(client, auth)
    
    # Filename with special characters and spaces
    response = client.post(
        f'/v1/product/{product_id}/image',
        headers=auth,
        data={'image': (io.BytesIO(b"content"), '../../../hack me!@#$.jpg')},
        content_type='multipart/form-data'
    )
    
    assert response.status_code == 201
    saved_filename = response.get_json()['file_name']
    # secure_filename should sanitize it
    assert '../' not in saved_filename
    assert saved_filename != '../../../hack me!@#$.jpg'