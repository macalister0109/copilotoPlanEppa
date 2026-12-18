"""Profesores por especialidad · P05 – «Ver como» del admin (C11, C12)."""
import pytest
from conftest import CLAVE, login
from test_p04_plan_por_especialidad import _cursos, _pagina, escuela  # noqa: F401  (fixture compartida)


@pytest.fixture
def admin(client, escuela):  # noqa: F811
    # El admin también es profesor: así puede abrir «Nuevo plan anual».
    from app.auth.modelo import crear_usuario
    with client.application.app_context():
        crear_usuario(nombre="Mac", email="mac@colegio.cl", password=CLAVE, roles=["admin", "profesor"])
    login(client, email="mac@colegio.cl")
    return client


def _ver_como(client, valor, volver="/planes/nuevo?anio=2026"):
    return client.post("/admin/vista", data={"especialidad_id": valor, "volver": volver})


def test_admin_sin_ver_como_ve_todo(admin, escuela):  # noqa: F811
    html = _pagina(admin)
    for nombre in ("Programación y bases de datos", "Corte y soldadura", "Lengua y literatura"):
        assert nombre in html
    assert _cursos(html) == {"3° F", "3° G", "1° A"}


def test_selector_en_la_barra_superior(admin, escuela):  # noqa: F811
    html = admin.get("/").get_data(as_text=True)
    assert 'action="/admin/vista"' in html and '<label' in html and "Ver como" in html
    assert "Admin (todo)" in html and "Profesor de Construcciones metálicas" in html


def test_ver_como_programacion_y_volver_a_todo(admin, escuela):  # noqa: F811
    r = _ver_como(admin, str(escuela["prog"]))
    assert r.status_code == 302 and r.headers["Location"].endswith("/planes/nuevo?anio=2026")
    html = _pagina(admin)
    assert "Programación y bases de datos" in html and "Corte y soldadura" not in html
    assert _cursos(html) == {"3° F"}
    assert f'value="{escuela["prog"]}" selected' in html
    _ver_como(admin, "")
    assert "Corte y soldadura" in _pagina(admin)


def test_ver_como_formacion_general(admin, escuela):  # noqa: F811
    _ver_como(admin, str(escuela["fg"]))
    html = _pagina(admin)
    assert "Lengua y literatura" in html and "Corte y soldadura" not in html
    assert _cursos(html) == {"3° F", "3° G", "1° A"}


def test_especialidad_inexistente_no_cambia_la_vista(admin, escuela):  # noqa: F811
    _ver_como(admin, str(escuela["prog"]))
    _ver_como(admin, "999999")
    assert "Corte y soldadura" not in _pagina(admin)  # se mantiene Programación
    _ver_como(admin, "abc")
    assert "Corte y soldadura" not in _pagina(admin)


def test_volver_solo_a_rutas_internas(admin, escuela):  # noqa: F811
    r = _ver_como(admin, "", volver="https://malo.example/")
    assert r.status_code == 302 and "malo.example" not in r.headers["Location"]


def test_cerrar_sesion_olvida_ver_como(admin, escuela):  # noqa: F811
    _ver_como(admin, str(escuela["prog"]))
    admin.post("/auth/logout")
    login(admin, email="mac@colegio.cl")
    assert "Corte y soldadura" in _pagina(admin)


def test_profesor_no_puede_usar_ver_como(app, client, escuela):  # noqa: F811
    login(client)
    assert _ver_como(client, str(escuela["prog"])).status_code == 403
    assert "/admin/vista" not in client.get("/").get_data(as_text=True)
