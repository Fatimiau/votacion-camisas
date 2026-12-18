import hmac
import os
import secrets
from io import BytesIO

from flask import Flask, abort, jsonify, render_template, request, send_file
from flask_sqlalchemy import SQLAlchemy
from PIL import Image, UnidentifiedImageError
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

app = Flask(__name__)
db_url = os.environ.get('DATABASE_URL', 'sqlite:///votos.db')
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql://', 1)
app.config.update(
    SQLALCHEMY_DATABASE_URI=db_url,
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
    JSON_AS_ASCII=False,
)
db = SQLAlchemy(app)


class Design(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    image = db.Column(db.LargeBinary, nullable=False)
    mime = db.Column(db.String(40), nullable=False)


class Invitation(db.Model):
    token = db.Column(db.String(80), primary_key=True)
    design_id = db.Column(db.Integer, db.ForeignKey('design.id'), nullable=True)


with app.app_context():
    db.create_all()


def admin_required():
    expected = os.environ.get('ADMIN_PASSWORD', '')
    entered = request.headers.get('X-Admin-Password', '')
    if not expected or not hmac.compare_digest(entered, expected):
        abort(401, description='Contraseña de administración incorrecta.')


def design_data(item):
    return {'id': item.id, 'name': item.name, 'image': f'/imagen/{item.id}'}


@app.get('/')
def home():
    return render_template('index.html', token=None, invalid=False)


@app.get('/v/<token>')
def ballot(token):
    invitation = db.session.get(Invitation, token)
    return render_template('index.html', token=token if invitation else None, invalid=not bool(invitation))


@app.get('/api/boleta/<token>')
def ballot_data(token):
    invitation = db.session.get(Invitation, token)
    if invitation is None:
        abort(404, description='Este enlace no existe.')
    designs = Design.query.order_by(Design.id).all()
    return jsonify({'voted': invitation.design_id is not None,
                    'selected': invitation.design_id,
                    'designs': [design_data(item) for item in designs]})


@app.post('/api/votar/<token>')
def vote(token):
    invitation = db.session.get(Invitation, token)
    if invitation is None:
        abort(404, description='Enlace de votación inválido.')
    payload = request.get_json(silent=True) or {}
    try:
        design_id = int(payload.get('design_id'))
    except (ValueError, TypeError):
        abort(400, description='Selecciona una camisa.')
    if db.session.get(Design, design_id) is None:
        abort(400, description='La camisa seleccionada no existe.')
    # UPDATE atómico: solo se permite pasar de NULL a un voto, incluso con dos clics simultáneos.
    updated = db.session.execute(
        update(Invitation)
        .where(Invitation.token == token, Invitation.design_id.is_(None))
        .values(design_id=design_id)
    )
    db.session.commit()
    if updated.rowcount != 1:
        return jsonify({'error': 'Este enlace ya ha votado.'}), 409
    return jsonify({'ok': True})


@app.get('/imagen/<int:design_id>')
def image(design_id):
    item = db.session.get(Design, design_id)
    if not item:
        abort(404)
    response = send_file(BytesIO(item.image), mimetype=item.mime, max_age=3600)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


@app.get('/admin')
def admin_panel():
    return render_template('admin.html')


@app.get('/api/admin/datos')
def admin_data():
    admin_required()
    designs = Design.query.order_by(Design.id).all()
    invites = Invitation.query.order_by(Invitation.token).all()
    counts = {d.id: 0 for d in designs}
    for invite in invites:
        if invite.design_id in counts:
            counts[invite.design_id] += 1
    return jsonify({'designs': [{**design_data(d), 'votes': counts[d.id]} for d in designs],
                    'invites': [{'token': i.token, 'voted': i.design_id is not None} for i in invites],
                    'total': len(invites), 'cast': sum(i.design_id is not None for i in invites)})


@app.post('/api/admin/disenos')
def upload():
    admin_required()
    name = (request.form.get('name') or '').strip()[:100]
    upload_file = request.files.get('image')
    if not name or not upload_file:
        abort(400, description='Indica un nombre y una imagen.')
    raw = upload_file.read()
    if not raw or len(raw) > 4 * 1024 * 1024:
        abort(400, description='La imagen debe pesar menos de 4 MB.')
    try:
        with Image.open(BytesIO(raw)) as photo:
            photo.verify()
        with Image.open(BytesIO(raw)) as photo:
            if photo.format not in ('JPEG', 'PNG', 'WEBP'):
                raise ValueError('Formato no permitido')
            if photo.width * photo.height > 20_000_000:
                raise ValueError('Imagen demasiado grande')
            mime = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp'}[photo.format]
    except (UnidentifiedImageError, OSError, ValueError):
        abort(400, description='Sube JPG, PNG o WEBP válido, de máximo 20 megapíxeles.')
    db.session.add(Design(name=name, image=raw, mime=mime))
    db.session.commit()
    return jsonify({'ok': True}), 201


@app.post('/api/admin/invitaciones')
def generate_invites():
    admin_required()
    payload = request.get_json(silent=True) or {}
    try:
        quantity = int(payload.get('quantity'))
    except (ValueError, TypeError):
        abort(400, description='Introduce una cantidad válida.')
    if not 1 <= quantity <= 200:
        abort(400, description='Genera entre 1 y 200 enlaces por vez.')
    if Design.query.count() < 2:
        abort(400, description='Sube al menos dos diseños primero.')
    for _ in range(quantity):
        db.session.add(Invitation(token=secrets.token_urlsafe(24)))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(500, description='Error al generar enlaces. Inténtalo otra vez.')
    return jsonify({'ok': True}), 201


@app.errorhandler(413)
def too_big(_error):
    return jsonify({'error': 'Archivo demasiado grande (máximo 5 MB de solicitud).'}), 413


@app.errorhandler(400)
@app.errorhandler(401)
@app.errorhandler(404)
def known_error(error):
    return jsonify({'error': error.description}), error.code


if __name__ == '__main__':
    app.run(debug=False, port=int(os.environ.get('PORT', 5000)))
