"""T22b – Solo el responsable edita la EPPA; codocentes y PIE la leen (S4, C14b)."""
import pytest
from conftest import login
from test_t20_plan_anual import catalogo  # noqa: F401  (fixtures compartidas)
from test_t21_eppa_nueva import plan, profe  # noqa: F401
from test_t23_secciones import eppa, semillas  # noqa: F401

from app.db import consultar_uno, ejecutar


@pytest.fixture
def codocente(app, client, eppa, crear_usuario):  # noqa: F811
    """Sesión de Ana, codocente (o PIE) de la EPPA de Macarena."""
    def entrar(rol="codocente"):
        client.post("/auth/logout")
        ana = crear_usuario(email="ana@colegio.cl", nombre="Ana Pérez", roles=["profesor"])
        with app.app_context():
            ejecutar("INSERT INTO eppa_docente (eppa_id, usuario_id, rol_eppa) VALUES (%s, %s, %s)",
                     (eppa, ana, rol))
        login(client, email="ana@colegio.cl")
        return client
    return entrar


def _version(app, eppa):  # noqa: F811
    with app.app_context():
        return consultar_uno("SELECT version_edicion FROM eppa WHERE id = %s", (eppa,))["version_edicion"]


@pytest.mark.parametrize("rol", ["codocente", "pie"])
@pytest.mark.parametrize("slug, datos", [
    ("bc", {"titulo": "X"}),
    ("f", {"contenido_declarativo": "X"}),
    ("i", {"id-0": "", "texto-0": "X"}),
    ("g", {"sello_marista": "X"}),
])
def test_codocente_no_guarda(app, eppa, codocente, rol, slug, datos):  # noqa: F811
    cliente = codocente(rol)
    v = _version(app, eppa)
    assert cliente.post(f"/eppa/{eppa}/{slug}", data=datos).status_code == 403
    assert cliente.post(f"/eppa/{eppa}/autoguardar", data={"seccion": slug, **datos}).status_code == 403
    assert _version(app, eppa) == v


def test_codocente_lee_en_solo_lectura(eppa, codocente):  # noqa: F811
    html = codocente().get(f"/eppa/{eppa}/bc").get_data(as_text=True)
    assert "<fieldset disabled" in html
    assert "solo lectura" in html and "Macarena" in html  # quién la edita
    assert "Guardar y seguir" not in html


def test_responsable_sigue_editando(app, profe, eppa):  # noqa: F811
    html = profe.get(f"/eppa/{eppa}/bc").get_data(as_text=True)
    assert "solo lectura" not in html and "<fieldset disabled" not in html
    assert profe.post(f"/eppa/{eppa}/bc", data={"titulo": "Mía"}).status_code == 302
