import os

# Cargar secrets.env si existe (credenciales permanentes en PythonAnywhere)
_secrets_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'secrets.env')
if os.path.isfile(_secrets_path):
    with open(_secrets_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith('#') and '=' in _line:
                _k, _v = _line.split('=', 1)
                os.environ.setdefault(_k.strip(), _v.strip())

from flask import Flask, redirect, session, url_for
from database import get_db
from auth import auth_bp
from routes.admin import admin_bp
from routes.prestador import prestador_bp
from routes.solicitante import solicitante_bp
from routes.financiero import financiero_bp
from init_db import init_db

app = Flask(__name__)
def _clave_secreta():
    """Clave con la que se firman las sesiones. Si no está la variable
    SECRET_KEY, se usa una clave al azar guardada en el archivo .secret_key
    (fuera de git). Antes había una clave fija escrita en el código, que es
    público en GitHub: con ella cualquiera podía armarse una sesión de admin."""
    clave = os.environ.get('SECRET_KEY', '')
    if clave and clave != 'amparo-clave-secreta-cambiar-en-produccion':
        return clave
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.secret_key')
    if os.path.isfile(ruta):
        with open(ruta) as f:
            guardada = f.read().strip()
        if guardada:
            return guardada
    # Creación atómica: si dos procesos del servidor arrancan a la vez, solo
    # uno escribe la clave y el otro la lee. Si cada uno usara una distinta,
    # las sesiones se cortarían al azar.
    import secrets, time
    try:
        fd = os.open(ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(secrets.token_hex(32))
    except FileExistsError:
        time.sleep(0.5)
    with open(ruta) as f:
        return f.read().strip()


app.secret_key = _clave_secreta()

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(prestador_bp)
app.register_blueprint(solicitante_bp)
app.register_blueprint(financiero_bp)


@app.after_request
def remove_csp_header(response):
    """Elimina cualquier header CSP para evitar bloqueos en desarrollo."""
    response.headers.pop('Content-Security-Policy', None)
    response.headers.pop('X-Content-Security-Policy', None)
    response.headers.pop('X-WebKit-CSP', None)
    return response


@app.template_filter('pesos')
def pesos(valor):
    from database import formato_pesos
    return formato_pesos(valor)


@app.template_filter('fmt_tel')
def fmt_tel(tel):
    if not tel:
        return '—'
    t = tel.strip()
    return t if t.startswith('+') else f'+54 {t}'


with app.app_context():
    init_db()


# ---------------------------------------------------------------------------
# Raíz
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    if 'tipo' not in session:
        return redirect(url_for('auth.login'))
    destinos = {
        'admin':            '/admin/dashboard',
        'admin_financiero': '/admin/dashboard',
        'prestador':        '/prestador/dashboard',
        'solicitante':      '/solicitante/dashboard',
    }
    return redirect(destinos.get(session['tipo'], url_for('auth.login')))


if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
