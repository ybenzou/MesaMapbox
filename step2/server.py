from flask import Flask, jsonify, send_from_directory, request
from threading import Event, Thread
import time
import os

from model import tick, sim, reset
from config import UI_SPEED_MIN, UI_SPEED_MAX
import requests


app = Flask(__name__, static_folder='static')

running = False
stop_event = Event()
speed_factor = 1.0


def runner():
    global running
    last = None
    while running and not stop_event.is_set():
        now = time.time()
        if last is None:
            last = now
        dt = max(0.0, now - last)
        last = now
        # 以真实秒推进，并应用速度倍率
        sim.step(dt * speed_factor)
        time.sleep(0.05)


def ensure_truck_svg():
    static_dir = app.static_folder
    os.makedirs(static_dir, exist_ok=True)
    path = os.path.join(static_dir, 'truck.svg')
    if not os.path.exists(path):
        url = 'https://raw.githubusercontent.com/tailwindlabs/heroicons/master/optimized/24/solid/truck.svg'
        try:
            r = requests.get(url, timeout=10)
            if r.status_code == 200 and r.text.strip().startswith('<svg'):
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(r.text)
        except Exception:
            pass


@app.route('/api/start', methods=['POST'])
def api_start():
    global running, speed_factor
    speed = request.json.get('speed', 1.0) if request.is_json else 1.0
    speed = max(UI_SPEED_MIN, min(UI_SPEED_MAX, float(speed)))
    speed_factor = speed
    if not running:
        running = True
        stop_event.clear()
        Thread(target=runner, daemon=True).start()
    return jsonify({'running': running, 'speed_factor': speed_factor})


@app.route('/api/stop', methods=['POST'])
def api_stop():
    global running
    running = False
    stop_event.set()
    return jsonify({'running': running})


@app.route('/state')
def state():
    return jsonify(sim.get_state())

@app.route('/summary')
def summary():
    return jsonify({
        'summary': sim.get_summary(),
        'report': sim.get_report(),
    })

@app.route('/')
def index():
    # 直接返回地图页面，让控制面板悬浮其上
    directory = os.path.join(os.path.dirname(__file__), '..', 'step1', 'templates')
    directory = os.path.abspath(directory)
    return send_from_directory(directory, 'map.html', max_age=0)

@app.route('/api/reset', methods=['POST'])
def api_reset():
    global running
    running = False
    stop_event.set()
    reset()
    return jsonify({'ok': True})

@app.route('/map')
def map_html():
    # 服务 step1 生成的 folium 地图，保证同域避免 CORS
    directory = os.path.join(os.path.dirname(__file__), '..', 'step1', 'templates')
    directory = os.path.abspath(directory)
    return send_from_directory(directory, 'map.html', max_age=0)


@app.route('/static/<path:path>')
def static_files(path):
    return send_from_directory(app.static_folder, path)


if __name__ == '__main__':
    ensure_truck_svg()
    app.run(host='0.0.0.0', port=8000, debug=True)


