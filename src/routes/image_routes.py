from flask import request, jsonify, g, current_app
from werkzeug.utils import secure_filename
from models.image import Image
from models.product import Product
from models import db
from middleware.auth import require_auth
from utils.error_handlers import handle_database_error
from utils.s3_service import S3Service
from utils.metrics import track_api_metrics

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

def register_image_routes(app):
    s3_service = S3Service()
    
    @app.route('/v1/product/<int:product_id>/image', methods=['POST'])
    @require_auth
    @track_api_metrics('api.image.upload')
    @handle_database_error
    def upload_image(product_id):
        current_app.logger.info(f"Image upload initiated for product ID: {product_id}")
        
        product = Product.query.get(product_id)
        if not product:
            current_app.logger.warning(f"Product not found for image upload - ID: {product_id}")
            return jsonify({'error': 'Product not found'}), 404
        if product.owner_user_id != g.current_user.id:
            current_app.logger.warning(f"Forbidden image upload attempt - Product ID: {product_id}, User ID: {g.current_user.id}")
            return jsonify({'error': 'Forbidden'}), 403
        
        if 'image' not in request.files:
            current_app.logger.warning(f"No image file in request - Product ID: {product_id}")
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['image']
        if not file.filename or file.filename == '':
            current_app.logger.warning(f"Empty filename received - Product ID: {product_id}")
            return jsonify({'error': 'No file selected'}), 400
        
        if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in ALLOWED_EXTENSIONS:
            current_app.logger.warning(f"Invalid file type: {file.filename} - Product ID: {product_id}")
            return jsonify({'error': 'Invalid file type. Allowed: jpeg, jpg, png'}), 400
        
        file_content = file.read()
        safe_filename = secure_filename(file.filename)
        current_app.logger.info(f"File validated - Name: {safe_filename}, Size: {len(file_content)} bytes")
        
        try:
            s3_key = s3_service.upload_file(file_content, g.current_user.id, product_id, safe_filename)
            current_app.logger.info(f"S3 upload successful - Key: {s3_key}")
        except Exception as e:
            current_app.logger.error(f"S3 upload failed for product {product_id}: {str(e)}")
            return jsonify({'error': 'Failed to upload file'}), 500
        
        image = Image(
            product_id=product_id,
            file_name=safe_filename,
            s3_bucket_path=s3_key
        )
        
        db.session.add(image)
        db.session.commit()
        
        current_app.logger.info(f"Image record created in DB - Image ID: {image.image_id}, Product ID: {product_id}")
        return jsonify(image.to_dict()), 201
    
    @app.route('/v1/product/<int:product_id>/image', methods=['GET'])
    @handle_database_error
    def get_product_images(product_id):
        current_app.logger.info(f"Retrieving all images for product ID: {product_id}")
        
        product = Product.query.get(product_id)
        if not product:
            current_app.logger.warning(f"Product not found - ID: {product_id}")
            return jsonify({'error': 'Product not found'}), 404
        
        images = Image.query.filter_by(product_id=product_id).all()
        current_app.logger.info(f"Retrieved {len(images)} images for product ID: {product_id}")
        
        return jsonify([image.to_dict() for image in images]), 200
    
    @app.route('/v1/product/<int:product_id>/image/<int:image_id>', methods=['GET'])
    @handle_database_error
    def get_image_details(product_id, image_id):
        current_app.logger.info(f"Retrieving image details - Product ID: {product_id}, Image ID: {image_id}")
        
        product = Product.query.get(product_id)
        if not product:
            current_app.logger.warning(f"Product not found - ID: {product_id}")
            return jsonify({'error': 'Product not found'}), 404
        
        image = Image.query.get(image_id)
        if not image:
            current_app.logger.warning(f"Image not found - ID: {image_id}")
            return jsonify({'error': 'Image not found'}), 404
        if image.product_id != product_id:
            current_app.logger.warning(f"Image {image_id} does not belong to product {product_id}")
            return jsonify({'error': 'Image does not belong to this product'}), 400
        
        current_app.logger.info(f"Image details retrieved - Image ID: {image_id}")
        return jsonify(image.to_dict()), 200
    
    @app.route('/v1/product/<int:product_id>/image/<int:image_id>', methods=['DELETE'])
    @require_auth
    @handle_database_error
    def delete_image(product_id, image_id):
        current_app.logger.info(f"Deleting image - Product ID: {product_id}, Image ID: {image_id}")
        
        product = Product.query.get(product_id)
        if not product:
            current_app.logger.warning(f"Product not found for image deletion - ID: {product_id}")
            return jsonify({'error': 'Product not found'}), 404
        if product.owner_user_id != g.current_user.id:
            current_app.logger.warning(f"Forbidden image delete attempt - Product ID: {product_id}")
            return jsonify({'error': 'Forbidden'}), 403
        
        image = Image.query.get(image_id)
        if not image:
            current_app.logger.warning(f"Image not found for deletion - ID: {image_id}")
            return jsonify({'error': 'Image not found'}), 404
        if image.product_id != product_id:
            current_app.logger.warning(f"Image {image_id} does not belong to product {product_id}")
            return jsonify({'error': 'Image does not belong to this product'}), 400
        
        s3_key = image.s3_bucket_path
        
        db.session.delete(image)
        db.session.commit()
        
        current_app.logger.info(f"Image deleted from DB - Image ID: {image_id}")
        
        try:
            s3_service.delete_file(s3_key)
            current_app.logger.info(f"Image deleted from S3 - Key: {s3_key}")
        except Exception as e:
            current_app.logger.error(f"S3 deletion failed for key {s3_key}: {str(e)}")
        
        return '', 204