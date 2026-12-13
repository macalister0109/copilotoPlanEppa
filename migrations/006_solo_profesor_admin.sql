-- 006_solo_profesor_admin.sql · S8 (2026-12-12): la app es para Macarena y uno que otro profe.
-- Solo quedan los roles profesor y admin; lo que hacía UTP (programas, catálogos, prompts, uso)
-- lo hace admin. Las asignaciones de utp se borran sin convertirlas en admin (no se regala acceso).
DELETE FROM usuario_rol WHERE rol_id = 3;
DELETE FROM rol WHERE id = 3 AND codigo = 'utp';
