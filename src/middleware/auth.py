import base64
from functools import wraps
from flask import request, jsonify, g, current_app
from models.user import User
from utils.error_handlers import handle_database_error

def require_auth(f):
    @wraps(f)
    @handle_database_error
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        
        if not auth_header:
            return jsonify({'error': 'Authorization header required'}), 401
        
        try:
            if not auth_header.startswith('Basic '):
                return jsonify({'error': 'Basic authentication required'}), 401
            
            credentials = auth_header[6:]
            decoded = base64.b64decode(credentials).decode('utf-8')
            
            if ':' not in decoded:
                return jsonify({'error': 'Invalid authorization format'}), 401
                
            username, password = decoded.split(':', 1)
            
            if not username or not password:
                return jsonify({'error': 'Username and password required'}), 401
            
        except (ValueError, TypeError, UnicodeDecodeError) as e:
            current_app.logger.warning(f"Auth header parsing error: {str(e)}")
            return jsonify({'error': 'Invalid authorization header format'}), 401
        
        user = User.query.filter_by(username=username.lower()).first()
        if not user or not user.check_password(password):
            return jsonify({'error': 'Invalid credentials'}), 401
        
        g.current_user = user
        return f(*args, **kwargs)
    
    return decorated_function

def get_current_user():
    return getattr(g, 'current_user', None)