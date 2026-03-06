from flask import Flask, render_template, redirect, url_for, request, send_file, flash
from models import db, User, Client, Payment, ServiceEvent, Neighborhood
from utils import generar_reporte_excel
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime
import os

app = Flask(__name__)
base_dir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(base_dir, 'corn_island.db')
app.config['SECRET_KEY'] = 'isla_2026_key'

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        db.session.add(User(username='admin', password='admin123'))
        db.session.commit()

# ─── AUTH ────────────────────────────────────────────────────────────────────

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u = User.query.filter_by(username=request.form['username']).first()
        if u and u.password == request.form['password']:
            login_user(u)
            return redirect(url_for('dashboard'))
        flash('Usuario o contraseña incorrectos', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ─── DASHBOARD ───────────────────────────────────────────────────────────────

@app.route('/')
@login_required
def dashboard():
    activos = Client.query.filter_by(status='Activo').count()
    cortados = Client.query.filter_by(status='Cortado').count()
    total = Client.query.count()
    mes_actual = datetime.utcnow().strftime('%Y-%m')
    pagos_mes = Payment.query.filter_by(month_paid=mes_actual).count()
    # Recents
    recent_payments = Payment.query.order_by(Payment.date.desc()).limit(5).all()
    recent_events = ServiceEvent.query.order_by(ServiceEvent.date.desc()).limit(5).all()
    return render_template('dashboard.html',
        activos=activos, cortados=cortados, total=total,
        pagos_mes=pagos_mes, recent_payments=recent_payments,
        recent_events=recent_events)

# ─── CLIENTS ─────────────────────────────────────────────────────────────────

@app.route('/clients')
@login_required
def clients():
    q = request.args.get('q', '')
    status = request.args.get('status', '')
    barrio_id = request.args.get('barrio', '')
    query = Client.query
    if q:
        query = query.filter(Client.name.ilike(f'%{q}%'))
    if status:
        query = query.filter_by(status=status)
    if barrio_id:
        query = query.filter_by(neighborhood_id=int(barrio_id))
    clientes = query.order_by(Client.name).all()
    barrios = Neighborhood.query.order_by(Neighborhood.name).all()
    return render_template('clients.html', clients=clientes, barrios=barrios, q=q, status=status, barrio_id=barrio_id)

@app.route('/clients/add', methods=['GET', 'POST'])
@login_required
def add_client():
    barrios = Neighborhood.query.order_by(Neighborhood.name).all()
    if request.method == 'POST':
        c = Client(
            name=request.form['name'],
            address=request.form.get('address', ''),
            phone=request.form.get('phone', ''),
            neighborhood_id=request.form.get('neighborhood_id') or None,
            status=request.form.get('status', 'Activo'),
            notes=request.form.get('notes', '')
        )
        db.session.add(c)
        db.session.flush()  # get c.id
        # Register first installation event
        ev = ServiceEvent(client_id=c.id, event_type='Instalacion', notes='Instalación inicial')
        db.session.add(ev)
        db.session.commit()
        flash(f'Cliente {c.name} agregado correctamente.', 'success')
        return redirect(url_for('client_detail', client_id=c.id))
    return render_template('client_form.html', client=None, barrios=barrios, title='Agregar Cliente')

@app.route('/clients/<int:client_id>')
@login_required
def client_detail(client_id):
    c = Client.query.get_or_404(client_id)
    payments = Payment.query.filter_by(client_id=client_id).order_by(Payment.date.desc()).all()
    events = ServiceEvent.query.filter_by(client_id=client_id).order_by(ServiceEvent.date.desc()).all()
    return render_template('client_detail.html', client=c, payments=payments, events=events)

@app.route('/clients/<int:client_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_client(client_id):
    c = Client.query.get_or_404(client_id)
    barrios = Neighborhood.query.order_by(Neighborhood.name).all()
    if request.method == 'POST':
        c.name = request.form['name']
        c.address = request.form.get('address', '')
        c.phone = request.form.get('phone', '')
        c.neighborhood_id = request.form.get('neighborhood_id') or None
        c.status = request.form.get('status', 'Activo')
        c.notes = request.form.get('notes', '')
        db.session.commit()
        flash('Cliente actualizado.', 'success')
        return redirect(url_for('client_detail', client_id=c.id))
    return render_template('client_form.html', client=c, barrios=barrios, title='Editar Cliente')

@app.route('/clients/<int:client_id>/delete', methods=['POST'])
@login_required
def delete_client(client_id):
    c = Client.query.get_or_404(client_id)
    db.session.delete(c)
    db.session.commit()
    flash('Cliente eliminado.', 'warning')
    return redirect(url_for('clients'))

# ─── PAYMENTS ────────────────────────────────────────────────────────────────

@app.route('/clients/<int:client_id>/payment', methods=['GET', 'POST'])
@login_required
def add_payment(client_id):
    c = Client.query.get_or_404(client_id)
    if request.method == 'POST':
        p = Payment(
            client_id=client_id,
            amount=float(request.form.get('amount', 0)),
            month_paid=request.form.get('month_paid', ''),
            notes=request.form.get('notes', '')
        )
        db.session.add(p)
        # If client was cut, reinstate
        if c.status == 'Cortado':
            c.status = 'Activo'
            ev = ServiceEvent(client_id=client_id, event_type='Reconexion', notes='Reconectado al pagar')
            db.session.add(ev)
        db.session.commit()
        flash('Pago registrado.', 'success')
        return redirect(url_for('client_detail', client_id=client_id))
    mes_actual = datetime.utcnow().strftime('%Y-%m')
    return render_template('add_payment.html', client=c, mes_actual=mes_actual)

@app.route('/clients/<int:client_id>/cut', methods=['POST'])
@login_required
def cut_service(client_id):
    c = Client.query.get_or_404(client_id)
    c.status = 'Cortado'
    ev = ServiceEvent(client_id=client_id, event_type='Corte', notes=request.form.get('notes', ''))
    db.session.add(ev)
    db.session.commit()
    flash(f'Servicio de {c.name} cortado.', 'warning')
    return redirect(url_for('client_detail', client_id=client_id))

@app.route('/clients/<int:client_id>/reconnect', methods=['POST'])
@login_required
def reconnect_service(client_id):
    c = Client.query.get_or_404(client_id)
    c.status = 'Activo'
    ev = ServiceEvent(client_id=client_id, event_type='Reconexion', notes=request.form.get('notes', ''))
    db.session.add(ev)
    db.session.commit()
    flash(f'Servicio de {c.name} reconectado.', 'success')
    return redirect(url_for('client_detail', client_id=client_id))

@app.route('/payments')
@login_required
def payments():
    mes = request.args.get('mes', datetime.utcnow().strftime('%Y-%m'))
    pagos = Payment.query.filter_by(month_paid=mes).order_by(Payment.date.desc()).all()
    total = sum(p.amount for p in pagos)
    return render_template('payments.html', pagos=pagos, mes=mes, total=total)

# ─── EVENTS ──────────────────────────────────────────────────────────────────

@app.route('/events')
@login_required
def events():
    tipo = request.args.get('tipo', '')
    mes = request.args.get('mes', '')
    query = ServiceEvent.query
    if tipo:
        query = query.filter_by(event_type=tipo)
    if mes:
        from sqlalchemy import extract
        year, month = mes.split('-')
        query = query.filter(
            db.extract('year', ServiceEvent.date) == int(year),
            db.extract('month', ServiceEvent.date) == int(month)
        )
    evs = query.order_by(ServiceEvent.date.desc()).all()
    return render_template('events.html', events=evs, tipo=tipo, mes=mes)

# ─── NEIGHBORHOODS ───────────────────────────────────────────────────────────

@app.route('/neighborhoods', methods=['GET', 'POST'])
@login_required
def neighborhoods():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if name and not Neighborhood.query.filter_by(name=name).first():
            db.session.add(Neighborhood(name=name))
            db.session.commit()
            flash(f'Barrio "{name}" agregado.', 'success')
        else:
            flash('Nombre vacío o ya existe.', 'warning')
        return redirect(url_for('neighborhoods'))
    barrios = Neighborhood.query.order_by(Neighborhood.name).all()
    return render_template('neighborhoods.html', barrios=barrios)

@app.route('/neighborhoods/<int:nid>/delete', methods=['POST'])
@login_required
def delete_neighborhood(nid):
    n = Neighborhood.query.get_or_404(nid)
    db.session.delete(n)
    db.session.commit()
    flash('Barrio eliminado.', 'warning')
    return redirect(url_for('neighborhoods'))

# ─── EXPORT & BACKUP ─────────────────────────────────────────────────────────

@app.route('/export_excel')
@login_required
def export_excel():
    mes = request.args.get('mes', datetime.utcnow().strftime('%Y-%m'))
    pagos = Payment.query.filter_by(month_paid=mes).all()
    evs = ServiceEvent.query.all()
    output = generar_reporte_excel(pagos, evs, mes)
    filename = f'Reporte_CornIslandTV_{mes}.xlsx'
    return send_file(output, download_name=filename, as_attachment=True,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/download_db')
@login_required
def download_db():
    db_path = os.path.join(base_dir, 'corn_island.db')
    return send_file(db_path, download_name='corn_island_backup.db', as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')
