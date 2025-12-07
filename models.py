from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask

# Initialize SQLAlchemy
db = SQLAlchemy()

def init_db(app: Flask):
    """Initializes the database with the Flask application."""
    db.init_app(app)

# --- Database Models ---

class User(db.Model, UserMixin):
    """Model for administrative user accounts."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"User('{self.username}', '{self.email}')"

class Project(db.Model):
    """Model for portfolio projects."""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    link = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # NEW: Columns to store filenames for media assets
    image_file = db.Column(db.String(20), nullable=False, default='default.png') # Stores the secure filename for the project image
    video_file = db.Column(db.String(20), nullable=True) # Stores the secure filename for the video
    download_file = db.Column(db.String(20), nullable=True) # Stores the secure filename for the downloadable asset

    def __repr__(self):
        return f"Project('{self.title}', '{self.created_at}')"

class Query(db.Model):
    """Model for audience contact queries."""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __repr__(self):
        return f"Query('{self.name}', '{self.email}')"