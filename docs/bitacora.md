# Bitácora de despliegues

## 2026-12-12 · Primer despliegue en el VPS

**Dirección:** https://eppa.mjvirtual.cl (nginx + certbot, VPS "mjvirtual").
**Versión en el servidor:** `main` en `3731e7e` (PR #3 fusionado).
**Migraciones aplicadas:** 001 a 007.

### Qué quedó funcionando
- **Entrada al sistema (T04, T06, T07b):** se entra con correo o nombre de usuario más contraseña. La cuenta se bloquea 15 minutos tras 5 intentos fallidos.
- **Roles (T05, S8):** solo `profesor` y `admin`; se quitaron jefe de especialidad y UTP. Todas las rutas tienen protección CSRF.
- **Administración de usuarios (T07):** crear, editar y desactivar usuarios, e importarlos desde un CSV que entrega claves temporales.
- **Catálogos (T08):** especialidades, asignaturas o módulos (EMTP/FG, nivel, horas, nota de alcance) y cursos por año. Un curso en uso no se puede borrar.
- **Datos iniciales (migración 007):** las especialidades "Formación General" y "Programación", y el módulo "Programación y bases de datos" (3° medio).
- **Infraestructura (T36):** Docker con Gunicorn, que no corre como root. La app escucha solo en 127.0.0.1:18030 y MariaDB no publica puertos. El respaldo se hace con `despliegue/respaldar.sh` y queda en `~/respaldos/`.

### Configuración de la IA (decisión S9, todavía sin código)
- **Ayuda por sección:** Groq (API compatible con OpenAI). La clave va solo en el `.env` del servidor.
- **Extracción de OA y revisión de alineación:** modo "copiar prompt" hacia claude.ai, para pegar de vuelta la respuesta.

### Lo que todavía no existe
Las tarjetas del panel "Mis EPPA", "Mis planes anuales" y "Programas de estudio" todavía no hacen nada.

### Pendientes
- Marcar esas tarjetas del panel como "Próximamente".
- **T14:** subida de programas de estudio en PDF (hay que agregar `pypdf`). Es el siguiente paso de la ruta crítica.
- **T07c:** cambiar la propia contraseña desde la app. Hoy no existe un comando `flask cambiar-clave`.
- **T20:** agregar el test que comprueba que un curso en uso no se borra.
- **Base de desarrollo local:** el contenedor de desarrollo expone el puerto 3307 a toda la red y tiene una clave débil. Hay que recrearlo con `docker compose up -d bd` y cambiarle la clave.

### Cómo actualizar el servidor
```bash
git pull
./despliegue/respaldar.sh
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec app flask db-migrate
```
