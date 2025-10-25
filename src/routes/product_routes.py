from flask import request, jsonify, g
from models.product import Product
from models import db
from middleware.auth import require_auth
from utils.error_handlers import handle_database_error, validate_json_request
from utils.metrics import track_api_metrics

def register_product_routes(app):
    
    @app.route('/v1/product', methods=['POST'])
    @require_auth
    @track_api_metrics('api.product.create')
    @validate_json_request(['name', 'description', 'sku', 'manufacturer', 'quantity'])
    @handle_database_error
    def create_product():
        data = request.get_json()
        if data.get('quantity', 0) > 100:
            return jsonify({'error': 'Quantity cannot exceed 100'}), 400
        
        try:
            product = Product(
                name=data['name'],
                description=data['description'],
                sku=data['sku'],
                manufacturer=data['manufacturer'],
                quantity=data['quantity'],
                owner_user_id=g.current_user.id
            )
            
            db.session.add(product)
            db.session.commit()
            
            return jsonify(product.to_dict()), 201
            
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
    
    @app.route('/v1/product/<int:product_id>', methods=['GET'])
    @track_api_metrics('api.product.get')
    @handle_database_error
    def get_product(product_id):
        product = Product.query.get(product_id)
        
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        return jsonify(product.to_dict()), 200
    
    @app.route('/v1/product/<int:product_id>', methods=['PUT'])
    @require_auth
    @track_api_metrics('api.product.update.full')
    @validate_json_request(['name', 'description', 'sku', 'manufacturer', 'quantity'])
    @handle_database_error
    def update_product_full(product_id):
        product = Product.query.get(product_id)
        
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        if product.owner_user_id != g.current_user.id:
            return jsonify({'error': 'Forbidden'}), 403
        
        data = request.get_json()
        if 'quantity' in data and data['quantity'] > 100:
            return jsonify({'error': 'Quantity cannot exceed 100'}), 400
        
        try:
            product.update_product(**data)
            db.session.commit()
            
            return jsonify(product.to_dict()), 200
            
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
    
    @app.route('/v1/product/<int:product_id>', methods=['PATCH'])
    @require_auth
    @track_api_metrics('api.product.update.partial')
    @validate_json_request()
    @handle_database_error
    def update_product_partial(product_id):
        product = Product.query.get(product_id)
        
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        if product.owner_user_id != g.current_user.id:
            return jsonify({'error': 'Forbidden'}), 403
        
        data = request.get_json()
        if 'quantity' in data and data['quantity'] > 100:
            return jsonify({'error': 'Quantity cannot exceed 100'}), 400
        
        try:
            product.update_product(**data)
            db.session.commit()
            
            return jsonify(product.to_dict()), 200
            
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
    
    @app.route('/v1/product/<int:product_id>', methods=['DELETE'])
    @require_auth
    @track_api_metrics('api.product.delete')
    @handle_database_error
    def delete_product(product_id):
        product = Product.query.get(product_id)
        
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        if product.owner_user_id != g.current_user.id:
            return jsonify({'error': 'Forbidden'}), 403
        
        db.session.delete(product)
        db.session.commit()
        
        return '', 204