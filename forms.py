from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, TextAreaField, SubmitField, FileField
from wtforms.validators import DataRequired, Email, Length, Optional

class LoginForm(FlaskForm):
    """Form for administrative sign-in."""
    username = StringField('Username', validators=[DataRequired()], render_kw={"placeholder": "Username"})
    password = PasswordField('Password', validators=[DataRequired()], render_kw={"placeholder": "Password"})
    submit = SubmitField('Sign In')

class ProjectForm(FlaskForm):
    """Form for adding and editing portfolio projects, now including file uploads."""
    title = StringField('Project Title', validators=[DataRequired(), Length(max=100)], render_kw={"placeholder": "Project Title"})
    description = TextAreaField('Project Description', validators=[DataRequired()], render_kw={"placeholder": "Detailed description of the project"})
    link = StringField('Project Link (URL)', validators=[Optional(), Length(max=200)], render_kw={"placeholder": "https://live-project-url.com"})
    
    # New Fields for Media Uploads
    image_file = FileField('Project Primary Image (PNG/JPG)', validators=[Optional()])
    video_file = FileField('Project Video (MP4/MOV)', validators=[Optional()])
    download_file = FileField('Related File Download (PDF/ZIP, etc.)', validators=[Optional()])
    
    submit = SubmitField('Save Project')

class QueryForm(FlaskForm):
    """Public form for audience queries."""
    name = StringField('Your Name', validators=[DataRequired()], render_kw={"placeholder": "Your Name"})
    email = StringField('Your Email', validators=[DataRequired(), Email()], render_kw={"placeholder": "Your Email Address"})
    message = TextAreaField('Your Query', validators=[DataRequired()], render_kw={"placeholder": "Tell me about your project idea or question..."})
    submit = SubmitField('Send Query')