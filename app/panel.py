"""Panel de inicio: accesos según el rol del usuario."""
from flask import Blueprint, render_template
from flask_login import login_required

bp = Blueprint("panel", __name__)


@bp.get("/")
@login_required
def inicio():
    return render_template("panel.html")
