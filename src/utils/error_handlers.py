from flask import jsonify, current_app
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from pymysql.err import Error as PyMySQLError
from functools import wraps

def handle_database_error(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except IntegrityError as e:
            current_app.logger.error(f"Database integrity error: {str(e)}")
            if "Duplicate entry" in str(e):
                return jsonify({'error': 'Resource already exists'}), 400
            return jsonify({'error': 'Database integrity violation'}), 400
        except PyMySQLError as e:
            current_app.logger.error(f"MySQL connection error: {str(e)}")
            return jsonify({'error': 'Database service unavailable'}), 503
        except SQLAlchemyError as e:
            current_app.logger.error(f"Database error: {str(e)}")
            return jsonify({'error': 'Database service unavailable'}), 503
        except Exception as e:
            current_app.logger.error(f"Unexpected error: {str(e)}")
            return jsonify({'error': 'Internal server error'}), 500
    return wrapper

def validate_json_request(required_fields=None):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            from flask import request
            
            if not request.is_json:
                return jsonify({'error': 'Content-Type must be application/json'}), 400
            
            try:
                data = request.get_json(force=True)
            except Exception:
                return jsonify({'error': 'Invalid JSON format'}), 400
            
            if data is None:
                return jsonify({'error': 'Request body cannot be empty'}), 400
            
            if required_fields:
                missing_fields = [field for field in required_fields if field not in data]
                if missing_fields:
                    return jsonify({'error': f'Missing required fields: {", ".join(missing_fields)}'}), 400
            
            return func(*args, **kwargs)
        return wrapper
    return decorator