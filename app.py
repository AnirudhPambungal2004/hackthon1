import uuid
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

# ------------------ CONFIG ------------------
app = Flask(__name__)
app.secret_key = 'a_secure_random_key_for_hackathon'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///temple.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ------------------ CACHE PREVENTION ------------------
@app.after_request
def add_header(response):
    """
    Prevents browser caching so back button cannot access protected pages after logout.
    """
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# ------------------ MODELS ------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.String(10), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    slot = db.Column(db.String(20), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    route = db.Column(db.String(100), nullable=False)
    user = db.relationship('User', backref='bookings')

# ------------------ HELPERS ------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

CAPACITY_DATA = {
    "08:00-09:00": {"max": 400},
    "09:00-10:00": {"max": 400},
    "10:00-11:00": {"max": 300},
    "11:00-12:00": {"max": 200},
    "12:00-13:00": {"max": 350},
    "13:00-14:00": {"max": 350},
}

def get_available_slots():
    slots_with_status = {}
    for slot, data in CAPACITY_DATA.items():
        booked = Booking.query.filter_by(slot=slot).count()
        remaining = data['max'] - booked
        status = 'Book Now' if remaining > 0 else 'Full'
        if remaining == 0:
            color = 'bg-red-500'
        elif remaining < 100:
            color = 'bg-yellow-500'
        else:
            color = 'bg-green-500'
        slots_with_status[slot] = {
            'remaining': remaining,
            'status': status,
            'color': color
        }
    return slots_with_status

# ------------------ ROUTES ------------------
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password_raw = request.form.get('password')
        if not username or not password_raw:
            flash('Please enter both username and password.', 'error')
            return redirect(url_for('signup'))
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return redirect(url_for('signup'))
        password_hashed = generate_password_hash(password_raw)
        user = User(username=username, password=password_hashed)
        db.session.add(user)
        db.session.commit()
        flash('Account created! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if not username or not password:
            flash('Please enter both username and password.', 'error')
            return redirect(url_for('login'))
        user = User.query.filter_by(username=username).first()
        if not user:
            flash('User not found. Please create an account.', 'error')
            return redirect(url_for('login'))
        if check_password_hash(user.password, password):
            session['user_id'] = user.id
            flash('Logged in successfully!', 'success')
            return redirect(url_for('home'))
        else:
            flash('Incorrect password. Please try again.', 'error')
            return redirect(url_for('login'))
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    session.pop('user_id', None)
    flash('Logged out successfully.', 'success')
    return redirect(url_for('login'))


@app.route('/')
@login_required
def home():
    slots = get_available_slots()
    user = User.query.get(session['user_id'])
    user_bookings = Booking.query.filter_by(user_id=user.id).all()
    return render_template('pilgrim_app.html', slots=slots, bookings=user_bookings)


@app.route('/book', methods=['POST'])
@login_required
def book_slot():
    selected_slot = request.form.get('time_slot')
    category = request.form.get('category')
    user = User.query.get(session['user_id'])
    if not selected_slot or selected_slot not in CAPACITY_DATA:
        flash('Invalid time slot.', 'error')
        return redirect(url_for('home'))
    booked_count = Booking.query.filter_by(slot=selected_slot).count()
    if booked_count >= CAPACITY_DATA[selected_slot]['max']:
        flash(f'Slot {selected_slot} is fully booked.', 'error')
        return redirect(url_for('home'))
    if category == "Elderly / Disabled":
        route_assigned = "Accessible Route (Gate 1 - Priority)" 
    elif category == "Family with Small Children":
        route_assigned = "Family Route (Gate 2 - Stroller Friendly)"
    else:
        route_assigned = "Standard Route (Gate 3)"
    ticket_id = str(uuid.uuid4())[:8].upper()
    booking = Booking(ticket_id=ticket_id, user_id=user.id, slot=selected_slot, category=category, route=route_assigned)
    db.session.add(booking)
    db.session.commit()
    session['last_ticket'] = ticket_id
    return redirect(url_for('confirmation'))


@app.route('/confirmation')
@login_required
def confirmation():
    ticket_id = session.pop('last_ticket', None)
    if ticket_id:
        booking = Booking.query.filter_by(ticket_id=ticket_id).first()
        if booking:
            return render_template('confirmation.html', ticket=booking, ticket_id=ticket_id)
    flash('No recent booking found.', 'error')
    return redirect(url_for('home'))


@app.route('/cancel/<ticket_id>', methods=['POST'])
@login_required
def cancel_booking(ticket_id):
    booking = Booking.query.filter_by(ticket_id=ticket_id, user_id=session['user_id']).first()
    if booking:
        db.session.delete(booking)
        db.session.commit()
        flash('Booking cancelled successfully.', 'success')
    else:
        flash('Booking not found or unauthorized.', 'error')
    return redirect(url_for('home'))


# ------------------ RUN ------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
