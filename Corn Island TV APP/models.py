from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)

class Neighborhood(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    clients = db.relationship('Client', backref='neighborhood', lazy=True)

class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(200))
    phone = db.Column(db.String(20))
    neighborhood_id = db.Column(db.Integer, db.ForeignKey('neighborhood.id'))
    status = db.Column(db.String(20), default='Activo')  # Activo, Cortado
    install_date = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text)
    events = db.relationship('ServiceEvent', backref='client', lazy=True, cascade='all, delete-orphan')
    payments = db.relationship('Payment', backref='client', lazy=True, cascade='all, delete-orphan')

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('client.id'))
    amount = db.Column(db.Float, nullable=False, default=0.0)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    month_paid = db.Column(db.String(7))  # YYYY-MM format
    notes = db.Column(db.Text)

class ServiceEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('client.id'))
    event_type = db.Column(db.String(50))  # Instalacion, Reconexion, Corte
    date = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text)
