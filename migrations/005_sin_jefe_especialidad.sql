-- 005_sin_jefe_especialidad.sql · uso casi personal (2026-12-12): se elimina el rol
-- jefe_especialidad; lo que hacía (programas, catálogos) lo hace UTP (y desde 006, admin).
-- usuario_rol.especialidad_id queda sin uso (siempre NULL); no se borra para no tocar la FK.
DELETE FROM usuario_rol WHERE rol_id = 2;
DELETE FROM rol WHERE id = 2 AND codigo = 'jefe_especialidad';
