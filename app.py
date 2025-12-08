import os
from flask import Flask, render_template, redirect, url_for, flash, request
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime

# Import DB and Models/Forms
from models import db, User, Project, Query, init_db
from forms import LoginForm, ProjectForm, QueryForm

# --- Configuration ---
app = Flask(__name__)
# Set a strong, random secret key for session management and security
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'a_default_secret_key_for_dev')

# --------------------------------------------------------------------------------
# CRITICAL CHANGE: Use environment variable for PostgreSQL (Vercel)
# If DATABASE_URL is set (on Vercel), use it. Otherwise, use local SQLite.
database_url = os.environ.get('DATABASE_URL')
if database_url and database_url.startswith("postgres://"):
    # Fix URL for SQLAlchemy compatibility if using modern database URL format
    # This replacement is necessary for older SQLAlchemy versions
    database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    # Use local SQLite for development
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
# --------------------------------------------------------------------------------

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# --- Initialize Extensions ---
init_db(app) # Initialize SQLAlchemy with the Flask app

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # Set the view function for the login page
login_manager.login_message_category = 'warning'

# --- Flask-Login User Loader ---
@login_manager.user_loader
def load_user(user_id):
    """Required function to reload the user object from the session."""
    return db.session.get(User, int(user_id))

# --- Setup Function (Run once to create initial Admin User) ---
def create_initial_admin():
    """Creates a default admin user if one doesn't exist."""
    with app.app_context():
        # Check if the 'admin' user exists
        if User.query.filter_by(username='admin').first() is None:
            # Hash the default password 'password123' (CHANGE THIS IMMEDIATELY)
            hashed_password = generate_password_hash('password123')
            admin_user = User(
                username='admin',
                email='admin@portfolio.com',
                password_hash=hashed_password
            )
            db.session.add(admin_user)
            db.session.commit()
            print("--- DEFAULT ADMIN USER CREATED ---")
            print("Username: admin | Password: password123")
            print("!!! PLEASE CHANGE THE PASSWORD IMMEDIATELY AFTER FIRST LOGIN !!!")


# --- TEMPORARY DEPLOYMENT ROUTE (MUST BE DELETED AFTER FIRST RUN) ---
@app.route('/setup-db-init-route-delete-me')
def setup_db():
    """TEMPORARY ROUTE: Initializes the database and creates the admin user."""
    # Only allow this route to run if we are in a production environment (i.e., DATABASE_URL is set)
    if os.environ.get('DATABASE_URL'):
        with app.app_context():
            db.create_all()
            create_initial_admin()
        return "Database tables created successfully and initial admin user configured. **NOW DELETE THIS ROUTE IMMEDIATELY**"
    return "Database setup can only be run in a production environment."
# -------------------------------------------------------------------

# --- Routes: Public Portfolio View ---

@app.route('/')
def index():
    """Public homepage displaying the portfolio projects."""
    projects = Project.query.order_by(Project.created_at.desc()).all()
    # Mock 'about' data - Replace this with your actual details
    about_data = {
        'name': 'Your Name',
        'title': 'Software Developer & Data Scientist',
        'bio': "Welcome to my digital space! I specialize in Python-based web development and data analysis. This portfolio showcases projects that blend technical skill with practical application. Feel free to browse and reach out with any questions!",
        'image_url': 'https://placehold.co/150x150/000000/FFFFFF/png?text=Profile'
    }
    return render_template('index.html', projects=projects, about=about_data)

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    """Public form for submitting audience queries."""
    form = QueryForm()
    if form.validate_on_submit():
        try:
            new_query = Query(
                name=form.name.data,
                email=form.email.data,
                message=form.message.data
            )
            db.session.add(new_query)
            db.session.commit()
            flash('Your query has been submitted successfully! I will get back to you soon.', 'success')
            return redirect(url_for('contact'))
        except Exception as e:
            db.session.rollback()
            flash(f'An error occurred while submitting your query: {e}', 'error')
            
    return render_template('contact.html', form=form)


# --- Routes: Admin / Authentication ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login page."""
    if current_user.is_authenticated:
        return redirect(url_for('admin_dashboard'))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            login_user(user)
            # Redirect to the page they were trying to access, or the dashboard
            next_page = request.args.get('next')
            flash('Signed in successfully!', 'success')
            return redirect(next_page or url_for('admin_dashboard'))
        else:
            flash('Login Unsuccessful. Invalid username or password.', 'error')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    """Logs the currently authenticated user out."""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/admin')
@login_required
def admin_dashboard():
    """Admin dashboard to manage projects and queries."""
    query_count = Query.query.count()
    projects = Project.query.order_by(Project.created_at.desc()).all()
    project_count = len(projects)
    
    # We pass the list of projects to the dashboard for listing/editing
    return render_template('admin_dashboard.html', query_count=query_count, projects=projects, project_count=project_count)

# --- Routes: Project Management ---

@app.route('/admin/project/new', methods=['GET', 'POST'])
@login_required
def add_project():
    """Admin page to add a new project."""
    form = ProjectForm()
    if form.validate_on_submit():
        try:
            project = Project(
                title=form.title.data,
                description=form.description.data,
                link=form.link.data
            )
            db.session.add(project)
            db.session.commit()
            flash('New project added successfully!', 'success')
            return redirect(url_for('admin_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash(f'An error occurred while adding the project: {e}', 'error')

    return render_template('add_project.html', title='Add New Project', form=form)

@app.route('/admin/project/<int:project_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_project(project_id):
    """Admin page to edit an existing project."""
    project = db.session.get(Project, project_id)
    if project is None:
        flash('Project not found.', 'error')
        return redirect(url_for('admin_dashboard'))

    form = ProjectForm(obj=project) # Populate form with current project data
    
    if form.validate_on_submit():
        try:
            project.title = form.title.data
            project.description = form.description.data
            project.link = form.link.data
            db.session.commit()
            flash('Project updated successfully!', 'success')
            return redirect(url_for('admin_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash(f'An error occurred while updating the project: {e}', 'error')
    
    return render_template('add_project.html', title=f'Edit Project: {project.title}', form=form)

@app.route('/admin/project/<int:project_id>/delete', methods=['POST'])
@login_required
def delete_project(project_id):
    """Admin route to delete a project (POST required for security)."""
    project = db.session.get(Project, project_id)
    if project:
        try:
            db.session.delete(project)
            db.session.commit()
            flash(f'Project "{project.title}" deleted.', 'info')
        except Exception as e:
            db.session.rollback()
            flash(f'An error occurred while deleting the project: {e}', 'error')
    else:
        flash('Project not found.', 'error')
    return redirect(url_for('admin_dashboard'))

# --- Routes: Query Management ---

@app.route('/admin/queries')
@login_required
def view_queries():
    """Admin page to view all submitted audience queries."""
    queries = Query.query.order_by(Query.created_at.desc()).all()
    return render_template('view_queries.html', queries=queries)

@app.route('/admin/query/<int:query_id>/delete', methods=['POST'])
@login_required
def delete_query(query_id):
    """Admin route to delete a query."""
    query = db.session.get(Query, query_id)
    if query:
        try:
            db.session.delete(query)
            db.session.commit()
            flash('Query deleted.', 'info')
        except Exception as e:
            db.session.rollback()
            flash(f'An error occurred while deleting the query: {e}', 'error')
    else:
        flash('Query not found.', 'error')
    return redirect(url_for('view_queries'))


# --- Run Application ---
if __name__ == '__main__':
    # Initialize DB and create admin user if necessary before running the app
    with app.app_context():
        db.create_all()
    create_initial_admin()
    # Run the application
    app.run(debug=True)