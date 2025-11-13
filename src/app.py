import os
import logging
import sys
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from models import init_app, db
from models.user import User
from models.product import Product
from models.health_check import HealthCheck  
from models.image import Image
from routes.image_routes import register_image_routes

load_dotenv()

def create_app():
    app = Flask(__name__)

    # ============ Configure Logging ============
    # Remove default Flask handlers
    app.logger.handlers.clear()
    
    # Set up formatter
    formatter = logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [%(pathname)s:%(lineno)d]'
    )
    
    # Handler for INFO and WARNING AND ERROR→ stdout → app.log
    info_handler = logging.StreamHandler(sys.stdout)
    info_handler.setLevel(logging.INFO)
    info_handler.setFormatter(formatter)
    #info_handler.addFilter(lambda record: record.levelno < logging.ERROR)
    
    # Handler for ERROR and CRITICAL → stderr → error.log
    error_handler = logging.StreamHandler(sys.stderr)
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    
    # Add handlers to app logger
    app.logger.addHandler(info_handler)
    app.logger.addHandler(error_handler)
    app.logger.setLevel(logging.INFO)
    
    # Prevent propagation to avoid duplicate logs
    app.logger.propagate = False
    
    app.logger.info('=' * 50)
    app.logger.info('CSYE6225 Application Starting...')
    app.logger.info('=' * 50)
    # ==========================================

    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
    
    init_app(app)

    with app.app_context():
        try:
            db.create_all()
            app.logger.info("Database tables created successfully!")
            test_result = db.session.execute(db.text("SELECT 1")).fetchone()
            app.logger.info("Database connectivity verified!")
        except Exception as e:
            app.logger.error(f"Database setup failed: {str(e)}", exc_info=True)
            raise e
    
    @app.before_request
    def restrict_methods():
        import re
        
        allowed_methods = {
            '/healthz': ['GET'],
            '/v1/user': ['POST'],
            '/v1/user/self': ['GET', 'PUT'],
            '/v1/user/validateEmail': ['GET']
        }
        
        path = request.path
        method = request.method

        if path in allowed_methods and method not in allowed_methods[path]:
            app.logger.warning(f"Method {method} not allowed for path {path}")
            return '', 405
        
        user_id_pattern = re.match(r'^/v1/user/(\d+)$', path)
        if user_id_pattern and method not in ['GET', 'PUT']:
            return '', 405
        
        product_id_pattern = re.match(r'^/v1/product/(\d+)$', path)
        if product_id_pattern and method not in ['GET', 'PUT', 'PATCH', 'DELETE']:
            return '', 405
        
        product_base_pattern = re.match(r'^/v1/product$', path)
        if product_base_pattern and method not in ['POST']:
            return '', 405
        
    from routes.user_routes import register_user_routes
    from routes.product_routes import register_product_routes
    
    register_user_routes(app)
    register_product_routes(app)
    register_image_routes(app)

    @app.errorhandler(500)
    def internal_server_error(e):
        app.logger.error(f"Internal server error: {str(e)}", exc_info=True)
        return jsonify({'error': 'Internal server error'}), 500
    
    @app.errorhandler(404)
    def not_found(e):
        app.logger.warning(f"Resource not found: {request.path}")
        return jsonify({'error': 'Resource not found'}), 404
    
    @app.route('/healthz', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS'])
    def health_check():
        if request.method != 'GET':
            return '', 405
    
        if request.get_data() or request.args:
            return '', 400
    
        try:
            check = HealthCheck()
            db.session.add(check)
            db.session.commit()
            
            return '', 200, {'Cache-Control': 'no-cache'}
        except Exception as e:
            app.logger.error(f"Health check failed: {str(e)}")
            db.session.rollback()
            return '', 503
    
    app.logger.info('Application initialized successfully')
    return app


if __name__ == '__main__':
    app = create_app()
    port = int(os.getenv('FLASK_PORT', 8080))
    app.logger.info(f'Starting Flask server on port {port}')
    app.run(debug=True, host='0.0.0.0', port=port)