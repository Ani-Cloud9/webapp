CREATE DATABASE IF NOT EXISTS webapp_test_db;
GRANT ALL PRIVILEGES ON webapp_test_db.* TO 'webapp_user'@'%';
FLUSH PRIVILEGES;