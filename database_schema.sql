-- Scout & Guide Shop POS Database Schema v2
-- Run this in MySQL/HeidiSQL to create the database

CREATE DATABASE IF NOT EXISTS scout_guide_shop;
USE scout_guide_shop;

DROP TABLE IF EXISTS transaction_items;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS stock_items;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS subcategories;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS shop_settings;

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    pin_hash VARCHAR(255),
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(120),
    role ENUM('CASHIER', 'SUPERVISOR', 'ADMIN') NOT NULL DEFAULT 'CASHIER',
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_login DATETIME,
    -- A new account can sign in and do one thing: choose its own credentials.
    -- This is what stops a starting password still working months later.
    must_change_password BOOLEAN NOT NULL DEFAULT TRUE,
    must_change_pin BOOLEAN NOT NULL DEFAULT TRUE,
    -- The emergency account. Its password is set from the environment, so it
    -- is never asked to change one nobody chose by accident.
    is_break_glass BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    icon VARCHAR(50),
    color VARCHAR(7) DEFAULT '#6B46C1',
    display_order INT DEFAULT 0,
    is_badge_category BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    has_size BOOLEAN DEFAULT FALSE,
    has_age BOOLEAN DEFAULT FALSE,
    has_gender BOOLEAN DEFAULT FALSE,
    has_type BOOLEAN DEFAULT FALSE,
    has_color BOOLEAN DEFAULT FALSE
);

CREATE TABLE subcategories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    display_order INT DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (category_id) REFERENCES categories(id)
);

CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) UNIQUE NOT NULL,
    barcode VARCHAR(50),
    name VARCHAR(200) NOT NULL,
    description TEXT,
    category_id INT,
    subcategory_id INT,
    cost_price DECIMAL(10,2) DEFAULT 0.00,
    price DECIMAL(10,2) NOT NULL,
    tax_rate DECIMAL(5,2) DEFAULT 20.00,
    image_url VARCHAR(500),
    is_active BOOLEAN DEFAULT TRUE,
    size VARCHAR(20),
    age VARCHAR(20),
    gender VARCHAR(20),
    product_type VARCHAR(20),
    color VARCHAR(50),
    FOREIGN KEY (category_id) REFERENCES categories(id),
    FOREIGN KEY (subcategory_id) REFERENCES subcategories(id)
);

CREATE TABLE stock_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    section ENUM('scouts', 'guides', 'shared') NOT NULL,
    quantity INT DEFAULT 0,
    FOREIGN KEY (product_id) REFERENCES products(id),
    UNIQUE KEY unique_product_section (product_id, section)
);

CREATE TABLE transactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    transaction_number VARCHAR(50) UNIQUE NOT NULL,
    user_id INT NOT NULL,
    section ENUM('scouts', 'guides', 'shared') DEFAULT 'scouts',
    subtotal DECIMAL(10,2) DEFAULT 0.00,
    tax_amount DECIMAL(10,2) DEFAULT 0.00,
    total_amount DECIMAL(10,2) NOT NULL,
    payment_method ENUM('cash', 'card', 'mixed') DEFAULT 'cash',
    cash_amount DECIMAL(10,2) DEFAULT 0.00,
    card_amount DECIMAL(10,2) DEFAULT 0.00,
    change_given DECIMAL(10,2) DEFAULT 0.00,
    status ENUM('pending', 'completed', 'voided', 'refunded') DEFAULT 'pending',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE transaction_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    transaction_id INT NOT NULL,
    product_id INT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    product_sku VARCHAR(50) NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(10,2) NOT NULL,
    tax_rate DECIMAL(5,2) DEFAULT 0,
    line_total DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE shop_settings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    `key` VARCHAR(100) UNIQUE NOT NULL,
    value TEXT
);

-- Default users (run set_passwords.py after)
INSERT INTO users (username, password_hash, pin_hash, first_name, last_name, email, role) VALUES
('admin', 'PLACEHOLDER', 'PLACEHOLDER', 'Shop', 'Admin', 'admin@scoutshop.local', 'ADMIN'),
('supervisor', 'PLACEHOLDER', 'PLACEHOLDER', 'Shop', 'Supervisor', 'supervisor@scoutshop.local', 'SUPERVISOR'),
('cashier', 'PLACEHOLDER', 'PLACEHOLDER', 'Shop', 'Cashier', 'cashier@scoutshop.local', 'CASHIER');

-- Categories with attributes
INSERT INTO categories (name, description, color, display_order, has_size, has_age, has_gender, has_type, has_color) VALUES
('Uniforms', 'Scout and Guide uniforms', '#004225', 1, TRUE, TRUE, TRUE, TRUE, TRUE),
('Badges', 'Achievement badges', '#6B46C1', 2, FALSE, FALSE, FALSE, FALSE, FALSE),
('Camping', 'Outdoor equipment', '#0891B2', 3, FALSE, FALSE, FALSE, FALSE, TRUE),
('Books', 'Handbooks and guides', '#DC2626', 4, FALSE, FALSE, FALSE, FALSE, FALSE),
('Accessories', 'Scarves, woggles', '#F59E0B', 5, TRUE, FALSE, FALSE, FALSE, TRUE),
('Gifts', 'Gifts and souvenirs', '#EC4899', 6, FALSE, FALSE, FALSE, FALSE, FALSE);

-- Sample products
INSERT INTO products (sku, barcode, name, category_id, cost_price, price, size, age, gender, product_type, color) VALUES
('UNI-SHIRT-KS', '5000001', 'Scout Shirt - Kids Small', 1, 12.00, 18.00, 'S', 'Age 7-8', 'Unisex', 'Kids', 'Green'),
('UNI-SHIRT-KM', '5000002', 'Scout Shirt - Kids Medium', 1, 12.00, 18.00, 'M', 'Age 9-10', 'Unisex', 'Kids', 'Green'),
('UNI-SHIRT-AS', '5000003', 'Scout Shirt - Adult Small', 1, 14.00, 22.00, 'S', NULL, 'Unisex', 'Adults', 'Green'),
('BAD-CAMP', '5000010', 'Camping Badge', 2, 0.80, 1.50, NULL, NULL, NULL, NULL, NULL),
('BAD-HIKE', '5000011', 'Hiking Badge', 2, 0.80, 1.50, NULL, NULL, NULL, NULL, NULL),
('CAMP-TORCH', '5000020', 'LED Torch', 3, 3.00, 6.50, NULL, NULL, NULL, NULL, 'Black'),
('BOOK-HANDBOOK', '5000030', 'Scout Handbook', 4, 5.00, 9.99, NULL, NULL, NULL, NULL, NULL),
('ACC-WOGGLE', '5000040', 'Leather Woggle', 5, 1.50, 3.50, NULL, NULL, NULL, NULL, 'Brown');

-- Stock
INSERT INTO stock_items (product_id, section, quantity) SELECT id, 'scouts', 10 FROM products;
INSERT INTO stock_items (product_id, section, quantity) SELECT id, 'guides', 8 FROM products;
INSERT INTO stock_items (product_id, section, quantity) SELECT id, 'shared', 5 FROM products;

-- Settings
INSERT INTO shop_settings (`key`, value) VALUES
('shop_name', 'Scout & Guide Shop'),
('currency_symbol', '£'),
('tax_rate', '20'),
('receipt_header', 'Thank you for shopping!'),
('receipt_footer', 'Please keep this receipt.');

SELECT 'Database ready!' AS status;
