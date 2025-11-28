from flask import Flask, render_template, request, jsonify
import json
import requests
from datetime import datetime

app = Flask(__name__)
CONFIG_FILE = '/app/config.json'

def load_config():
    with open(CONFIG_FILE, 'r') as f:
        return json.load(f)

def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)

@app.route('/')
def index():
    config = load_config()
    return render_template('index.html', config=config)

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/config', methods=['GET', 'POST'])
def handle_config():
    if request.method == 'POST':
        data = request.json
        
        new_config = {
            "scp_accounts": data.get("scp_accounts", []),
            "qbittorrent": {
                "global_port": data["qbittorrent"]["global_port"],
                "global_username": data["qbittorrent"]["global_username"],
                "global_password": data["qbittorrent"]["global_password"]
            },
            "vertex": {
                "host": data["vertex"]["host"],
                "port": data["vertex"]["port"],
                "username": data["vertex"]["username"],
                "password": data["vertex"]["password"]
            },
            "telegram": {
                "bot_token": data["telegram"]["bot_token"],
                "chat_id": data["telegram"]["chat_id"]
            },
            "monitor": {
                "check_interval": data["monitor"]["check_interval"]
            }
        }
        
        save_config(new_config)
        return jsonify({"status": "success", "message": "配置已保存"})
    
    else:
        config = load_config()
        return jsonify(config)

@app.route('/api/status')
def get_status():
    try:
        # 尝试从监控服务获取状态
        response = requests.get('http://watcher:5001/api/status', timeout=5)
        if response.status_code == 200:
            return jsonify(response.json())
    except:
        pass
    
    # 返回模拟数据作为fallback
    return jsonify({
        "total_count": 3,
        "active_count": 2,
        "throttled_count": 1,
        "total_dl_speed": 15200000,
        "total_ul_speed": 3100000,
        "vps_details": [
            {
                "ip": "192.168.1.1",
                "name": "vps-01",
                "throttled": False,
                "state": "downloading",
                "dl_speed": 5200000,
                "ul_speed": 1100000,
                "account": "NC123456"
            },
            {
                "ip": "192.168.1.2",
                "name": "vps-02", 
                "throttled": True,
                "state": "paused",
                "dl_speed": 0,
                "ul_speed": 0,
                "account": "NC123456"
            }
        ],
        "last_update": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
