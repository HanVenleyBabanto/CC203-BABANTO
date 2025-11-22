from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import uuid

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
# Keep your DB path
app.config['SQLALCHEMY_DATABASE_URI'] = r'sqlite:///D:\Users\Teejay\Documents\HANLEY\events.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    events = db.relationship('Event', backref='user', lazy=True)


class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    start_date = db.Column(db.String(50), nullable=False)
    start_time = db.Column(db.String(50))
    event_type = db.Column(db.String(50), default='Personal')
    priority = db.Column(db.String(20), default='Medium')
    location = db.Column(db.String(200))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    is_public = db.Column(db.Boolean, default=False)           # NEW: whether the event is public
    share_token = db.Column(db.String(64), unique=True, nullable=True)  # NEW: unique token for sharing
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# Helper: generate an unguessable token for share links
def generate_share_token():
    return uuid.uuid4().hex


# Routes
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            print("=== REGISTER FORM SUBMITTED ===")
            full_name = request.form.get('full_name', '').strip()
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '').strip()

            print("Form data: {}, {}, {}".format(full_name, username, email))

            # Validation
            if not all([full_name, username, email, password]):
                flash('All fields are required!', 'error')
                return render_template('register.html')

            if len(password) < 6:
                flash('Password must be at least 6 characters long!', 'error')
                return render_template('register.html')

            # Check existing users
            existing_email = User.query.filter_by(email=email).first()
            existing_username = User.query.filter_by(username=username).first()

            if existing_email:
                flash('Email already registered!', 'error')
                return render_template('register.html')

            if existing_username:
                flash('Username already taken!', 'error')
                return render_template('register.html')

            # Create user
            hashed_password = generate_password_hash(password)
            new_user = User(
                full_name=full_name,
                username=username,
                email=email,
                password=hashed_password
            )

            db.session.add(new_user)
            db.session.commit()

            print("=== USER CREATED SUCCESSFULLY ===")
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            db.session.rollback()
            print("=== REGISTRATION ERROR: {} ===".format(str(e)))
            flash('Registration failed. Please try again.', 'error')
            return render_template('register.html')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['full_name'] = user.full_name
            session['username'] = user.username
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password!', 'error')

    return render_template('login.html')


@app.route('/dashboard')
def dashboard():
    print("=== DASHBOARD ROUTE CALLED ===")

    if 'user_id' not in session:
        print("No user_id in session - redirecting to login")
        flash('Please login first!', 'error')
        return redirect(url_for('login'))

    try:
        print("User ID in session:", session['user_id'])
        print("User name in session:", session.get('full_name', 'Not found'))

        # Get events for the current user
        events = Event.query.filter_by(user_id=session['user_id']).all()
        print("Number of events found:", len(events))

        # Debug each event
        for i, event in enumerate(events):
            print("Event {}: ID={}, Title='{}', Date='{}', Public={}".format(
                i + 1, event.id, event.title, event.start_date, bool(event.is_public)
            ))

        print("Rendering dashboard template...")
        return render_template('dashboard.html', events=events)

    except Exception as e:
        print("=== DASHBOARD ERROR ===")
        print("Error type:", type(e).__name__)
        print("Error message:", str(e))
        import traceback
        print("Traceback:")
        traceback.print_exc()

        flash('Error loading dashboard. Please try again.', 'error')
        return redirect(url_for('index'))


@app.route('/add_event', methods=['GET', 'POST'])
def add_event():
    if 'user_id' not in session:
        flash('Please login first!', 'error')
        return redirect(url_for('login'))

    if request.method == 'POST':
        try:
            title = request.form.get('title', '').strip()
            description = request.form.get('description', '').strip()
            start_date = request.form.get('start_date', '').strip()
            start_time = request.form.get('start_time', '').strip()
            event_type = request.form.get('event_type', 'Personal')
            priority = request.form.get('priority', 'Medium')
            location = request.form.get('location', '').strip()
            # New: public toggle
            is_public = True if request.form.get('is_public') == 'on' else False

            print("=== ADD EVENT FORM SUBMITTED ===")
            print("Title: {}, Date: {}, Public: {}".format(title, start_date, is_public))
            print("Event Type: {}, Priority: {}".format(event_type, priority))

            if not title or not start_date:
                flash('Title and Date are required!', 'error')
                return render_template('add_event.html')

            token = generate_share_token() if is_public else None

            new_event = Event(
                title=title,
                description=description,
                start_date=start_date,
                start_time=start_time,
                event_type=event_type,
                priority=priority,
                location=location,
                user_id=session['user_id'],
                is_public=is_public,
                share_token=token
            )

            db.session.add(new_event)
            db.session.commit()

            print("=== EVENT CREATED SUCCESSFULLY ===")
            flash('Event added successfully!', 'success')
            return redirect(url_for('dashboard'))

        except Exception as e:
            db.session.rollback()
            print("=== EVENT CREATION ERROR: {} ===".format(str(e)))
            flash('Failed to add event. Please try again.', 'error')
            return render_template('add_event.html')

    return render_template('add_event.html')


@app.route('/edit_event/<int:event_id>', methods=['GET', 'POST'])
def edit_event(event_id):
    if 'user_id' not in session:
        flash('Please login first!', 'error')
        return redirect(url_for('login'))

    event = Event.query.filter_by(id=event_id, user_id=session['user_id']).first()

    if not event:
        flash('Event not found!', 'error')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        try:
            event.title = request.form.get('title', '').strip()
            event.description = request.form.get('description', '').strip()
            event.start_date = request.form.get('start_date', '').strip()
            event.start_time = request.form.get('start_time', '').strip()
            event.event_type = request.form.get('event_type', 'Personal')
            event.priority = request.form.get('priority', 'Medium')
            event.location = request.form.get('location', '').strip()

            # handle public toggle and share token
            new_public = True if request.form.get('is_public') == 'on' else False
            if new_public and not event.share_token:
                event.share_token = generate_share_token()
            if not new_public:
                event.share_token = None
            event.is_public = new_public

            db.session.commit()
            flash('Event updated successfully!', 'success')
            return redirect(url_for('dashboard'))

        except Exception as e:
            db.session.rollback()
            print("=== EVENT UPDATE ERROR: {} ===".format(str(e)))
            flash('Failed to update event. Please try again.', 'error')

    return render_template('edit_event.html', event=event)


@app.route('/delete_event/<int:event_id>')
def delete_event(event_id):
    if 'user_id' not in session:
        flash('Please login first!', 'error')
        return redirect(url_for('login'))

    event = Event.query.filter_by(id=event_id, user_id=session['user_id']).first()

    if event:
        db.session.delete(event)
        db.session.commit()
        flash('Event deleted successfully!', 'success')
    else:
        flash('Event not found!', 'error')

    return redirect(url_for('dashboard'))


@app.route('/share/<int:event_id>')
def share(event_id):
    """
    Owner-only page that shows the public URL for an event (if event is public).
    """
    if 'user_id' not in session:
        flash('Please login first!', 'error')
        return redirect(url_for('login'))

    event = Event.query.filter_by(id=event_id, user_id=session['user_id']).first()
    if not event:
        flash('Event not found!', 'error')
        return redirect(url_for('dashboard'))

    if not event.is_public or not event.share_token:
        flash('This event is private. Make it public to share.', 'error')
        return redirect(url_for('edit_event', event_id=event.id))

    public_url = url_for('public_event_by_token', token=event.share_token, _external=True)
    return render_template('share.html', event=event, public_url=public_url)


@app.route('/public/<token>')
def public_event_by_token(token):
    """Public view for events shared via token. No login required."""
    if not token:
        abort(404)
    event = Event.query.filter_by(share_token=token, is_public=True).first()
    if not event:
        abort(404)
    return render_template('public_event.html', event=event)


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('index'))


# Debug routes (left as-is)
@app.route('/debug-register', methods=['GET', 'POST'])
def debug_register():
    if request.method == 'POST':
        print("=== DEBUG: Form submitted ===")
        print("Form data: {}".format(request.form))
        return """
        <h1>Form Received!</h1>
        <p>Full Name: {}</p>
        <p>Username: {}</p>
        <p>Email: {}</p>
        <p>Password: {}</p>
        <a href="/debug-register">Try again</a>
        """.format(
            request.form.get('full_name'),
            request.form.get('username'),
            request.form.get('email'),
            request.form.get('password')
        )

    return '''
    <!DOCTYPE html>
    <html>
    <head><title>Debug Register</title></head>
    <body>
        <h1>Debug Registration Form</h1>
        <form method="POST">
            <input type="text" name="full_name" placeholder="Full Name" required><br>
            <input type="text" name="username" placeholder="Username" required><br>
            <input type="email" name="email" placeholder="Email" required><br>
            <input type="password" name="password" placeholder="Password" required><br>
            <button type="submit">Test Submit</button>
        </form>
    </body>
    </html>
    '''


@app.route('/test-simple-form', methods=['GET', 'POST'])
def test_simple_form():
    if request.method == 'POST':
        return """
        <h1>Form Working!</h1>
        <p>Full Name: {}</p>
        <p>Username: {}</p>
        <p>Email: {}</p>
        <p>Password: {}</p>
        <a href="/test-simple-form">Test Again</a>
        """.format(
            request.form.get('full_name'),
            request.form.get('username'),
            request.form.get('email'),
            request.form.get('password')
        )

    return '''
    <html>
    <body style="background: #2a5298; color: white; padding: 50px;">
        <h1>Simple Form Test</h1>
        <form method="POST" style="max-width: 400px; margin: 0 auto;">
            <input type="text" name="full_name" placeholder="Full Name" required style="width: 100%; padding: 10px; margin: 10px 0;"><br>
            <input type="text" name="username" placeholder="Username" required style="width: 100%; padding: 10px; margin: 10px 0;"><br>
            <input type="email" name="email" placeholder="Email" required style="width: 100%; padding: 10px; margin: 10px 0;"><br>
            <input type="password" name="password" placeholder="Password" required style="width: 100%; padding: 10px; margin: 10px 0;"><br>
            <button type="submit" style="width: 100%; padding: 12px; background: #00aaff; color: white; border: none;">Test Submit</button>
        </form>
    </body>
    </html>
    '''


# Initialize database
def init_db():
    try:
        with app.app_context():
            db.create_all()
            print("✅ Database initialized successfully!")
    except Exception as e:
        print("❌ Database initialization failed: {}".format(e))


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
