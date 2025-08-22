import cv2
import numpy as np
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from collections import Counter
from PIL import Image
import requests
from io import BytesIO
import os
from datetime import datetime
import sqlite3
import json
import pandas as pd
from scipy.spatial import KDTree
import time
import logging
from flask import Flask, request, jsonify
from flask_cors import CORS
from fashion_analysis import predict_pattern_style, validate_pattern_style_predictions

# Logging setup
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# ====================== WEBCOLORS ======================
try:
    from webcolors import hex_to_rgb
    CSS3_HEX_TO_NAMES = {
        '#000000': 'black', '#ffffff': 'white', '#ff0000': 'red', '#00ff00': 'lime',
        '#0000ff': 'blue', '#ffff00': 'yellow', '#ff00ff': 'fuchsia', '#00ffff': 'cyan',
        '#800000': 'maroon', '#808000': 'olive', '#008000': 'green', '#800080': 'purple',
        '#008080': 'teal', '#c0c0c0': 'silver', '#808080': 'gray', '#ffa500': 'orange'
    }
except ImportError:
    logging.info("Installing webcolors...")
    os.system('pip install --upgrade webcolors')
    from webcolors import hex_to_rgb

# ====================== DB FUNCTIONS ======================
def initialize_database(db_name="fashion_analysis.db"):
    try:
        db_dir = os.path.dirname(db_name)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir)
        conn = sqlite3.connect(db_name, check_same_thread=False)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS analysis_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                image_url TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                colors_json TEXT NOT NULL,
                pattern_json TEXT NOT NULL,
                style_json TEXT NOT NULL,
                color_validation_json TEXT NOT NULL,
                pattern_style_validation_json TEXT NOT NULL
            )''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cluster_analysis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cluster_name TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                popular_colors_json TEXT NOT NULL,
                popular_patterns_json TEXT NOT NULL,
                popular_styles_json TEXT NOT NULL,
                image_urls_json TEXT NOT NULL
            )''')
        conn.commit()
        return conn
    except Exception as e:
        logging.error(f"DB init failed: {e}")
        return None

def store_analysis_report(conn, report):
    if not conn: return
    try:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO analysis_results (
                image_url, timestamp, colors_json, pattern_json, style_json,
                color_validation_json, pattern_style_validation_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)''',
            (
                report['image_url'],
                report['timestamp'],
                json.dumps(report['colors']),
                json.dumps(report['predictions']['pattern']),
                json.dumps(report['predictions']['style']),
                json.dumps(report['validation']['colors']),
                json.dumps(report['validation']['pattern_style'])
            ))
        conn.commit()
    except Exception as e:
        logging.error(f"Failed to store report: {e}")

def store_cluster_analysis(conn, cluster_report):
    if not conn: return
    try:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO cluster_analysis (
                cluster_name, timestamp, popular_colors_json,
                popular_patterns_json, popular_styles_json, image_urls_json
            ) VALUES (?, ?, ?, ?, ?, ?)''',
            (
                cluster_report['cluster_name'],
                cluster_report['timestamp'],
                json.dumps(cluster_report['popular_colors']),
                json.dumps(cluster_report['popular_patterns']),
                json.dumps(cluster_report['popular_styles']),
                json.dumps(cluster_report['image_urls'])
            ))
        conn.commit()
    except Exception as e:
        logging.error(f"Failed to store cluster: {e}")

# ====================== COLOR NAMING ======================
def get_color_name(hex_color):
    rgb_color = hex_to_rgb(hex_color)
    hex_codes = list(CSS3_HEX_TO_NAMES.keys())
    rgb_values = [hex_to_rgb(code) for code in hex_codes]
    color_names = [CSS3_HEX_TO_NAMES[code] for code in hex_codes]
    tree = KDTree(rgb_values)
    _, idx = tree.query(rgb_color)
    return color_names[idx]

# ====================== VALIDATION ======================
def validate_color_clustering(img_array, dominant_colors, k=5):
    result = {'status': 'PASS', 'metrics': {}, 'warnings': []}
    try:
        max_size = 200
        h, w = img_array.shape[:2]
        if h > max_size or w > max_size:
            scale = max_size / max(h, w)
            img_array = cv2.resize(img_array, (int(w * scale), int(h * scale)))
        img_rgb = cv2.cvtColor(img_array, cv2.COLOR_BGR2RGB)
        pixels = img_rgb.reshape(-1, 3)
        if len(pixels) < k:
            result['status'] = 'FAIL'
            result['error'] = "Too few pixels"
            return result
        kmeans = KMeans(n_clusters=k, n_init=3, random_state=42)
        kmeans.fit(pixels[:500])
        silhouette = silhouette_score(pixels[:500], kmeans.labels_)
        result['metrics']['silhouette'] = silhouette
    except Exception as e:
        result['status'] = 'FAIL'
        result['error'] = str(e)
    return result

# ====================== SEGMENTATION (DUMMY) ======================
def segment_clothing(img_array):
    mask = np.ones(img_array.shape[:2], dtype=bool)
    return mask

# ====================== COLOR EXTRACTION ======================
def extract_dominant_colors(img_array, k=5):
    try:
        max_size = 200
        h, w = img_array.shape[:2]
        if h > max_size or w > max_size:
            scale = max_size / max(h, w)
            img_array = cv2.resize(img_array, (int(w * scale), int(h * scale)))
        img_rgb = cv2.cvtColor(img_array, cv2.COLOR_BGR2RGB)
        mask = segment_clothing(img_array)  # ✅ USE MASK
        pixels = img_rgb[mask]
        if len(pixels) < k: return []
        kmeans = KMeans(n_clusters=k, n_init=3, random_state=42).fit(pixels)
        counts = Counter(kmeans.labels_)
        centers = kmeans.cluster_centers_
        total = sum(counts.values())
        colors = []
        for i in counts:
            color = np.clip(centers[i], 0, 255).astype(int)
            hex_code = '#%02x%02x%02x' % tuple(color)
            colors.append({'color': color.tolist(), 'percentage': counts[i]/total, 'hex': hex_code})
        return sorted(colors, key=lambda x: -x['percentage'])
    except Exception as e:
        logging.error(f"Color extract failed: {e}")
        return []

# ====================== ANALYSIS ======================
def load_image_from_url(url, retries=3, timeout=10):
    for attempt in range(retries):
        try:
            response = requests.get(url, stream=True, timeout=timeout)
            response.raise_for_status()
            img = Image.open(BytesIO(response.content))
            return np.array(img)
        except Exception as e:
            logging.warning(f"Retry {attempt+1} for {url} failed: {e}")
            time.sleep(2)
    return None

def analyze_fashion_image(image_url, conn):
    img_array = load_image_from_url(image_url)
    if img_array is None: return None
    colors = extract_dominant_colors(img_array)
    validation = validate_color_clustering(img_array, colors)
    predictions = predict_pattern_style(img_array)
    ps_validation = validate_pattern_style_predictions(predictions)
    report = {
        'image_url': image_url,
        'timestamp': datetime.now().isoformat(),
        'colors': colors,
        'predictions': predictions,
        'validation': {'colors': validation, 'pattern_style': ps_validation}
    }
    store_analysis_report(conn, report)
    return report

# ====================== CLUSTER ======================
def analyze_cluster(urls, cluster_name, conn):
    cluster = {'cluster_name': cluster_name, 'timestamp': datetime.now().isoformat(),
               'image_urls': urls, 'popular_colors': [], 'popular_patterns': [],
               'popular_styles': [], 'individual_reports': []}
    for url in urls:
        report = analyze_fashion_image(url, conn)
        if report: cluster['individual_reports'].append(report)
    store_cluster_analysis(conn, cluster)
    return cluster

# ====================== API ======================
app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "http://localhost:5173"}})
conn = initialize_database()

@app.route('/')
def home():
    return jsonify({'message': 'Welcome!'})

@app.route('/api/analyze-image', methods=['POST'])
def analyze_image_api():
    data = request.get_json()
    image_url = data.get('image_url')
    report = analyze_fashion_image(image_url, conn)
    return jsonify(report) if report else ('', 500)

@app.route('/api/analyze-cluster', methods=['POST'])
def analyze_cluster_api():
    data = request.get_json()
    cluster_name = data.get('cluster_name')
    urls = data.get('image_urls', [])
    report = analyze_cluster(urls, cluster_name, conn)
    return jsonify(report)

if __name__ == "__main__":
    app.run(debug=True, port=5000, host='0.0.0.0')
