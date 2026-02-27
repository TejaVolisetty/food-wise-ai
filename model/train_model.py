"""
Food Waste Prediction Model - Training Script
"""
import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
import joblib, os, json

np.random.seed(42)
tf.random.set_seed(42)

def generate_data(n=2000):
    food_types = ['Pizza','Salad','Soup','Pasta','Burger','Rice','Sandwich','Dessert']
    days = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
    food_factor = {'Salad':1.4,'Soup':1.3,'Dessert':1.2,'Pizza':0.9,'Burger':0.8,'Pasta':1.0,'Rice':1.1,'Sandwich':0.9}
    data = []
    for _ in range(n):
        customers = np.random.randint(20, 300)
        food_type = np.random.choice(food_types)
        day = np.random.choice(days)
        prev_waste = np.random.uniform(1, 50)
        base_waste = customers * 0.08
        day_factor = 1.3 if day in ['Saturday','Sunday'] else 1.0
        waste = base_waste * day_factor * food_factor[food_type] + prev_waste * 0.15 + np.random.normal(0,2)
        data.append({'number_of_customers':customers,'food_type':food_type,'day_of_week':day,'previous_waste_amount':prev_waste,'waste_amount':max(0,round(waste,2))})
    return pd.DataFrame(data)

def preprocess(df):
    le_food, le_day = LabelEncoder(), LabelEncoder()
    df['food_type_enc'] = le_food.fit_transform(df['food_type'])
    df['day_of_week_enc'] = le_day.fit_transform(df['day_of_week'])
    X = df[['number_of_customers','food_type_enc','day_of_week_enc','previous_waste_amount']].values
    y = df['waste_amount'].values
    scaler = StandardScaler()
    return scaler.fit_transform(X), y, scaler, le_food, le_day

def build_model(dim):
    m = keras.Sequential([
        keras.layers.Dense(64, activation='relu', input_shape=(dim,)),
        keras.layers.Dropout(0.2),
        keras.layers.Dense(32, activation='relu'),
        keras.layers.Dropout(0.1),
        keras.layers.Dense(16, activation='relu'),
        keras.layers.Dense(1)
    ])
    m.compile(optimizer='adam', loss='mse', metrics=['mae'])
    return m

if __name__ == '__main__':
    print("Generating data...")
    df = generate_data(2000)
    X, y, scaler, le_food, le_day = preprocess(df)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    model = build_model(X_train.shape[1])
    model.fit(X_train, y_train, validation_split=0.15, epochs=80, batch_size=32,
              callbacks=[keras.callbacks.EarlyStopping(patience=10, restore_best_weights=True)], verbose=1)
    loss, mae = model.evaluate(X_test, y_test, verbose=0)
    print(f"Test MAE: {mae:.2f}")
    os.makedirs('model', exist_ok=True)
    model.save('model/waste_model.keras')
    joblib.dump(scaler, 'model/scaler.pkl')
    joblib.dump(le_food, 'model/le_food.pkl')
    joblib.dump(le_day,  'model/le_day.pkl')
    json.dump({'food_types':le_food.classes_.tolist(),'days':le_day.classes_.tolist()}, open('model/model_meta.json','w'), indent=2)
    print("Model saved!")
