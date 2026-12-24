from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

MIN_PASSWORD_LENGTH = 10

web_bp = Blueprint('web', __name__)


def _service(name):
    return current_app.extensions[name]


def _result(result):
    return jsonify(result), 200 if result['status'] == 'success' else 400


@web_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('web.dashboard'))
    return render_template('index.html')


@web_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = _service('auth').validate_user(request.form.get('username'), request.form.get('password'))
        if user:
            login_user(user)
            return redirect(url_for('web.dashboard'))
        flash('Invalid username or password')
    return render_template('login.html')


@web_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return redirect(url_for('web.index'))


@web_bp.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')


@web_bp.route('/password', methods=['GET', 'POST'])
@login_required
def password():
    if request.method == 'POST':
        auth = _service('auth')
        new_password = request.form.get('new_password', '')
        if not auth.validate_user(current_user.id, request.form.get('current_password')):
            flash('Current password is wrong')
        elif len(new_password) < MIN_PASSWORD_LENGTH:
            flash(f'New password needs at least {MIN_PASSWORD_LENGTH} characters')
        else:
            auth.change_password(current_user.id, new_password)
            return redirect(url_for('web.dashboard'))
    return render_template('password.html')


@web_bp.route('/api/status')
@login_required
def status():
    return jsonify({
        'system': _service('monitor').get_stats(),
        'mining': _service('miner').get_status(),
    })


@web_bp.route('/api/start', methods=['POST'])
@login_required
def start_mining():
    return _result(_service('miner').start_mining(request.get_json()))


@web_bp.route('/api/stop', methods=['POST'])
@login_required
def stop_mining():
    return _result(_service('miner').stop_mining())
