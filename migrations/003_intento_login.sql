-- 003_intento_login.sql · intentos fallidos de login (T06): 5 en 15 min por correo bloquean.
CREATE TABLE intento_login (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(190) NOT NULL,
  creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_email_fecha (email, creado_en)
);
