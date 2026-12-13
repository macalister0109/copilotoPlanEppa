-- 004_usuario.sql · nombre de usuario opcional para entrar sin escribir el correo (T07b).
-- Se guarda en minúsculas; NULL = la persona entra solo con su correo.
ALTER TABLE usuario ADD COLUMN usuario VARCHAR(40) NULL AFTER email;
ALTER TABLE usuario ADD UNIQUE KEY uq_usuario_usuario (usuario);
