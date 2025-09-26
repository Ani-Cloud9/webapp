# Cloud-Native Web Application - Assignment 2

## Project Overview
Backend web application with RESTful API endpoints for user account management and product management. Implements cloud-native design principles with automatic database bootstrapping, stateless authentication, and comprehensive error handling.

## Prerequisites

### System Requirements
- Python 3.9 or higher
- Docker and Docker Compose
- Git (for version control)
- Postman or similar REST client (for API testing)

### Programming Language and Framework
- Python 3.9+
- Flask 2.3.2
- MySQL 8.0 (containerized via Docker)

### Library Dependencies
- Flask-SQLAlchemy 3.0.5 (Database ORM)
- Flask-BCrypt (Password hashing)
- PyMySQL 1.1.0 (MySQL database connector)
- python-dotenv 1.0.0 (Environment variable management)
- email-validator (Email format validation)

## Build Instructions

### Step 1: Environment Setup
```bash
# Clone the repository
git clone git@github.com:yourusername/webapp.git
cd webapp

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

#DATABASE SETUP
# Start MySQL database container
docker-compose up -d

# Verify database is running
docker ps

# Wait for MySQL to be ready (check logs)
docker-compose logs mysql

#ENVIRONMENT CONFIG
# Copy environment template
cp .env.example .env

# Edit .env file with your configuration (if needed)
# Default values should work for local development

### APPLICATION STARTUP
docker-compose up -d
cd src
python app.py
```
## API Endpoints

GET /healthz - Health endpoint
POST /v1/user - Create user (email, password, first_name, last_name)
GET /v1/user/{userid} - Get user info (Basic Auth required)
PUT /v1/user/{userid} - Update user (Basic Auth required)
GET /v1/user/self - Get current user info (Basic Auth required)
PUT /v1/user/self - Update current user (Basic Auth required)
POST /v1/product - Create product (Basic Auth required)
GET /v1/product/{id} - Get product
PUT /v1/product/{id} - Update product (owner only)
PATCH /v1/product/{id} - Partial update (owner only)
DELETE /v1/product/{id} - Delete product (owner only)

## Testing
``` bash
bashpytest tests/test_real_models.py -v
pytest tests/test_real_models.py --cov=src --cov-report=term -v
```