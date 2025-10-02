# Cloud-Native Web Application - Assignment 3

## Project Overview
Backend web application with RESTful API endpoints for user account management and product management. Features comprehensive integration testing, automated CI/CD pipeline, and cloud-native design principles with stateless authentication and database resilience.

## Prerequisites

### System Requirements
- Python 3.10 or higher
- Docker and Docker Compose
- Git with SSH configured
- MySQL Client (for manual database operations)

### Technology Stack
- **Backend**: Python Flask 2.3.2
- **Database**: MySQL 8.0 (containerized)
- **Testing**: pytest with integration test suite
- **CI/CD**: GitHub Actions with automated testing
- **Authentication**: Basic Auth with BCrypt password hashing

### Dependencies
- Flask-SQLAlchemy 3.0.5 (Database ORM)
- Flask-BCrypt (Password hashing with salt)
- PyMySQL 1.1.0 (MySQL connector)
- python-dotenv 1.0.0 (Environment management)
- email-validator (Email validation)
- pytest 8.4.2 (Testing framework)
- pytest-cov (Code coverage analysis)
- requests (HTTP client for integration tests)

## Build Instructions

### Step 1: Repository Setup
```bash
# Clone your forked repository (use SSH)
git clone git@github.com:yourusername/webapp.git
cd webapp

# Create and activate virtual environment
python -m venv venv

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

- GET /healthz - Health endpoint
- POST /v1/user - Create user (email, password, first_name, last_name)
- GET /v1/user/{userid} - Get user info (Basic Auth required)
- PUT /v1/user/{userid} - Update user (Basic Auth required)
- GET /v1/user/self - Get current user info (Basic Auth required)
- PUT /v1/user/self - Update current user (Basic Auth required)
- POST /v1/product - Create product (Basic Auth required)
- GET /v1/product/{id} - Get product
- PUT /v1/product/{id} - Update product (owner only)
- PATCH /v1/product/{id} - Partial update (owner only)
- DELETE /v1/product/{id} - Delete product (owner only)

### ENVIRONMENT CONFIG
# Copy environment templates
cp .env.example .env
cp .env.test.example .env.test

# IMPORTANT: Edit both .env files with your actual values
# Replace all "your_*_here" placeholders with real values:
# - Set all MYSQL_* variables consistently
# - Set SECRET_KEY to a secure random string
# - Ensure MYSQL_TEST_DATABASE is set for testing

# Required environment variables:
# MYSQL_HOST, MYSQL_PORT, MYSQL_ROOT_USER, MYSQL_ROOT_PASSWORD
# MYSQL_DATABASE, MYSQL_TEST_DATABASE, MYSQL_USER, MYSQL_PASSWORD
# DATABASE_URL, SECRET_KEY, FLASK_ENV, FLASK_DEBUG, FLASK_PORT, BCRYPT_LOG_ROUNDS

## Testing
``` bash
# Run all integration tests (43 comprehensive tests)
pytest tests/ -v

# Run tests with code coverage analysis
pytest tests/ --cov=src --cov-report=term-missing -v

# Run specific test categories
pytest tests/test_healthcheck.py -v          # Health endpoint tests
pytest tests/test_user_endpoints.py -v      # User management tests  
pytest tests/test_product_endpoints.py -v   # Product management tests

# Run tests in parallel (faster execution)
pip install pytest-xdist
pytest tests/ -n auto -v
``` 

