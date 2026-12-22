CREATE DATABASE IF NOT EXISTS delivery
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE delivery;

CREATE TABLE IF NOT EXISTS t_user (
    id INT AUTO_INCREMENT PRIMARY KEY,
    c_username VARCHAR(50) NOT NULL UNIQUE,
    c_password VARCHAR(255) NOT NULL,
    c_role ENUM('admin', 'employee') NOT NULL
);

CREATE TABLE IF NOT EXISTS t_client (
    id INT AUTO_INCREMENT PRIMARY KEY,
    c_full_name VARCHAR(150) NOT NULL,
    c_phone VARCHAR(20) NOT NULL,
    c_email VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS t_courier (
    id INT AUTO_INCREMENT PRIMARY KEY,
    c_full_name VARCHAR(150) NOT NULL,
    c_phone VARCHAR(20) NOT NULL,
    c_status ENUM('свободен', 'занят', 'не работает')
        NOT NULL DEFAULT 'свободен'
);

CREATE TABLE IF NOT EXISTS t_order (
    id INT AUTO_INCREMENT PRIMARY KEY,
    c_client_id INT NOT NULL,
    c_courier_id INT NULL,
    c_address VARCHAR(255) NOT NULL,
    c_order_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    c_delivery_price DECIMAL(10, 2) NOT NULL,
    c_comment TEXT,
    c_status ENUM(
        'новый',
        'назначен курьер',
        'в пути',
        'доставлен',
        'отменён'
    ) NOT NULL DEFAULT 'новый',
    FOREIGN KEY (c_client_id) REFERENCES t_client(id),
    FOREIGN KEY (c_courier_id) REFERENCES t_courier(id)
);
