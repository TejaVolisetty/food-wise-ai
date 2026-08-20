<img width="1376" height="768" alt="proj_foodwise_1787215281276" src="https://github.com/user-attachments/assets/11170004-cef4-4239-be45-d543591b9810" />

# 🍽️ FoodWise AI – Food Waste Reduction for Restaurants

An end-to-end deep learning web application that **predicts food waste** before it happens,
helping restaurants and cafeterias save money and reduce environmental impact.

---

## 📁 Project Structure

```
food-waste-ai/
│
├── app.py                  # Flask application (routes, auth, API)
├── requirements.txt        # Python dependencies
├── database.sql            # MySQL schema (run this first)
├── README.md
│
├── model/
│   ├── train_model.py      # Train the neural network
│   ├── waste_model.h5      # Saved model (generated after training)
│   ├── scaler.pkl          # Feature scaler
│   ├── le_food.pkl         # Food type label encoder
│   ├── le_day.pkl          # Day-of-week label encoder
│   └── model_meta.json     # Dropdown options for frontend
│
├── templates/
│   ├── base.html           # Base layout (flash messages, nav)
│   ├── index.html          # Homepage (fullscreen video)
│   ├── login.html          # Login page
│   ├── register.html       # Register page
│   ├── dashboard.html      # Dashboard with Chart.js charts
│   └── predict.html        # AI prediction form
│
├── static/
│   ├── css/style.css       # All styles (glassmorphism dark theme)
│   ├── js/main.js          # Global JS helpers
│   └── video/bg.mp4        # ← ADD YOUR OWN background video here
```

---

## 🚀 Setup Guide (Step by Step)

### 1. Prerequisites
- Python 3.10+
- MySQL 8.0+
- pip

### 2. Clone / download the project
```bash
cd food-waste-ai
```

### 3. Create a virtual environment
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. Set up the database
```bash
mysql -u root -p < database.sql
```

### 6. Add a background video
Download any free restaurant/food video from **Pexels.com** or **Pixabay.com**
and save it as:
```
static/video/bg.mp4
```
> ⚠️ Without this file the homepage still works — the video just won't play.
> The page looks great with any dark food/cooking video.

### 7. Configure database credentials
Edit `app.py` lines 27–31 (or set environment variables):
```python
app.config['MYSQL_HOST']     = 'localhost'
app.config['MYSQL_USER']     = 'root'
app.config['MYSQL_PASSWORD'] = 'yourpassword'    # ← change this
app.config['MYSQL_DB']       = 'food_waste_db'
```

### 8. Train the AI model
```bash
cd model
python train_model.py
cd ..
```
This generates `model/waste_model.h5` and supporting files.
**The app works without this** using a formula fallback, but the ML model
will give better predictions.

### 9. Run the app!
```bash
python app.py
```
Open: **http://localhost:5000**

---

## 🧠 How the AI Model Works

The neural network is a **feed-forward regression network** built with TensorFlow/Keras:

```
Input (4 features)
  ↓
Dense(64, ReLU) + Dropout(0.2)
  ↓
Dense(32, ReLU) + Dropout(0.1)
  ↓
Dense(16, ReLU)
  ↓
Dense(1) → predicted waste in kg
```

**Input features:**
| Feature | Type | Description |
|---------|------|-------------|
| `number_of_customers` | int | Expected diners |
| `food_type` | categorical | Pizza, Salad, Soup, etc. |
| `day_of_week` | categorical | Monday–Sunday |
| `previous_waste_amount` | float | Yesterday's waste (kg) |

**Training:** 2000 synthetic samples, 80 epochs, EarlyStopping, Adam optimizer.

---

## 🔧 Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | HTML5, CSS3, JavaScript, Chart.js |
| Backend | Python, Flask |
| Database | MySQL |
| AI/ML | TensorFlow 2, Keras, scikit-learn |
| Auth | Werkzeug password hashing, Flask sessions |
| Icons | Font Awesome 6 |

---

## 🌱 Environment Variables (optional, for production)

```bash
export SECRET_KEY="your-secret-key-here"
export MYSQL_HOST="localhost"
export MYSQL_USER="root"
export MYSQL_PASSWORD="yourpassword"
export MYSQL_DB="food_waste_db"
```
