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

## 2026-12-15 · Correcciones de la IA y formato EPA

**Versión en el servidor:** `main` en `bd3abe9` (PR #42 fusionado).
**Migraciones aplicadas:** hasta la 019. Verificado: contenedores `healthy`, `/salud` responde `{"app":"ok","bd":"ok"}`.
Detalle de cada ticket en `docs/specs/2026-12-14-correcciones-ia-tickets.md` y `docs/specs/2026-12-14-formato-epa.md`.

### Qué cambió desde el primer despliegue (lo relevante para operar)
- **Correcciones de la IA (T01 a T08, migraciones 014 a 016):**
  - Cada EPPA tiene su acuerdo de alcance, con términos excluidos, y la IA reintenta una vez si los menciona.
  - Las respuestas automáticas se validan con un esquema JSON.
  - Las secciones vacías no se puntúan.
  - Las citas inventadas de OA o AE se marcan como «(paráfrasis)».
  - El aviso de datos de estudiantes tiene menos falsos positivos, y cada «Enviar igual» queda registrado en `pii_confirmacion`.
  - Las respuestas se muestran como markdown seguro.
- **Modelos de Groq en el `.env` (T08 y C14):** `GROQ_MODEL` para las revisiones y `GROQ_MODEL_IDEAS` para «Dame ideas», con cuota aparte en Groq. Se ven en Administración → IA, solo lectura.
- **Meta de aprendizaje (C15 y C17, migraciones 017 y 018):** la sección H trae la fórmula del colegio y los grados de la tarea auténtica. La revisión cita la palabra antes de decir que falta una parte, y trata «usando» como un gerundio débil, no como uno faltante.
- **«Guardar y seguir» (C16):** avanza aunque antes se haya usado la IA.
- **Límites de Groq (C18):**
  - El aviso distingue el límite por minuto («espera N segundos») del tope diario, y el detalle queda en el log.
  - «Dame ideas» y «Revisa lo que escribí» piden razonamiento corto (`GROQ_RAZONAMIENTO`, por defecto `low`).
  - El botón de la revisión de alineación baja solo al panel del prompt, y en modo manual dice «Armar prompt…».
- **Formato EPA del sistema nuevo (E01 a E04, migración 019):**
  - La sección «V · Eventos», entre J y K, guarda Experiencia, Inicio, Desarrollo y Cierre. Es opcional y no impide cerrar la EPPA.
  - En Exportar, el bloque «Formato EPA (sistema nuevo)» trae los campos en el orden del sistema nuevo, con un botón «Copiar» por campo y sin «·», que el sistema nuevo convertía en «Â·».
  - El Word A–M no cambia.

### Configuración actual de la IA
- **Proveedores (Administración → IA):**
  - Ayuda por sección: Groq.
  - Revisión de alineación: manual o Groq, según lo que haya elegido el admin. Con Groq aún no se prueba con datos reales (C09).
  - Extracción: manual.
- **Límite diario por docente:** 200 consultas automáticas.
- **Modelos:** `openai/gpt-oss-120b` para las revisiones y `openai/gpt-oss-20b` para «Dame ideas».

### Pendientes
- **C09:** probar la revisión de alineación con Groq real (salida JSON estricta y tamaño frente al límite por minuto).
- **C11:** no marcar las menciones negadas de términos excluidos («no usaremos SQL»).
- **C12:** una vista para el admin de los «Enviar igual» (`pii_confirmacion`).
- **C13:** revisar los términos excluidos también en las respuestas pegadas desde Claude.
- **Eventos de aprendizaje:** confirmar si el sistema nuevo permite más de un evento por unidad. Si es así, pasar la sección V a una lista.
- **Acuerdo de la EPPA de PBD:** reemplazar los términos «bases» y «datos» por «base de datos», «bases de datos», «SQL» y «tabla de datos».
- **Contenido del colegio, fuera del repo:**
  - Ejemplos EMTP para la sección H.
  - Cargar en el VPS los ejemplos FG de la jornada.

### Cómo actualizar el servidor
Igual que antes (ver [despliegue.md](despliegue.md), sección 2). `db-migrate` no hace nada si no hay migraciones
nuevas, así que se puede correr siempre.
