import statsd
import time
from functools import wraps
from flask import current_app, request
import os

# Initialize StatsD client
stats_client = statsd.StatsClient(
    host='localhost',
    port=8125,
    prefix='csye6225'
)

def track_api_metrics(endpoint_name):
    """
    Decorator to track API call count and duration
    
    Usage:
        @track_api_metrics('api.user.create')
        def create_user():
            ...
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Increment API call counter
            stats_client.incr(f'{endpoint_name}.count')
            current_app.logger.info(f"API Called: {endpoint_name} - Method: {request.method}")
            
            # Time the API call
            start_time = time.time()
            
            try:
                result = f(*args, **kwargs)
                
                # Calculate duration in milliseconds
                duration_ms = (time.time() - start_time) * 1000
                stats_client.timing(f'{endpoint_name}.duration', duration_ms)
                
                current_app.logger.info(
                    f"API Completed: {endpoint_name} - Duration: {duration_ms:.2f}ms"
                )
                
                return result
                
            except Exception as e:
                # Track errors
                stats_client.incr(f'{endpoint_name}.error')
                current_app.logger.error(
                    f"API Error: {endpoint_name} - {str(e)}",
                    exc_info=True
                )
                raise
                
        return decorated_function
    return decorator


def track_database_query(operation_name):
    """
    Track database query timing
    
    Usage:
        @track_database_query('user.create')
        def create_user_in_db():
            ...
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            start_time = time.time()
            
            try:
                result = f(*args, **kwargs)
                duration_ms = (time.time() - start_time) * 1000
                stats_client.timing(f'db.{operation_name}.duration', duration_ms)
                return result
                
            except Exception as e:
                stats_client.incr(f'db.{operation_name}.error')
                raise
                
        return decorated_function
    return decorator


def track_s3_operation(operation_type):
    """
    Track S3 operation timing
    
    Usage:
        @track_s3_operation('upload')
        def upload_to_s3():
            ...
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            start_time = time.time()
            
            try:
                result = f(*args, **kwargs)
                duration_ms = (time.time() - start_time) * 1000
                stats_client.timing(f's3.{operation_type}.duration', duration_ms)
                stats_client.incr(f's3.{operation_type}.success')
                
                current_app.logger.info(
                    f"S3 {operation_type} completed in {duration_ms:.2f}ms"
                )
                
                return result
                
            except Exception as e:
                stats_client.incr(f's3.{operation_type}.error')
                current_app.logger.error(
                    f"S3 {operation_type} failed: {str(e)}",
                    exc_info=True
                )
                raise
                
        return decorated_function
    return decorator