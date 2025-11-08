import boto3
import json
import os
from flask import current_app

class SNSService:
    def __init__(self):
        self.sns_client = boto3.client('sns', region_name=os.getenv('AWS_REGION'))
        self.topic_arn = os.getenv('SNS_TOPIC_ARN')
    
    def publish_user_verification(self, email, token):
        """Publish user verification event to SNS."""
        try:
            message = {
                'email': email,
                'token': token
            }
            
            response = self.sns_client.publish(
                TopicArn=self.topic_arn,
                Message=json.dumps(message),
                Subject='User Verification'
            )
            
            current_app.logger.info(f"SNS message published for {email} - MessageId: {response['MessageId']}")
            return response['MessageId']
            
        except Exception as e:
            current_app.logger.error(f"SNS publish failed: {str(e)}")
            raise