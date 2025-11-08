from flask import request, jsonify, g, current_app
from models.user import User
from models import db
from middleware.auth import require_auth
from utils.error_handlers import handle_database_error, validate_json_request
from utils.sns_service import SNSService  
from datetime import datetime, timezone


def register_user_routes(app):
    sns_service = SNSService() 
    
    @app.route('/v1/user', methods=['POST'])
    @validate_json_request(['username', 'password', 'first_name', 'last_name'])
    @handle_database_error
    def create_user():
        data = request.get_json()
        current_app.logger.info(f"Creating new user - Username: {data.get('username')}")
        
        try:
            user = User(
                username=data['username'],
                password=data['password'],
                first_name=data['first_name'],
                last_name=data['last_name']
            )
            
            db.session.add(user)
            db.session.commit()
            
            current_app.logger.info(f"User created successfully - ID: {user.id}, Username: {user.username}")
            
            try:
                sns_service.publish_user_verification(user.username, user.verification_token)
            except Exception as e:
                current_app.logger.error(f"SNS publish failed but user created: {str(e)}")
            
            return jsonify(user.to_dict()), 201
            
        except ValueError as e:
            current_app.logger.error(f"User creation validation failed - Username: {data.get('username')}, Error: {str(e)}")
            return jsonify({'error': str(e)}), 400
    
    @app.route('/v1/user/self', methods=['GET'])
    @require_auth
    @handle_database_error
    def get_user_info():
        current_app.logger.info(f"Retrieving user info - User ID: {g.current_user.id}")
        return jsonify(g.current_user.to_dict()), 200
    
    @app.route('/v1/user/self', methods=['PUT'])
    @require_auth
    @validate_json_request()
    @handle_database_error
    def update_user_info():
        data = request.get_json()
        current_app.logger.info(f"Updating user info - User ID: {g.current_user.id}")
        
        try:
            g.current_user.update_info(**data)
            db.session.commit()
            
            current_app.logger.info(f"User info updated successfully - User ID: {g.current_user.id}")
            return jsonify(g.current_user.to_dict()), 200
            
        except ValueError as e:
            current_app.logger.error(f"User update validation failed - User ID: {g.current_user.id}, Error: {str(e)}")
            return jsonify({'error': str(e)}), 400
        
    @app.route('/v1/user/<int:userid>', methods=['GET'])
    @require_auth
    @handle_database_error
    def get_user_by_id(userid):
        current_app.logger.info(f"Retrieving user by ID: {userid}")
        
        if g.current_user.id != userid:
            current_app.logger.warning(f"Forbidden user access attempt - Requested ID: {userid}, Current User ID: {g.current_user.id}")
            return jsonify({'error': 'Forbidden'}), 403
    
        return jsonify(g.current_user.to_dict()), 200

    @app.route('/v1/user/<int:userid>', methods=['PUT'])
    @require_auth
    @validate_json_request()
    @handle_database_error
    def update_user_by_id(userid):
        current_app.logger.info(f"Updating user by ID: {userid}")
        
        if g.current_user.id != userid:
            current_app.logger.warning(f"Forbidden user update attempt - Requested ID: {userid}, Current User ID: {g.current_user.id}")
            return jsonify({'error': 'Forbidden'}), 403
    
        data = request.get_json()
    
        try:
            g.current_user.update_info(**data)
            db.session.commit()
            
            current_app.logger.info(f"User updated successfully - User ID: {userid}")
            return '', 204
        
        except ValueError as e:
            current_app.logger.error(f"User update validation failed - User ID: {userid}, Error: {str(e)}")
            return jsonify({'error': str(e)}), 400
        
    @app.route('/v1/user/validateEmail', methods=['GET'])
    @handle_database_error
    def validate_email():
        email = request.args.get('email')
        token = request.args.get('token')
    
        if not email or not token:
            current_app.logger.warning("Email validation failed - missing parameters")
            return jsonify({'error': 'Email and token required'}), 400
    
        user = User.query.filter_by(username=email.lower(), verification_token=token).first()
    
        if not user:
            current_app.logger.warning(f"Invalid token for email: {email}")
            return jsonify({'error': 'Invalid verification link'}), 400
    
        # Check if token expired (1 minute window)
        if user.verification_token_created_at:
            token_created = user.verification_token_created_at
            if token_created.tzinfo is None:
                token_created = token_created.replace(tzinfo=timezone.utc)
        
            elapsed = (datetime.now(timezone.utc) - token_created).total_seconds()
            current_app.logger.info(f"DEBUG: Elapsed time = {elapsed}s")
            if elapsed > 60:
                current_app.logger.warning(f"Expired token for {email} - elapsed: {elapsed}s")
                return jsonify({'error': 'Verification link expired'}), 400
    
        # Mark as verified
        user.email_verified = True
        db.session.commit()
    
        current_app.logger.info(f"Email verified successfully for {email}")
        return jsonify({'message': 'Email verified successfully'}), 200