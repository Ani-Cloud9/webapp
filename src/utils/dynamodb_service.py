import boto3
import os
import uuid
from datetime import datetime, timezone
from flask import current_app

class DynamoDBService:
    def __init__(self):
        endpoint_url = os.getenv('DYNAMODB_ENDPOINT_URL', None)
        
        # Local testing with dummy credentials
        if endpoint_url:
            self.dynamodb = boto3.client('dynamodb',
                                        endpoint_url=endpoint_url,
                                        region_name='us-east-1',
                                        aws_access_key_id='dummy',
                                        aws_secret_access_key='dummy')
        else:
            # Production - uses IAM role
            self.dynamodb = boto3.client('dynamodb', region_name=os.getenv('AWS_REGION', 'us-east-1'))
        
        self.table_name = os.getenv('DYNAMODB_VERIFICATION_TABLE', 'verification-tokens')
    
    def create_verification_record(self, email, token):
        """Create verification token record in DynamoDB."""
        try:
            self.dynamodb.put_item(
                TableName=self.table_name,
                Item={
                    'token': {'S': token},
                    'email': {'S': email},
                    'created_at': {'S': datetime.now(timezone.utc).isoformat()},
                    'email_sent': {'BOOL': False},
                    'expiry': {'N': str(int(datetime.now(timezone.utc).timestamp() + 14400))}  # 4hr TTL
                }
            )
            current_app.logger.info(f"DynamoDB verification record created for {email}")
        except Exception as e:
            current_app.logger.error(f"DynamoDB write failed: {str(e)}")
            raise
    
    def get_verification_record(self, email, token):
        """Get verification record from DynamoDB."""
        try:
            response = self.dynamodb.get_item(
                TableName=self.table_name,
                Key={'token': {'S': token}}
            )
            
            if 'Item' not in response:
                return None
            
            item = response['Item']
            
            # Verify email matches
            if item['email']['S'] != email:
                return None
            
            return {
                'token': item['token']['S'],
                'email': item['email']['S'],
                'created_at': item['created_at']['S'],
                'email_sent': item.get('email_sent', {'BOOL': False})['BOOL']
            }
        except Exception as e:
            current_app.logger.error(f"DynamoDB read failed: {str(e)}")
            raise