"""Instrumentos · I07 – Admin: proveedor «Instrumentos de evaluación» y prompts de instrumentos editables."""
from test_t13a_admin_ia import _config, _form, admin  # noqa: F401  (fixtures compartidas)

from app.admin import prompts as admin_prompts
from app.services import ia
from app.services import instrumentos as ins


def test_proveedor_en_el_admin(app, admin):  # noqa: F811
    html = admin.get("/admin/ia").get_data(as_text=True)
    assert "Instrumentos de evaluación" in html and 'name="ia_proveedor_instrumento"' in html
    assert admin.post("/admin/ia", data=_form(ia_proveedor_instrumento="groq")).status_code == 302
    assert _config(app, "ia_proveedor_instrumento") == "groq"
    with app.app_context():
        assert ia.proveedor_de("instrumento") == "groq"


def test_proveedor_invalido(app, admin):  # noqa: F811
    r = admin.post("/admin/ia", data=_form(ia_proveedor_instrumento="otro"))
    assert r.status_code == 422 and _config(app, "ia_proveedor_instrumento") is None


def test_prompts_de_instrumentos_en_el_admin():
    claves = [c for c, _, grupo in admin_prompts.CLAVES if grupo == "Instrumentos de evaluación"]
    assert claves == ["instrumento_base", *[f"instrumento_{t}" for t in ins.TIPOS]]
