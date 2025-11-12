# CSYE6225 - Cloud-Native Web Application

Flask REST API with user management, product catalog, image storage, and email verification.

## Prerequisites

- Python 3.10+
- Docker & Docker Compose
- Packer
- AWS CLI configured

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
packer build -var-file=variables.pkrvars.hcl aws-debian.pkr.hcl
```

Builds Debian AMI with Python, Flask app, CloudWatch agent, and systemd service.

## Deployment

**Trigger:** Merge PR to `main`

**Steps:**
1. Run unit tests
2. Validate Packer template
3. Build AMI in DEV account
4. Share AMI with DEMO account
5. Switch to DEMO credentials
6. Create new Launch Template version
7. Trigger Auto Scaling instance refresh
8. Wait for refresh completion

**Required GitHub Secrets:**
- `AWS_ACCESS_KEY_ID_DEV` / `AWS_SECRET_ACCESS_KEY_DEV`
- `AWS_ACCESS_KEY_ID_DEMO` / `AWS_SECRET_ACCESS_KEY_DEMO`

## API Endpoints

**Health:** `GET /healthz`

**User:** POST `/v1/user`, GET/PUT `/v1/user/self`, GET/PUT `/v1/user/{id}`, GET `/v1/user/validateEmail`

**Product:** POST `/v1/product`, GET/PUT/PATCH/DELETE `/v1/product/{id}`

**Image:** POST/GET/DELETE `/v1/product/{id}/image`, GET/DELETE `/v1/product/{id}/image/{img_id}`

**Auth:** Basic Authentication (email:password)

## Application Features

- User registration with email verification (SNS → Lambda → SendGrid)
- BCrypt password hashing
- Product CRUD with ownership validation
- Image storage in S3 with KMS encryption
- Auto-scaling (3-5 instances, CPU-based)
- HTTPS via Application Load Balancer
- CloudWatch logs and custom metrics
- KMS encryption for all resources

