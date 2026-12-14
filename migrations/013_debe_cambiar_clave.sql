-- 013_debe_cambiar_clave.sql · contraseña temporal (T07c).
-- TRUE cuando la contraseña la puso otra persona (importación CSV o el admin): al entrar,
-- la persona debe cambiarla antes de usar la app. Las cuentas que ya existen no se marcan.
ALTER TABLE usuario ADD COLUMN debe_cambiar_clave BOOLEAN NOT NULL DEFAULT FALSE AFTER password_hash;
