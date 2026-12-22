USE delivery;

INSERT INTO t_user (c_username, c_password, c_role)
VALUES
(
    'admin',
    'pbkdf2:sha256:600000$delivery_demo_salt$5f5cb8c931c2a49cc44471512487ebb03655f34ccac6130a3b6f907b63bcb061', # 123456
    'admin'
),
(
    'employee',
    'pbkdf2:sha256:600000$delivery_demo_salt$5f5cb8c931c2a49cc44471512487ebb03655f34ccac6130a3b6f907b63bcb061', # 123456
    'employee'
);

INSERT INTO t_client (c_full_name, c_phone, c_email)
VALUES
('Иван Петров', '+79991234567', 'ivan@mail.ru'),
('Алексей Смирнов', '+79997654321', 'alex@mail.ru');

INSERT INTO t_courier (c_full_name, c_phone, c_status)
VALUES
('Сергей Иванов', '+79995554433', 'занят');

SET @client1 = (SELECT id FROM t_client WHERE c_full_name = 'Иван Петров');
SET @client2 = (SELECT id FROM t_client WHERE c_full_name = 'Алексей Смирнов');
SET @courier1 = (SELECT id FROM t_courier WHERE c_full_name = 'Сергей Иванов');

INSERT INTO t_order
(c_client_id, c_courier_id, c_address, c_delivery_price, c_comment, c_status)
VALUES
(@client1, @courier1, 'г. Туапсе, ул. Гагарина, 15', 350.00, 'Позвонить перед доставкой', 'назначен курьер'),
(@client2, NULL, 'г. Туапсе, ул. Ленина, 20', 250.00, 'Оставить у двери', 'новый'),
(@client1, NULL, 'г. Туапсе, ул. Победы, 8', 400.00, 'Хрупкий груз', 'новый');
