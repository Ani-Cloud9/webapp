import boto3
import os
import uuid
from botocore.exceptions import ClientError, NoCredentialsError
from flask import current_app
from utils.metrics import track_s3_operation

class S3Service:
    def __init__(self):
        self.bucket_name = os.getenv('S3_BUCKET_NAME')
        
        # Check if we're in test mode - check multiple indicators
        flask_env = os.getenv('FLASK_ENV', '')
        testing_flag = os.getenv('TESTING', 'false')
        
        self.test_mode = (
            flask_env == 'testing' or 
            testing_flag.lower() == 'true' or
            'pytest' in os.environ.get('_', '')  # pytest sets this
        )
        
        if self.test_mode:
            print("S3Service: Running in TEST MODE - no real S3 operations")
            self.s3_client = None
        else:
            endpoint_url = os.getenv('S3_ENDPOINT_URL', None)
            self.s3_client = boto3.client(
                's3',
                endpoint_url=endpoint_url,
                region_name=os.getenv('AWS_REGION', 'us-east-1')
            )
    
    @track_s3_operation('upload')
    def upload_file(self, file_content, user_id, product_id, filename):
        """Upload file to S3 and return the S3 key."""
        s3_key = f"users/{user_id}/products/{product_id}/{uuid.uuid4()}_{filename}"
        
        # In test mode, just return the key without uploading
        if self.test_mode:
            print(f"S3Service TEST MODE: Would upload to {s3_key}")
            return s3_key
        
        ext = filename.rsplit('.', 1)[1].lower()
        content_type = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png'}.get(ext, 'application/octet-stream')
        
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=s3_key,
                Body=file_content,
                ContentType=content_type,
                ServerSideEncryption='AES256'
            )
            return s3_key
        except (NoCredentialsError, ClientError) as e:
            raise Exception(f"S3 upload failed: {str(e)}")
    
    @track_s3_operation('delete')
    def delete_file(self, s3_key):
        """Delete file from S3."""
        if self.test_mode:
            print(f"S3Service TEST MODE: Would delete {s3_key}")
            return
        
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=s3_key)
        except ClientError as e:
            raise Exception(f"S3 deletion failed: {str(e)}")