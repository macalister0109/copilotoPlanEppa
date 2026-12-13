# copilotoPlanEppa

Un ayudante de las planificaciones en el estilo marista; no sirve para otros colegios: tiene el Modelo Marista de Evangelización.


App web (Flask + MariaDB) que acompaña a los docentes del Colegio Marista Marcelino Champagnat
en la planificación de EPPA. Spec y tickets en `docs/specs/`.

## Desarrollo local

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows (Git Bash)
cp .env.example .env        # completa SECRET_KEY; con Docker: DB_PORT=3307, DB_PASSWORD=dev
docker compose up -d bd     # MariaDB 10.11 en el puerto 3307
.venv/Scripts/python -m pytest
```

Los tests usan solo la BD `copiloto_test` (el nombre debe terminar en `_test`).

## Despliegue

En el VPS, con `docker-compose.prod.yml`, nginx y certbot: ver [docs/despliegue.md](docs/despliegue.md).
