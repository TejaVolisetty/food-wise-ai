-- ================================================================
-- Food Waste AI - Database Schema (Updated)
-- Run this in MySQL: mysql -u root -p < database.sql
-- ================================================================

CREATE DATABASE IF NOT EXISTS food_waste_db;
USE food_waste_db;

-- Users table for authentication
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(80)  NOT NULL UNIQUE,
    email         VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Food entries log (manual records)
CREATE TABLE IF NOT EXISTS food_entries (
    id                 INT AUTO_INCREMENT PRIMARY KEY,
    user_id            INT NOT NULL,
    food_name          VARCHAR(100) NOT NULL,
    quantity_prepared  FLOAT NOT NULL,
    quantity_wasted    FLOAT NOT NULL,
    date               DATE NOT NULL,
    created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_food_entries_user_id (user_id),
    INDEX idx_food_entries_date (date)
);

-- AI prediction results
CREATE TABLE IF NOT EXISTS predictions (
    id                     INT AUTO_INCREMENT PRIMARY KEY,
    user_id                INT NOT NULL,
    number_of_customers    INT NOT NULL,
    food_type              VARCHAR(50) NOT NULL,
    day_of_week            VARCHAR(20) NOT NULL,
    previous_waste_amount  FLOAT NOT NULL DEFAULT 0,
    predicted_waste        FLOAT NOT NULL,
    source                 VARCHAR(20) DEFAULT 'manual',  -- 'manual' or 'csv'
    created_at             TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_predictions_user_id (user_id),
    INDEX idx_predictions_created_at (created_at),
    INDEX idx_predictions_food_type (food_type),
    INDEX idx_predictions_day_of_week (day_of_week)
);

-- CSV import logs (audit trail)
CREATE TABLE IF NOT EXISTS csv_imports (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    filename    VARCHAR(255),
    rows_saved  INT DEFAULT 0,
    rows_failed INT DEFAULT 0,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_csv_imports_user_id (user_id)
);

-- Consumption tracking logs
CREATE TABLE IF NOT EXISTS consumption_logs (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    user_id             INT NOT NULL,
    food_name           VARCHAR(120) NOT NULL,
    people_served       INT NOT NULL,
    consumption_percent FLOAT NOT NULL,
    remaining_percent   FLOAT NOT NULL,
    time_of_day         VARCHAR(50)  NOT NULL,
    demand_level        VARCHAR(80)  NOT NULL,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_cl_user_id (user_id),
    INDEX idx_cl_created_at (created_at)
);

