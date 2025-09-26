import uuid
from flask import Flask, render_template, request, redirect, url_for, flash, session

# --- Configuration ---
app = Flask(__name__)
# A secret key is required to use sessions and flash messages (for showing alerts)
app.secret_key = 'a_secure_random_key_for_hackathon'

# Hardcoded Capacity Data (Simulates the Temple's system settings)
CAPACITY_DATA = {
    # Key: Time Slot String | Value: Dictionary of max capacity and current bookings
    "08:00-09:00": {"max": 400, "booked": 0},
    "09:00-10:00": {"max": 400, "booked": 0},
    "10:00-11:00": {"max": 300, "booked": 0}, # Lower capacity slot
    "11:00-12:00": {"max": 200, "booked": 0}, # Lowest capacity slot
    "12:00-13:00": {"max": 350, "booked": 0},
    "13:00-14:00": {"max": 350, "booked": 0},
}

# Live Booking Data (Simulates the database record)
BOOKINGS = {}

def get_available_slots():
    """Calculates remaining slots for display on the main page."""
    slots_with_status = {}
    for slot, data in CAPACITY_DATA.items():
        remaining = data['max'] - data['booked']
        status = 'Book Now' if remaining > 0 else 'Full'
        
        # Determine color for visibility on the front end
        if remaining == 0:
            color = 'bg-red-500'
        elif remaining < 100:
            color = 'bg-yellow-500' # Warning for low capacity
        else:
            color = 'bg-green-500'
            
        slots_with_status[slot] = {
            'remaining': remaining,
            'status': status,
            'color': color
        }
    return slots_with_status

@app.route('/')
def home():
    """Displays the main booking page with available slots."""
    slots = get_available_slots()
    return render_template('pilgrim_app.html', slots=slots)

@app.route('/book', methods=['POST'])
def book_slot():
    """Handles the booking submission and capacity check."""
    selected_slot = request.form.get('time_slot')
    pilgrim_name = request.form.get('pilgrim_name', 'Pilgrim')
    category = request.form.get('category')

    if not selected_slot or selected_slot not in CAPACITY_DATA:
        flash('Invalid time slot selected. Please try again.', 'error')
        return redirect(url_for('home'))

    slot_info = CAPACITY_DATA[selected_slot]

    if slot_info['booked'] < slot_info['max']:
        # Process booking
        slot_info['booked'] += 1
        ticket_id = str(uuid.uuid4())[:8].upper()
        
        # Core UX/UI Heavy logic: Assign different routes based on category
        if category == "Elderly / Disabled":
            route_assigned = "Accessible Route (Gate 1 - Priority)" 
        elif category == "Family with Small Children":
            route_assigned = "Family Route (Gate 2 - Stroller Friendly)"
        else:
            route_assigned = "Standard Route (Gate 3)"

        BOOKINGS[ticket_id] = {
            'name': pilgrim_name,
            'slot': selected_slot,
            'category': category,
            'route': route_assigned,
        }

        # Store ticket ID in session for secure display on confirmation page
        session['last_ticket'] = ticket_id 

        return redirect(url_for('confirmation'))
    else:
        flash(f'Sorry, the {selected_slot} slot is fully booked. Please select another time.', 'error')
        return redirect(url_for('home'))

@app.route('/confirmation')
def confirmation():
    """Displays the booking confirmation and ticket details."""
    # Retrieve and clear the ticket ID from the session
    ticket_id = session.pop('last_ticket', None) 
    if ticket_id and ticket_id in BOOKINGS:
        ticket_details = BOOKINGS[ticket_id]
        return render_template('confirmation.html', ticket=ticket_details, ticket_id=ticket_id)
    
    # If no ticket ID is in the session (e.g., page refresh without a new booking)
    flash('No recent booking found. Please make a new booking.', 'error')
    return redirect(url_for('home'))


if __name__ == '__main__':
    # Run the application
    app.run(debug=True, port=5000)