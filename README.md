# CSYE6225 - Cloud-Native Web Application

Flask REST API with user management, product catalog, image storage, and email verification.

## Prerequisites

- Python 3.10+
- Docker & Docker Compose
- Packer
- AWS CLI configured
- SSL certificate (for demo environment)

## Local Setup

**1. Start Services**
```bash
docker-compose up -d
```

**2. Install Dependencies**
```bash
pip install -r requirements.txt
```

**3. Configure Environment**
Update `.env` with database and AWS credentials.

**4. Run Application**
```bash
cd src
python app.py  # Port 8080
```

**5. Run Tests**
```bash
pytest tests/ -v
```

## Build AMI
```bash
cd packer
packer init .
packer build -var-file=variables.pkrvars.hcl aws-ubuntu.pkr.hcl
```

Builds Ubuntu AMI with Python, Flask app, AWS CLI, chrony, CloudWatch agent, and systemd service.

## SSL Certificate Setup (Demo Environment)

**Import SSL certificate to AWS Certificate Manager:**
```bash
aws acm import-certificate \
  --certificate fileb://certificate.crt \
  --private-key fileb://private.key \
  --certificate-chain fileb://ca_bundle.crt \
  --region us-east-1 \
  --profile demo
```

Copy the certificate ARN from output and update `demo.tfvars`:
```terraform
ssl_certificate_arn = "arn:aws:acm:us-east-1:ACCOUNT_ID:certificate/CERT_ID"
```

## Deployment

**Trigger:** Merge PR to `main`

**Workflow:**  
1. Run unit   tests
2. Validate Packer template
3. Build AMI in DEV account
4. Share AMI with DEMO account
5. Switch to DEMO credentials
6. Create new Launch Template version
7. Trigger Auto Scaling instance refresh
8. Wait for refresh completion

**Required GitHub Secrets:**
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` (DEV)
- `AWS_DEMO_ACCESS_KEY_ID` / `AWS_DEMO_SECRET_ACCESS_KEY` (DEMO)
- `AWS_DEMO_ACCOUNT_ID`
- `AWS_REGION`
- `MYSQL_ROOT_PASSWORD`, `MYSQL_USER`, `MYSQL_PASSWORD`
- `SECRET_KEY`

## API Endpoints

**Health:** `GET /healthz`

**User:** `POST /v1/user`, `GET/PUT /v1/user/self`, `GET/PUT /v1/user/{id}`, `GET /v1/user/validateEmail`

**Product:** `POST /v1/product`, `GET/PUT/PATCH/DELETE /v1/product/{id}`

**Image:** `POST/GET/DELETE /v1/product/{id}/image`, `GET/DELETE /v1/product/{id}/image/{img_id}`

**Authentication:** Basic Authentication (email:password)

## Security Features

- No direct SSH access to EC2 instances (use AWS Systems Manager Session Manager)
- HTTPS only via Application Load Balancer with valid SSL certificates
- All passwords encrypted with BCrypt and salt
- Email-based username validation
- KMS encryption for EC2 volumes, RDS, S3, Secrets Manager, and SNS
- Secrets stored in AWS Secrets Manager (database password, SendGrid API key)
- IAM roles with least-privilege access

## Application Features

- User registration with email verification (SNS → Lambda → SendGrid)
- 1-minute token expiration for email verification
- Duplicate email prevention via DynamoDB tracking
- Product CRUD with ownership validation
- Image storage in S3 with KMS encryption
- Auto-scaling (3-5 instances, CPU-based)
- CloudWatch logs and custom StatsD metrics

