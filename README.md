# Cloud-Native Web Application

## Overview
RESTful API application with user account management, product management, and image upload functionality. Features AWS RDS integration, S3 image storage, Secrets Manager configuration, and automated CI/CD with custom AMI builds.

## Technology Stack
- **Backend**: Python 3.10, Flask 3.0
- **Database**: AWS RDS MySQL 8.0 (production), MySQL 8.0 container (local dev)
- **Storage**: AWS S3 with lifecycle policies
- **Security**: AWS Secrets Manager, IAM roles, BCrypt password hashing
- **Infrastructure**: Terraform, Packer, AWS (VPC, EC2, RDS, S3)
- **CI/CD**: GitHub Actions with automated testing and AMI builds
- **Authentication**: HTTP Basic Authentication

## Prerequisites
- Python 3.10+
- Docker and Docker Compose (local development)
- AWS CLI configured with dev/demo profiles
- Terraform 1.5+
- Packer 1.9+

## Quick Start - Local Development

### 1. Setup
```bash
git clone git@github.com:yourusername/webapp.git
cd webapp
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

### 2. Database
```bash
docker-compose up -d
cp .env.example .env
```

### 3. Run Application
```bash
cd src
python app.py
```

Application runs at `http://localhost:8080`

## API Endpoints

### Public
- `GET /healthz` - Health check

### User Management
- `POST /v1/user` - Create account
- `GET /v1/user/self` - Get user info (auth required)
- `PUT /v1/user/self` - Update user (auth required)

### Product Management
- `POST /v1/product` - Create product (auth required)
- `GET /v1/product/{id}` - Get product
- `PUT /v1/product/{id}` - Update product (owner only)
- `PATCH /v1/product/{id}` - Partial update (owner only)
- `DELETE /v1/product/{id}` - Delete product (owner only)

### Image Management
- `POST /v1/product/{id}/image` - Upload image (owner only)
- `GET /v1/product/{id}/image` - List images
- `GET /v1/product/{id}/image/{image_id}` - Get image details
- `DELETE /v1/product/{id}/image/{image_id}` - Delete image (owner only)

**Supported formats:** JPG, JPEG, PNG

## Testing
```bash
# Run all tests (30+ integration tests)
pytest tests/ -v

# With coverage
pytest tests/ --cov=src --cov-report=term-missing

# Specific test files
pytest tests/test_healthcheck.py -v
pytest tests/test_user_endpoints.py -v
pytest tests/test_product_endpoints.py -v
pytest tests/test_image_endpoints.py -v
```

## AWS Deployment

### Infrastructure (Terraform)
```bash
cd terraform
terraform init
terraform plan -var-file="dev.tfvars"
terraform apply -var-file="dev.tfvars"
```

**Creates:**
- VPC with public/private subnets
- RDS MySQL instance (private subnet)
- S3 bucket (UUID name, encrypted, lifecycle policy)
- EC2 instance with IAM role
- Security groups (application + database)

### Custom AMI (Packer)
AMI builds automatically via GitHub Actions on PR merge. Manual build:
```bash
cd packer
packer build -var "aws_region=us-east-1" aws-ubuntu.pkr.hcl
```

## Configuration

### Local Development (.env)
```
DATABASE_URL=mysql+pymysql://user:pass@localhost:3306/webapp_db
FLASK_ENV=development
SECRET_KEY=your-secret-key
S3_BUCKET_NAME=test-bucket
```

### AWS Production
Configuration managed via AWS Secrets Manager. User data script fetches secrets and configures application on EC2 boot.

## Project Structure
```
webapp/
├── src/
│   ├── models/          # User, Product, Image models
│   ├── routes/          # API endpoint handlers
│   ├── middleware/      # Authentication
│   ├── utils/           # S3 service, error handlers
│   └── app.py          # Application entry point
├── tests/              # Integration test suite
├── packer/             # AMI build configuration
├── scripts/            # Setup scripts
└── requirements.txt    # Python dependencies
```

## Security Features
- BCrypt password hashing with salt
- Basic Authentication (no sessions/JWT)
- IAM roles (no hardcoded AWS credentials)
- Private RDS (not publicly accessible)
- Private S3 bucket
- Secrets Manager integration
- Non-privileged application user

## CI/CD Pipeline
- **Pull Request**: Integration tests + Packer validation
- **Merge to Main**: Tests → Build app.zip → Build custom AMI → Share with demo account


## Key Dependencies
```
Flask==3.0.0
Flask-SQLAlchemy==3.1.1
Flask-Bcrypt==1.0.1
PyMySQL==1.1.0
boto3==1.35.0
email-validator==2.1.0
python-dotenv==1.0.0
pytest==8.4.2
```


