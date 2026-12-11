from flask import Blueprint

consultant_bp = Blueprint('consultant', __name__,
                          template_folder='../../templates/consultant')

from . import routes  # noqa
