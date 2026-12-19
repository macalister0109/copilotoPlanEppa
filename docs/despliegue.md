# Despliegue en el VPS

VPS Debian con Docker, nginx y certbot (el mismo esquema que el Huerto Inteligente).
La app queda en `https://eppa.mjvirtual.cl` (cambia el subdominio si eliges otro).

| Servicio | Dónde escucha | Notas |
| --- | --- | --- |
| `app` (gunicorn) | `127.0.0.1:18030` | nginx la publica con HTTPS |
| `bd` (MariaDB 10.11) | solo dentro de Docker | sin puertos publicados; volumen `bd_datos` |
| PDFs de programas | volumen `uploads` | |

## 1. Primera instalación

**Antes, en tu PC:** sube el código a GitHub (`git push`) y crea en el DNS un registro **A**
`eppa.mjvirtual.cl` → IP del VPS.

**En el VPS:**

```bash
# 1. Código (si el repo es privado: deploy key de solo lectura o token)
cd ~ && git clone https://github.com/macalister0109/copilotoPlanEppa.git
cd copilotoPlanEppa

# 2. Configuración: completa SECRET_KEY, DB_NAME, DB_USER, DB_PASSWORD y DB_ROOT_PASSWORD
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"   # úsalo para cada clave
nano .env          # DB_NAME=copiloto  DB_USER=copiloto  (no root)
chmod 600 .env

# 3. Puerto libre (el huerto usa 18020). Si 18030 está ocupado, cambia APP_PUERTO
#    en .env y el puerto en la config de nginx.
ss -ltn | grep 18030 || echo "libre"

# 4. Levantar, crear las tablas y tu cuenta (admin + profesor; te pide usuario y contraseña)
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec app flask db-migrate
docker compose -f docker-compose.prod.yml exec app flask crear-admin

# 5. nginx + HTTPS
sudo cp despliegue/nginx-eppa.conf /etc/nginx/sites-available/eppa.mjvirtual.cl
sudo ln -s /etc/nginx/sites-available/eppa.mjvirtual.cl /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d eppa.mjvirtual.cl

# 6. Respaldo ejecutable
chmod +x despliegue/respaldar.sh
```

**Verificar:**

| Qué | Cómo | Qué esperar |
| --- | --- | --- |
| Salud | `curl https://eppa.mjvirtual.cl/salud` | `{"app":"ok","bd":"ok"}` |
| Contenedores | `docker compose -f docker-compose.prod.yml ps` | `app` y `bd` con estado `healthy` |
| BD cerrada | `ss -ltn \| grep 3306` | nada (la BD no escucha fuera de Docker) |
| Login | entrar con tu usuario en el navegador | panel con "Hola, …" |

## 2. Actualizar

```bash
cd ~/copilotoPlanEppa
git pull
./despliegue/respaldar.sh                                   # SIEMPRE antes de migrar
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec app flask db-migrate
docker compose -f docker-compose.prod.yml logs --tail 50 app  # sin ERROR
```

### Después de la migración 023 (profesores por especialidad)
Un profesor sin especialidad no puede crear planes anuales nuevos. El mismo día del despliegue:
1. En **Catálogos → Cursos**, revisa que cada curso del año tenga su especialidad. Los profesores EMTP no ven
   los cursos sin especialidad; solo los ven los de Formación General.
2. Asigna las especialidades a cada profesor en **Usuarios → Editar**, o con la columna `especialidades` del CSV.
   Asigna «PIE» a los docentes PIE.
3. Revisa el resultado con el selector **«Ver como»** de la barra superior. Vuelve a «Admin (todo)» al terminar.

### Después de la migración 024 (profesor tutor y Orientación)
1. En **Catálogos → Asignaturas**, crea «Orientación» para cada nivel (o edita la que exista) y marca la casilla
   «Orientación (la planifican los tutores)».
2. En **Programas de estudio**, sube el programa de Orientación, aprueba sus tramos y márcalo vigente. Sin eso,
   el tutor no ve Orientación en «Nuevo plan anual».
3. En **Usuarios → Editar**, marca en «Tutor de» el curso de cada tutor. Cada año hay que marcar los cursos nuevos.

### Contenido del colegio (autochequeo, EPPA de ejemplo y Word oficial)

El repo es público, así que esos documentos no viajan con `git pull`. Se suben aparte y se
cargan con `flask cargar-semillas`. Hay que repetirlo cuando cambie el autochequeo, los ejemplos
o el formato EPPA. El Word oficial queda en `UPLOAD_DIR/plantillas/` (el volumen de uploads), así
que sobrevive a recrear el contenedor.
Se puede ejecutar más de una vez: reemplaza solo lo que cargó antes.

```bash
# En tu computador: sube solo los 4 archivos que se usan
scp "documentos/Documentos2026/documentos/AUTOCHEQUEO EPPA_2026.docx" \
    "documentos/Documentos2026/documentos/FORMATO EPPA-2026.docx" \
    "documentos/Documentos2026/PBD/Fase 2/EPPA 03 - PBD.docx" \
    "documentos/Documentos2026/Sistemas Operativos/Fase 2/EPPA 03 - SO.docx" \
    mjvirtual:~/semillas-colegio/

# En el VPS: los copia al contenedor (en /tmp, que se borra al recrearlo) y los carga
docker compose -f docker-compose.prod.yml cp ~/semillas-colegio app:/tmp/semillas
docker compose -f docker-compose.prod.yml exec app flask cargar-semillas /tmp/semillas
# Esperado: "Autochequeo 2026: 16 ítems (28 pts)", "EPPA 03 - PBD: 11 secciones", "EPPA 03 - SO: 12 secciones",
#           "Plantilla EPPA: FORMATO EPPA-2026.docx"
```

Para cambiar después el formato Word, sin pasar por el VPS: **Administración → Plantilla EPPA**.
Ahí se sube el nuevo `.docx` y se rechaza si le falta alguno de los 13 cuadros.

### Variables de la IA (en el `.env` del VPS)

| Variable | Para qué | Valor |
| --- | --- | --- |
| `OPENAI_COMPAT_API_KEY` | clave de Groq (console.groq.com) | obligatoria para la IA automática |
| `OPENAI_COMPAT_BASE_URL` | API compatible con OpenAI | `https://api.groq.com/openai/v1` |
| `GROQ_MODEL` | modelo de las revisiones («Revisa lo que escribí» y alineación) | por defecto `openai/gpt-oss-120b` |
| `GROQ_MODEL_IDEAS` | modelo propio de «Dame ideas»: Groq cuenta la cuota por modelo | opcional; vacío = `GROQ_MODEL`. Hoy: `openai/gpt-oss-20b` |
| `GROQ_RAZONAMIENTO` | razonamiento de gpt-oss en «Dame ideas» y «Revisa lo que escribí» (`low`, `medium`, `high`) | por defecto `low` (gasta menos tokens) |
| `IA_TIMEOUT` | segundos que se espera a Groq (máximo 110: gunicorn y nginx cortan a los 120) | por defecto `30` |
| `IA_TIMEOUT_ALINEACION` | lo mismo, solo para la revisión de alineación (la respuesta más larga). Su razonamiento se elige en Administración → IA | por defecto `90` |

Se aplican al recrear el contenedor: `docker compose -f docker-compose.prod.yml up -d`. Los modelos se ven
(solo lectura) en **Administración → IA**, donde también se elige el proveedor de cada acción (Groq o
manual) y el límite diario por docente. Si Groq rechaza un pedido por límite, el aviso dice si es el límite
por minuto o el diario, y el detalle queda en el log:
`docker compose -f docker-compose.prod.yml logs app | grep "Groq respondió"`.

## 3. Respaldos

- `./despliegue/respaldar.sh` deja `~/respaldos/copiloto-AAAA-MM-DD_HHMM.sql.gz` (permisos 600).
- Respaldo diario automático (opcional), con `crontab -e`:
  `30 3 * * * cd ~/copilotoPlanEppa && ./despliegue/respaldar.sh >> ~/respaldos/copiloto.log 2>&1`
- Restaurar (pisa la BD actual: haz un respaldo antes):
  ```bash
  gzip -dc ~/respaldos/ARCHIVO.sql.gz | docker compose -f docker-compose.prod.yml exec -T bd \
    sh -c 'mariadb -u root -p"$MARIADB_ROOT_PASSWORD" "$MARIADB_DATABASE"'
  ```

## 4. Seguridad

- `.env` vive solo en el VPS (permisos 600) y no entra a la imagen (`.dockerignore`).
- La app no recibe la clave root de la BD; usa el usuario `DB_USER`.
- Las claves de IA (desde T09) van solo en el `.env` del VPS.
- Login: contraseña de 10+ caracteres y bloqueo de 15 min tras 5 intentos fallidos.
