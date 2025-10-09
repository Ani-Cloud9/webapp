from flask import request, jsonify, g
from models.user import User
from models import db
from middleware.auth import require_auth
from utils.error_handlers import handle_database_error, validate_json_request

def register_user_routes(app):
    
    @app.route('/v1/user', methods=['POST'])
    @validate_json_request(['username', 'password', 'first_name', 'last_name'])
    @handle_database_error
    def create_user():
        data = request.get_json()
        
        try:
            user = User(
                username=data['username'],
                password=data['password'],
                first_name=data['first_name'],
                last_name=data['last_name']
            )
            
            db.session.add(user)
            db.session.commit()
            
            return jsonify(user.to_dict()), 201
            
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
    
    @app.route('/v1/user/self', methods=['GET'])
    @require_auth
    @handle_database_error
    def get_user_info():
        return jsonify(g.current_user.to_dict()), 200
    
    @app.route('/v1/user/self', methods=['PUT'])
    @require_auth
    @validate_json_request()
    @handle_database_error
    def update_user_info():
        data = request.get_json()
        
        try:
            g.current_user.update_info(**data)
            db.session.commit()
            return jsonify(g.current_user.to_dict()), 200
            
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
        
    @app.route('/v1/user/<int:userid>', methods=['GET'])
    @require_auth
    @handle_database_error
    def get_user_by_id(userid):
        if g.current_user.id != userid:
            return jsonify({'error': 'Forbidden'}), 403
    
        return jsonify(g.current_user.to_dict()), 200

    @app.route('/v1/user/<int:userid>', methods=['PUT'])
    @require_auth
    @validate_json_request()
    @handle_database_error
    def update_user_by_id(userid):
        if g.current_user.id != userid:
            return jsonify({'error': 'Forbidden'}), 403
    
        data = request.get_json()
    
        try:
            g.current_user.update_info(**data)
            db.session.commit()
            return '', 204
        
        except ValueError as e:
            return jsonify({'error': str(e)}), 400