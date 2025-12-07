import os
import secrets # Used for generating secure filenames
from PIL import Image # Used for resizing images (pip install Pillow)
from flask import Flask, render_template, redirect, url_for, flash, request
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename # Used to secure filenames
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime

# Import DB and Models/Forms
from models import db, User, Project, Query, init_db
from forms import LoginForm, ProjectForm, QueryForm

# --- Configuration ---
app = Flask(__name__)
# Set a strong, random secret key for session management and security
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'a_default_secret_key_for_dev')
# Configure SQLite database URI. Creates a file named 'site.db'.
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# New Configuration for Uploads
UPLOAD_FOLDER = os.path.join(app.root_path, 'static/project_files')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure the upload directory exists
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Allowed file extensions for validation
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg'}
ALLOWED_VIDEO_EXTENSIONS = {'mp4', 'mov', 'avi'}
ALLOWED_DOWNLOAD_EXTENSIONS = {'pdf', 'zip', 'rar', 'doc', 'docx', 'txt', 'pptx', 'xlsx'}
# Combined extensions for Query file uploads (must match what is used in forms.py)
ALLOWED_QUERY_EXTENSIONS = ALLOWED_DOWNLOAD_EXTENSIONS.union(ALLOWED_IMAGE_EXTENSIONS).union({'sch', 'brd', 'dxf', 'dwg'})

# --- Utility Functions for File Management ---

def allowed_file(filename, allowed_extensions):
    """Checks if a filename has an allowed extension."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions

def save_file(form_file, allowed_extensions, size_limit=None):
    """
    Saves the uploaded file with a secure, random filename and returns the new filename.
    Returns None if the file is invalid or not provided.
    """
    if form_file.data:
        filename = form_file.data.filename
        if filename != '' and allowed_file(filename, allowed_extensions):
            random_hex = secrets.token_hex(8)
            _, f_ext = os.path.splitext(filename)
            file_fn = random_hex + f_ext
            
            # Use secure_filename to prevent directory traversal attacks
            secure_name = secure_filename(file_fn)
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], secure_name)

            # Optional: Resize image if it's an image file
            if f_ext.lower().lstrip('.') in ALLOWED_IMAGE_EXTENSIONS:
                try:
                    i = Image.open(form_file.data)
                    # Resize image for optimal web display (e.g., max width 800px)
                    i.thumbnail((800, 800))
                    i.save(file_path)
                except Exception as e:
                    print(f"Error processing image with Pillow: {e}")
                    # Fallback to saving raw file if PIL fails
                    form_file.data.save(file_path)
            else:
                # Save the raw file for videos, downloads, or non-image queries
                form_file.data.save(file_path)
            
            return secure_name
    return None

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

# --- Routes: Public Portfolio View ---

@app.route('/')
def index():
    """Public homepage displaying the portfolio projects."""
    projects = Project.query.order_by(Project.created_at.desc()).all()
    # Mock 'about' data - Replace this with your actual details
    about_data = {
        'name': 'M Saadat UlHaq Khan',
        'title': 'Design,Simulation and Development Engineer',
        'bio': 'I am an Electronic Engineer specializing in the complete product lifecycle, from initial design and simulation to development and validation. My expertise lies in translating complex specifications into robust, high-performance hardware solutions, utilizing advanced simulation tools to ensure reliability and efficiency before manufacturing. This portfolio showcases my work in PCB design, analog/digital circuit development, and system integration.',
        'image_url': '/static/profile_picture.png'
    }
    return render_template('index.html', projects=projects, about=about_data)

# FIX: This route is correctly placed here to be registered by Flask when the app starts.
@app.route('/project/<int:project_id>')
def project_detail(project_id):
    """Public view for a single project, fetching all stored media."""
    project = Project.query.get_or_404(project_id)
    return render_template('project_detail.html', project=project)


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    """Public form for submitting audience queries, supporting file uploads via QueryForm."""
    form = QueryForm()
    
    if form.validate_on_submit():
        # 1. Handle Query File Upload (Optional)
        query_fn = save_file(form.query_file, ALLOWED_QUERY_EXTENSIONS)

        try:
            new_query = Query(
                name=form.name.data,
                email=form.email.data,
                message=form.message.data,
                query_file=query_fn # Store the filename (or None)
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
    # Note: enctype="multipart/form-data" is required in the HTML form for file uploads
    form = ProjectForm()
    if form.validate_on_submit():
        try:
            # 1. Handle File Uploads
            image_fn = save_file(form.image_file, ALLOWED_IMAGE_EXTENSIONS)
            video_fn = save_file(form.video_file, ALLOWED_VIDEO_EXTENSIONS)
            download_fn = save_file(form.download_file, ALLOWED_DOWNLOAD_EXTENSIONS)
            
            # 2. Create Project Entry
            project = Project(
                title=form.title.data,
                description=form.description.data,
                link=form.link.data,
                # Use uploaded filenames, falling back to existing/default if not provided
                image_file=image_fn if image_fn else 'default.png', 
                video_file=video_fn,
                download_file=download_fn
            )
            db.session.add(project)
            db.session.commit()
            flash('New project added successfully!', 'success')
            # Redirect to the new detail page or dashboard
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
            # 1. Handle File Uploads (Only replace if a new file is provided)
            image_fn = save_file(form.image_file, ALLOWED_IMAGE_EXTENSIONS)
            video_fn = save_file(form.video_file, ALLOWED_VIDEO_EXTENSIONS)
            download_fn = save_file(form.download_file, ALLOWED_DOWNLOAD_EXTENSIONS)

            # 2. Update Project Data
            project.title = form.title.data
            project.description = form.description.data
            project.link = form.link.data
            
            # Update file fields only if a new file was uploaded
            if image_fn:
                # TODO: Add logic here to delete old image file from the filesystem if needed
                project.image_file = image_fn
            if video_fn:
                # TODO: Add logic here to delete old video file from the filesystem if needed
                project.video_file = video_fn
            if download_fn:
                # TODO: Add logic here to delete old download file from the filesystem if needed
                project.download_file = download_fn
                
            db.session.commit()
            flash('Project updated successfully!', 'success')
            return redirect(url_for('admin_dashboard'))
        except Exception as e:
            db.session.rollback()
            flash(f'An error occurred while updating the project: {e}', 'error')
    
    # Pre-populate the form for GET request
    return render_template('add_project.html', title=f'Edit Project: {project.title}', form=form, project=project)

@app.route('/admin/project/<int:project_id>/delete', methods=['POST'])
@login_required
def delete_project(project_id):
    """Admin route to delete a project (POST required for security)."""
    project = db.session.get(Project, project_id)
    if project:
        try:
            # TODO: Add logic here to delete associated files (image, video, download) from the file system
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
            # TODO: Add logic here to delete associated query_file from the file system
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
        # This will create the database file and the tables defined in models.py
        db.create_all()
    create_initial_admin()
    app.run(debug=True)