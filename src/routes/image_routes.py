from flask import request, jsonify, g, current_app
from werkzeug.utils import secure_filename
from models.image import Image
from models.product import Product
from models import db
from middleware.auth import require_auth
from utils.error_handlers import handle_database_error
from utils.s3_service import S3Service
from utils.metrics import track_api_metrics, track_s3_operation


ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

def register_image_routes(app):
    s3_service = S3Service()
    
    @app.route('/v1/product/<int:product_id>/image', methods=['POST'])
    @require_auth
    @track_api_metrics('api.image.upload')  
    @handle_database_error
    def upload_image(product_id):
        current_app.logger.info(f"Upload image request for product {product_id}")
        
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        if product.owner_user_id != g.current_user.id:
            return jsonify({'error': 'Forbidden'}), 403
        
        if 'image' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['image']
        if not file.filename or file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in ALLOWED_EXTENSIONS:
            return jsonify({'error': 'Invalid file type. Allowed: jpeg, jpg, png'}), 400
        
        file_content = file.read()
        safe_filename = secure_filename(file.filename)
        
        try:
            s3_key = s3_service.upload_file(file_content, g.current_user.id, product_id, safe_filename)
            current_app.logger.info(f"Uploaded to S3: {s3_key}")
        except Exception as e:
            current_app.logger.error(f"S3 upload failed: {str(e)}")
            return jsonify({'error': 'Failed to upload file'}), 500
        
        image = Image(
            product_id=product_id,
            file_name=safe_filename,
            s3_bucket_path=s3_key
        )
        
        db.session.add(image)
        db.session.commit()
        
        return jsonify(image.to_dict()), 201
    
    @app.route('/v1/product/<int:product_id>/image', methods=['GET'])
    @handle_database_error
    def get_product_images(product_id):
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        images = Image.query.filter_by(product_id=product_id).all()
        return jsonify([image.to_dict() for image in images]), 200
    
    @app.route('/v1/product/<int:product_id>/image/<int:image_id>', methods=['GET'])
    @handle_database_error
    def get_image_details(product_id, image_id):
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        image = Image.query.get(image_id)
        if not image:
            return jsonify({'error': 'Image not found'}), 404
        if image.product_id != product_id:
            return jsonify({'error': 'Image does not belong to this product'}), 400
        
        return jsonify(image.to_dict()), 200
    
    @app.route('/v1/product/<int:product_id>/image/<int:image_id>', methods=['DELETE'])
    @require_auth
    @handle_database_error
    def delete_image(product_id, image_id):
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        if product.owner_user_id != g.current_user.id:
            return jsonify({'error': 'Forbidden'}), 403
        
        image = Image.query.get(image_id)
        if not image:
            return jsonify({'error': 'Image not found'}), 404
        if image.product_id != product_id:
            return jsonify({'error': 'Image does not belong to this product'}), 400
        
        s3_key = image.s3_bucket_path
        db.session.delete(image)
        db.session.commit()
        
        try:
            s3_service.delete_file(s3_key)
        except Exception as e:
            current_app.logger.error(f"S3 deletion failed: {str(e)}")
            # Image already deleted from DB, so continue
        
        return '', 204