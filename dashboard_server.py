from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
import threading
import logging
from pyngrok import ngrok
import os

# Desactivar logs de Flask para no ensuciar la consola del bot
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

# Usar el directorio de trabajo actual para evitar problemas de resolución
BASE_DIR = os.getcwd()
DASHBOARD_DIR = os.path.join(BASE_DIR, "dashboard")

app = Flask(__name__)
CORS(app)

# Almacén de datos global para el dashboard
dashboard_data = {
    "status": "Iniciando...",
    "macro_impact": "GREEN",
    "macro_details": "Esperando primer escaneo...",
    "balance": 0.0,
    "positions": [],
    "recent_signals": [],
    "last_update": ""
}

@app.route('/')
def index():
    try:
        path = os.path.join(DASHBOARD_DIR, 'index.html')
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"Error cargando index.html: {e}", 404

@app.route('/<path:filename>')
def serve_static(filename):
    return send_from_directory(DASHBOARD_DIR, filename)

@app.route('/api/status')
def get_status():
    return jsonify(dashboard_data)

def run_server(port=5050):
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)

def start_dashboard(port=5050):
    # En la nube (Koyeb), el puerto puede venir definido por una variable de entorno
    port = int(os.environ.get("PORT", port))
    
    # Iniciar túnel ngrok solo si NO estamos en un entorno de servidor (Koyeb/Docker)
    if not os.environ.get("KOYEB_APP_ID"):
        try:
            ngrok.disconnect()
            ngrok.kill()
            public_url = ngrok.connect(port).public_url
            print("\n" + "="*50)
            print(f" ACCESO ONLINE DASHBOARD (LOCAL): {public_url}")
            print("="*50 + "\n")
        except Exception as e:
            print(f"\n[DASHBOARD] Nota: ngrok no disponible. Acceso local: http://localhost:{port}")
    else:
        print(f"\n[DASHBOARD] Ejecutando en Koyeb en puerto {port}")

    thread = threading.Thread(target=run_server, args=(port,), daemon=True)
    thread.start()
    return thread

def update_dashboard(data):
    global dashboard_data
    dashboard_data.update(data)
