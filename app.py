"""
app.py – Main Flask application for Food Waste AI
Run with:  python app.py
"""

import os
import io
import csv
import json
import numpy as np
from datetime import datetime

from flask import (Flask, render_template, request, redirect,
                   url_for, session, jsonify, flash)
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash

# ── Try to load the AI model (won't crash if not trained yet) ──
try:
    import tensorflow as tf
    import joblib
    MODEL  = tf.keras.models.load_model('model/waste_model.keras')
    SCALER = joblib.load('model/scaler.pkl')
    LE_FOOD = joblib.load('model/le_food.pkl')
    LE_DAY  = joblib.load('model/le_day.pkl')
    with open('model/model_meta.json') as f:
        MODEL_META = json.load(f)
    MODEL_LOADED = True
    print("✅ AI model loaded successfully")
except Exception as e:
    MODEL_LOADED = False
    MODEL_META = {
        'food_types': ['Burger', 'Dessert', 'Pasta', 'Pizza', 'Rice', 'Salad', 'Sandwich', 'Soup'],
        'days':       ['Friday', 'Monday', 'Saturday', 'Sunday', 'Thursday', 'Tuesday', 'Wednesday']
    }
    print(f"⚠️  Model not loaded ({e}). Run model/train_model.py first.")


# ── Flask app setup ─────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-me-in-production-please')

# ── MySQL configuration ─────────────────────────────────────────
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'root'
app.config['MYSQL_DB'] = 'food_waste_db'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# Make datetime available in all templates (used in dashboard greeting)
@app.context_processor
def inject_now():
    return {'now': datetime.now}


# ── Helper: require login ───────────────────────────────────────
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


# ── Helper: safe datetime serialization ────────────────────────
def serialize_row(row):
    """Convert a DB row dict's datetime/date fields to strings."""
    result = {}
    for k, v in row.items():
        if hasattr(v, 'isoformat'):
            result[k] = v.isoformat()
        else:
            result[k] = v
    return result


# ════════════════════════════════════════════════════════════════
# ROUTES
# ════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    """Homepage with background video."""
    return render_template('index.html')


# ── Auth ────────────────────────────────────────────────────────

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email    = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if not username or not email or not password:
            flash('All fields are required.', 'danger')
            return render_template('register.html')

        pw_hash = generate_password_hash(password)

        try:
            cur = mysql.connection.cursor()
            cur.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                (username, email, pw_hash)
            )
            mysql.connection.commit()
            cur.close()
            flash('Account created! Please log in.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            flash('Username or email already exists.', 'danger')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cur.fetchone()
        cur.close()

        if user and check_password_hash(user['password_hash'], password):
            session['user_id']  = user['id']
            session['username'] = user['username']
            flash(f"Welcome back, {user['username']}!", 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


# ── Dashboard ───────────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    cur = mysql.connection.cursor()

    # Recent predictions (last 10)
    cur.execute(
        "SELECT * FROM predictions WHERE user_id=%s ORDER BY created_at DESC LIMIT 10",
        (session['user_id'],)
    )
    predictions = cur.fetchall()

    # Weekly waste totals for chart (last 7 days aggregated by day)
    cur.execute(
        """SELECT day_of_week, ROUND(AVG(predicted_waste),2) as avg_waste
           FROM predictions WHERE user_id=%s
           GROUP BY day_of_week ORDER BY FIELD(day_of_week,
           'Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')""",
        (session['user_id'],)
    )
    chart_data = cur.fetchall()

    # Food type breakdown
    cur.execute(
        "SELECT food_type, ROUND(SUM(predicted_waste),2) as total FROM predictions WHERE user_id=%s GROUP BY food_type",
        (session['user_id'],)
    )
    food_chart = cur.fetchall()

    cur.close()

    # Safe JSON serialization
    chart_data_safe = [serialize_row(r) for r in chart_data]
    food_chart_safe = [serialize_row(r) for r in food_chart]
    predictions_safe = [serialize_row(r) for r in predictions]

    return render_template('dashboard.html',
                           predictions=predictions,
                           chart_data=json.dumps(chart_data_safe),
                           food_chart=json.dumps(food_chart_safe),
                           username=session.get('username', 'User'))


# ── About Page ──────────────────────────────────────────────────

@app.route('/about')
def about():
    """About page with project info, author details, and model explanation."""
    return render_template('about.html',
                           model_loaded=MODEL_LOADED,
                           username=session.get('username'))


# ── Prediction Page & API ───────────────────────────────────────

@app.route('/predict', methods=['GET', 'POST'])
@login_required
def predict_page():
    """Render the prediction form with history."""
    cur = mysql.connection.cursor()
    cur.execute(
        "SELECT * FROM predictions WHERE user_id=%s ORDER BY created_at DESC LIMIT 5",
        (session['user_id'],)
    )
    history = cur.fetchall()
    cur.close()

    return render_template('predict.html',
                           food_types=MODEL_META['food_types'],
                           days=MODEL_META['days'],
                           username=session.get('username', 'User'),
                           history=history)


@app.route('/api/predict', methods=['POST'])
@login_required
def api_predict():
    """
    API endpoint: receives JSON, runs model, saves result, returns prediction.
    Also accepts optional live-monitor fields: cooked_food_quantity, orders_taken.
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No JSON data received'}), 400

    try:
        customers   = int(data['number_of_customers'])
        food_type   = str(data['food_type'])
        day_of_week = str(data['day_of_week'])
        prev_waste  = float(data['previous_waste_amount'])
    except (KeyError, ValueError, TypeError) as e:
        return jsonify({'error': f'Invalid input: {e}'}), 400

    # Optional live-monitor fields
    cooked_qty   = float(data.get('cooked_food_quantity', 0) or 0)
    orders_taken = int(data.get('orders_taken', 0) or 0)

    # Validate ranges
    if customers <= 0:
        return jsonify({'error': 'Number of customers must be > 0'}), 400
    if prev_waste < 0:
        prev_waste = 0.0

    # ── AI prediction ──────────────────────────────────────────
    if MODEL_LOADED:
        try:
            food_enc = LE_FOOD.transform([food_type])[0]
            day_enc  = LE_DAY.transform([day_of_week])[0]
            X = np.array([[customers, food_enc, day_enc, prev_waste]])
            X_scaled = SCALER.transform(X)
            prediction = float(MODEL.predict(X_scaled, verbose=0)[0][0])
            prediction = max(0, round(prediction, 2))
        except Exception as e:
            # Fallback if model inference fails
            prediction = _formula_predict(customers, food_type, day_of_week, prev_waste)
    else:
        # Fallback formula when model isn't trained yet
        prediction = _formula_predict(customers, food_type, day_of_week, prev_waste)

    # ── Save to database ────────────────────────────────────────
    try:
        cur = mysql.connection.cursor()
        cur.execute(
            """INSERT INTO predictions
               (user_id, number_of_customers, food_type, day_of_week, previous_waste_amount, predicted_waste)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (session['user_id'], customers, food_type, day_of_week, prev_waste, prediction)
        )
        mysql.connection.commit()
        cur.close()
    except Exception as db_err:
        print(f"DB save error: {db_err}")

    # ── Live monitor calculation ────────────────────────────────
    LOW_THRESHOLD = 5.0
    remaining_food = None
    monitor_status = None
    if cooked_qty > 0:
        # Each order consumes average portion = cooked_qty / max(customers, 1)
        portion_per_order = cooked_qty / max(customers, 1)
        food_consumed_by_orders = round(orders_taken * portion_per_order, 2)
        remaining_food = round(max(0, cooked_qty - prediction - food_consumed_by_orders), 2)
        monitor_status = 'LOW' if remaining_food < LOW_THRESHOLD else 'OK'

    response = {
        'predicted_waste': prediction,
        'unit': 'kg',
        'model_active': MODEL_LOADED,
        'message': f'Expected waste: {prediction} kg'
    }
    if remaining_food is not None:
        response['remaining_food'] = remaining_food
        response['status'] = monitor_status
        response['food_consumed_by_orders'] = food_consumed_by_orders

    return jsonify(response)


def _formula_predict(customers, food_type, day_of_week, prev_waste):
    """Fallback formula-based prediction when the neural network is unavailable."""
    day_factor  = 1.3 if day_of_week in ['Saturday', 'Sunday'] else 1.0
    food_factor = {
        'Salad': 1.4, 'Soup': 1.3, 'Dessert': 1.2, 'Pizza': 0.9,
        'Burger': 0.8, 'Pasta': 1.0, 'Rice': 1.1, 'Sandwich': 0.9
    }
    result = customers * 0.08 * day_factor * food_factor.get(food_type, 1.0) + prev_waste * 0.15
    return round(max(0, result), 2)


# ── Prediction History API ──────────────────────────────────────

@app.route('/api/history')
@login_required
def api_history():
    """Return the last 20 prediction records for the logged-in user."""
    cur = mysql.connection.cursor()
    cur.execute(
        "SELECT * FROM predictions WHERE user_id=%s ORDER BY created_at DESC LIMIT 20",
        (session['user_id'],)
    )
    rows = cur.fetchall()
    cur.close()
    return jsonify([serialize_row(r) for r in rows])


# ── CSV Upload API ──────────────────────────────────────────────

# Maps canonical field names to all accepted column header aliases (lowercase).
# Users may write 'number_of_customers' or 'customers' — both work.
CSV_COLUMN_ALIASES = {
    'customers':      ['customers', 'number_of_customers', 'num_customers', 'customer_count'],
    'food_type':      ['food_type', 'food', 'menu_item', 'item'],
    'day_of_week':    ['day_of_week', 'day', 'weekday'],
    'previous_waste': ['previous_waste', 'previous_waste_amount', 'prev_waste',
                       'last_waste', 'waste_amount', 'previous_day_waste'],
}


def _resolve_csv_columns(fieldnames_normalized):
    """
    Given a list of normalized (lowercase, stripped) CSV header names,
    return a dict mapping canonical_name -> matched_header, and a set of
    canonical names that could NOT be resolved.

    Example:
        fieldnames = ['number_of_customers', 'food_type', 'day_of_week', 'previous_waste_amount']
        → resolved = {'customers': 'number_of_customers', 'food_type': 'food_type', ...}
        → missing  = set()
    """
    fields_set = set(fieldnames_normalized)
    resolved   = {}
    missing    = []

    for canonical, aliases in CSV_COLUMN_ALIASES.items():
        matched = next((a for a in aliases if a in fields_set), None)
        if matched:
            resolved[canonical] = matched
        else:
            missing.append(canonical)

    return resolved, missing


@app.route('/api/upload_csv', methods=['POST'])
@login_required
def upload_csv():
    """
    Upload a CSV file containing prediction inputs.
    Accepted column names (case-insensitive):
      customers / number_of_customers / num_customers
      food_type / food / menu_item
      day_of_week / day / weekday
      previous_waste / previous_waste_amount / prev_waste / last_waste
    Returns JSON with per-row results.
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    f = request.files['file']
    if not f.filename or not f.filename.lower().endswith('.csv'):
        return jsonify({'error': 'Please upload a valid .csv file'}), 400

    try:
        content = f.read().decode('utf-8-sig')   # handles Excel BOM
        reader  = csv.DictReader(io.StringIO(content))

        # Force DictReader to parse the header row
        if reader.fieldnames is None:
            return jsonify({'error': 'CSV file is empty or has no headers'}), 400

        fieldnames_normalized = [h.strip().lower() for h in reader.fieldnames]

        # Resolve aliases → find which actual header maps to each canonical name
        col_map, missing = _resolve_csv_columns(fieldnames_normalized)

        if missing:
            accepted = {c: CSV_COLUMN_ALIASES[c] for c in missing}
            return jsonify({
                'error': f'Missing required columns: {", ".join(missing)}',
                'hint':  f'Accepted names are: {accepted}',
                'your_headers': fieldnames_normalized,
            }), 400

        results = []
        errors  = []
        saved   = 0

        cur = mysql.connection.cursor()

        for i, raw_row in enumerate(reader, start=2):
            # Normalize every key in the row
            row = {k.strip().lower(): (v.strip() if v else '') for k, v in raw_row.items()}

            try:
                # Use the resolved alias header to read from the row
                customers   = int(row[col_map['customers']])
                food_type   = str(row[col_map['food_type']])
                day_of_week = str(row[col_map['day_of_week']])
                prev_waste  = float(row[col_map['previous_waste']] or 0)
            except (KeyError, ValueError, TypeError) as e:
                errors.append({'row': i, 'error': str(e)})
                continue

            if customers <= 0:
                errors.append({'row': i, 'error': 'customers must be > 0'})
                continue

            prev_waste = max(0.0, prev_waste)

            # Predict
            if MODEL_LOADED:
                try:
                    food_enc = LE_FOOD.transform([food_type])[0]
                    day_enc  = LE_DAY.transform([day_of_week])[0]
                    X        = np.array([[customers, food_enc, day_enc, prev_waste]])
                    X_scaled = SCALER.transform(X)
                    prediction = float(MODEL.predict(X_scaled, verbose=0)[0][0])
                    prediction = max(0, round(prediction, 2))
                except Exception:
                    prediction = _formula_predict(customers, food_type, day_of_week, prev_waste)
            else:
                prediction = _formula_predict(customers, food_type, day_of_week, prev_waste)

            # Save to DB
            cur.execute(
                """INSERT INTO predictions
                   (user_id, number_of_customers, food_type, day_of_week, previous_waste_amount, predicted_waste)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (session['user_id'], customers, food_type, day_of_week, prev_waste, prediction)
            )
            saved += 1

            results.append({
                'row':            i,
                'customers':      customers,
                'food_type':      food_type,
                'day_of_week':    day_of_week,
                'previous_waste': prev_waste,
                'predicted_waste': prediction,
            })

        mysql.connection.commit()
        cur.close()

        # Return first row data for auto-fill
        first = results[0] if results else None

        return jsonify({
            'success': True,
            'saved': saved,
            'errors': errors,
            'results': results,
            'first_row': first,
            'message': f'Successfully processed {saved} row(s). {len(errors)} error(s).'
        })

    except Exception as e:
        return jsonify({'error': f'Failed to parse CSV: {str(e)}'}), 500


# ── Food Entry (manual log) ─────────────────────────────────────

@app.route('/api/food_entry', methods=['POST'])
@login_required
def add_food_entry():
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data'}), 400
    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO food_entries (user_id, food_name, quantity_prepared, quantity_wasted, date) VALUES (%s,%s,%s,%s,%s)",
            (session['user_id'], data['food_name'], data['quantity_prepared'], data['quantity_wasted'], data['date'])
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── Stats API for chart refresh ─────────────────────────────────

@app.route('/api/stats')
@login_required
def api_stats():
    cur = mysql.connection.cursor()
    cur.execute(
        "SELECT * FROM predictions WHERE user_id=%s ORDER BY created_at DESC LIMIT 20",
        (session['user_id'],)
    )
    rows = cur.fetchall()
    cur.close()
    return jsonify([serialize_row(r) for r in rows])


# ── Cumulative Order Counter API ────────────────────────────────

@app.route('/api/add_order', methods=['POST'])
@login_required
def add_order():
    """
    Cumulative Order Tracking endpoint.
    Accepts: new_order_qty (int)
    Maintains a running total in the Flask session.
    Returns: total_orders, new_additions
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data received'}), 400

    try:
        new_qty = int(data.get('new_order_qty', 0) or 0)
    except (ValueError, TypeError):
        return jsonify({'error': 'new_order_qty must be an integer'}), 400

    if new_qty <= 0:
        return jsonify({'error': 'new_order_qty must be > 0'}), 400

    # Cumulate in session (resets when browser session ends)
    session['total_orders'] = session.get('total_orders', 0) + new_qty

    return jsonify({
        'total_orders':   session['total_orders'],
        'new_additions':  new_qty,
        'message': f'+{new_qty} orders added (total: {session["total_orders"]})'
    })


@app.route('/api/reset_orders', methods=['POST'])
@login_required
def reset_orders():
    """Reset the cumulative order counter to zero."""
    session['total_orders'] = 0
    return jsonify({'total_orders': 0, 'message': 'Order counter reset.'})


@app.route('/api/get_orders', methods=['GET'])
@login_required
def get_orders():
    """Get the current cumulative order total."""
    return jsonify({'total_orders': session.get('total_orders', 0)})


# ── Live Monitor API ─────────────────────────────────────────────

@app.route('/api/live_monitor', methods=['POST'])
@login_required
def live_monitor():
    """
    Smart Kitchen Monitoring endpoint.
    Accepts: number_of_people, food_type, time_of_day,
             cooked_food_quantity, orders_taken (or reads from session total)
    Returns: predicted_waste, remaining_food, status (OK / LOW)
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data received'}), 400

    try:
        number_of_people     = int(data.get('number_of_people', 0) or 0)
        food_type            = str(data.get('food_type', 'Pizza'))
        time_of_day          = str(data.get('time_of_day', 'Lunch'))
        cooked_food_quantity = float(data.get('cooked_food_quantity', 0) or 0)
        # Prefer explicitly-passed total_orders (from cumulative counter),
        # fall back to orders_taken for backward compat
        total_orders = int(
            data.get('total_orders',
                     data.get('orders_taken', session.get('total_orders', 0))) or 0
        )
    except (ValueError, TypeError) as e:
        return jsonify({'error': f'Invalid input: {e}'}), 400

    if number_of_people <= 0:
        return jsonify({'error': 'number_of_people must be > 0'}), 400
    if cooked_food_quantity <= 0:
        return jsonify({'error': 'cooked_food_quantity must be > 0'}), 400

    # Map time_of_day → approximate day pattern for existing model
    time_day_map = {
        'Breakfast': 'Monday', 'Lunch': 'Wednesday', 'Dinner': 'Friday',
        'Weekend Brunch': 'Saturday', 'Late Night': 'Sunday'
    }
    mapped_day = time_day_map.get(time_of_day, 'Wednesday')

    # ── AI prediction ─────────────────────────────────────────
    if MODEL_LOADED:
        try:
            food_enc = LE_FOOD.transform([food_type])[0]
            day_enc  = LE_DAY.transform([mapped_day])[0]
            X        = np.array([[number_of_people, food_enc, day_enc, 0]])
            X_scaled = SCALER.transform(X)
            predicted_waste = float(MODEL.predict(X_scaled, verbose=0)[0][0])
            predicted_waste = max(0, round(predicted_waste, 2))
        except Exception:
            predicted_waste = _formula_predict(number_of_people, food_type, mapped_day, 0)
    else:
        predicted_waste = _formula_predict(number_of_people, food_type, mapped_day, 0)

    # ── Smart food availability logic ─────────────────────────
    LOW_THRESHOLD           = 5.0
    portion_per_order       = cooked_food_quantity / max(number_of_people, 1)
    food_consumed_by_orders = round(total_orders * portion_per_order, 2)
    remaining_food          = round(max(0, cooked_food_quantity - predicted_waste - food_consumed_by_orders), 2)
    status                  = 'LOW' if remaining_food < LOW_THRESHOLD else 'OK'

    return jsonify({
        'predicted_waste':         predicted_waste,
        'remaining_food':          remaining_food,
        'food_consumed_by_orders': food_consumed_by_orders,
        'total_orders':            total_orders,
        'status':                  status,
        'model_active':            MODEL_LOADED,
        'threshold':               LOW_THRESHOLD,
        'unit':                    'kg'
    })


# ════════════════════════════════════════════════════════════════
# CONSUMPTION TRACKING
# ════════════════════════════════════════════════════════════════

def _ensure_consumption_table():
    """Create consumption_logs table if it doesn't exist yet."""
    try:
        cur = mysql.connection.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS consumption_logs (
                id                  INT AUTO_INCREMENT PRIMARY KEY,
                user_id             INT NOT NULL,
                food_name           VARCHAR(120) NOT NULL,
                people_served       INT NOT NULL,
                consumption_percent FLOAT NOT NULL,
                remaining_percent   FLOAT NOT NULL,
                time_of_day         VARCHAR(50)  NOT NULL,
                demand_level        VARCHAR(80)  NOT NULL,
                created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                INDEX idx_cl_user_id (user_id),
                INDEX idx_cl_created_at (created_at)
            )
        """)
        mysql.connection.commit()
        cur.close()
    except Exception as e:
        print(f"⚠️  Could not create consumption_logs: {e}")


@app.route('/consumption')
@login_required
def consumption_page():
    """Render the Consumption Tracking dashboard."""
    _ensure_consumption_table()
    cur = mysql.connection.cursor()
    cur.execute(
        "SELECT * FROM consumption_logs WHERE user_id=%s ORDER BY created_at DESC LIMIT 50",
        (session['user_id'],)
    )
    history = cur.fetchall()
    cur.close()

    history_safe = [serialize_row(r) for r in history]

    import json as _json
    return render_template(
        'consumption.html',
        history=history,
        history_json=_json.dumps(history_safe),
        username=session.get('username', 'User')
    )


def _classify_demand(percent):
    if percent >= 85:
        return 'High Demand \U0001f525'
    elif percent >= 60:
        return 'Normal Consumption'
    else:
        return 'Low Consumption \u26a0\ufe0f Possible Waste'


@app.route('/api/consumption', methods=['POST'])
@login_required
def api_consumption():
    """
    Save a consumption log entry and return demand analysis.
    Expects JSON: food_name, people_served, consumption_percent, time_of_day
    """
    _ensure_consumption_table()
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No JSON data received'}), 400

    try:
        food_name           = str(data['food_name']).strip()
        people_served       = int(data['people_served'])
        consumption_percent = float(data['consumption_percent'])
        time_of_day         = str(data.get('time_of_day', 'Lunch'))
    except (KeyError, ValueError, TypeError) as e:
        return jsonify({'error': f'Invalid input: {e}'}), 400

    if not food_name:
        return jsonify({'error': 'food_name is required'}), 400
    if people_served <= 0:
        return jsonify({'error': 'people_served must be > 0'}), 400
    if not (0 <= consumption_percent <= 100):
        return jsonify({'error': 'consumption_percent must be 0–100'}), 400

    remaining_percent = round(100 - consumption_percent, 2)
    consumption_percent = round(consumption_percent, 2)
    demand_level      = _classify_demand(consumption_percent)

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            """INSERT INTO consumption_logs
               (user_id, food_name, people_served, consumption_percent,
                remaining_percent, time_of_day, demand_level)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (session['user_id'], food_name, people_served, consumption_percent,
             remaining_percent, time_of_day, demand_level)
        )
        mysql.connection.commit()
        new_id = cur.lastrowid
        cur.close()
    except Exception as db_err:
        print(f"DB save error (consumption): {db_err}")
        return jsonify({'error': f'Database error: {db_err}'}), 500

    return jsonify({
        'id':                 new_id,
        'food_name':          food_name,
        'people_served':      people_served,
        'consumption_percent': consumption_percent,
        'remaining_percent':  remaining_percent,
        'time_of_day':        time_of_day,
        'demand_level':       demand_level,
        'message':            demand_level
    })


@app.route('/api/consumption/history')
@login_required
def api_consumption_history():
    """Return all consumption logs for the logged-in user (newest first)."""
    _ensure_consumption_table()
    cur = mysql.connection.cursor()
    cur.execute(
        "SELECT * FROM consumption_logs WHERE user_id=%s ORDER BY created_at DESC LIMIT 100",
        (session['user_id'],)
    )
    rows = cur.fetchall()
    cur.close()
    return jsonify([serialize_row(r) for r in rows])


# ════════════════════════════════════════════════════════════════
if __name__ == '__main__':
    app.run(debug=True, host='127.0.1.1', port=5000)

