import time
import json
import requests
import threading
from datetime import datetime
from flask import Flask, jsonify

class TrafficWatcher:
    def __init__(self, config_file):
        self.config_file = config_file
        self.load_config()
        self.last_status_map = {}
        self.status_cache = {
            "total_count": 0,
            "active_count": 0,
            "throttled_count": 0,
            "total_dl_speed": 0,
            "total_ul_speed": 0,
            "vps_details": [],
            "last_update": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
    def load_config(self):
        with open(self.config_file, 'r') as f:
            self.config = json.load(f)
    
    def send_telegram_message(self, message):
        token = self.config['telegram'].get('bot_token')
        chat_id = self.config['telegram'].get('chat_id')
        
        if not token or not chat_id:
            return
            
        try:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            data = {"chat_id": chat_id, "text": message}
            requests.post(url, data=data, timeout=10)
        except Exception as e:
            print(f"Telegram 通知发送失败: {e}")
    
    def get_qbittorrent_status(self, ip):
        qb_config = self.config['qbittorrent']
        try:
            base_url = f"http://{ip}:{qb_config['global_port']}"
            session = requests.Session()
            
            login_data = {
                'username': qb_config['global_username'],
                'password': qb_config['global_password']
            }
            login_response = session.post(f"{base_url}/api/v2/auth/login", data=login_data, timeout=5)
            
            if login_response.status_code != 200:
                return {'state': 'offline', 'dl_speed': 0, 'ul_speed': 0}
            
            transfer_info = session.get(f"{base_url}/api/v2/transfer/info", timeout=5).json()
            
            return {
                'state': 'downloading' if transfer_info['dl_info_speed'] > 0 else 'paused',
                'dl_speed': transfer_info['dl_info_speed'],
                'ul_speed': transfer_info['up_info_speed']
            }
            
        except Exception as e:
            return {'state': 'error', 'dl_speed': 0, 'ul_speed': 0}
    
    def control_qbittorrent(self, ip, action):
        qb_config = self.config['qbittorrent']
        try:
            base_url = f"http://{ip}:{qb_config['global_port']}"
            session = requests.Session()
            
            login_data = {
                'username': qb_config['global_username'],
                'password': qb_config['global_password']
            }
            session.post(f"{base_url}/api/v2/auth/login", data=login_data, timeout=5)
            
            if action == 'pause_all':
                session.post(f"{base_url}/api/v2/torrents/pause", data={'hashes': 'all'}, timeout=5)
            elif action == 'resume_all':
                session.post(f"{base_url}/api/v2/torrents/resume", data={'hashes': 'all'}, timeout=5)
            
        except Exception as e:
            print(f"控制 {ip} 的 qBittorrent 失败: {e}")
    
    def get_vertex_downloaders(self):
        vertex = self.config['vertex']
        try:
            base_url = f"http://{vertex['host']}:{vertex['port']}/api"
            auth = None
            
            if vertex.get('username') and vertex.get('password'):
                auth = (vertex['username'], vertex['password'])
            
            response = requests.get(f"{base_url}/downloaders", auth=auth, timeout=10)
            return response.json() if response.status_code == 200 else []
            
        except Exception as e:
            print(f"获取 Vertex 下载器失败: {e}")
            return []
    
    def control_vertex_downloader(self, downloader_id, action):
        vertex = self.config['vertex']
        try:
            base_url = f"http://{vertex['host']}:{vertex['port']}/api"
            auth = None
            
            if vertex.get('username') and vertex.get('password'):
                auth = (vertex['username'], vertex['password'])
            
            if action == 'pause':
                requests.post(f"{base_url}/downloaders/{downloader_id}/pause", auth=auth, timeout=5)
            elif action == 'resume':
                requests.post(f"{base_url}/downloaders/{downloader_id}/resume", auth=auth, timeout=5)
            
        except Exception as e:
            print(f"控制 Vertex 下载器 {downloader_id} 失败: {e}")
    
    def get_mock_vps_status(self):
        return {
            "192.168.1.1": {"name": "vps-01", "throttled": False, "account": "NC123456"},
            "192.168.1.2": {"name": "vps-02", "throttled": True, "account": "NC123456"},
            "192.168.1.3": {"name": "vps-03", "throttled": False, "account": "NC123456"}
        }
    
    def collect_status_data(self):
        self.load_config()
        
        vps_status_map = self.get_mock_vps_status()
        scp_ips = set(vps_status_map.keys())
        
        vertex_downloaders = self.get_vertex_downloaders()
        
        status_data = {
            "total_count": len(vps_status_map),
            "active_count": 0,
            "throttled_count": 0,
            "total_dl_speed": 0,
            "total_ul_speed": 0,
            "vps_details": [],
            "last_update": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        for ip, vps_info in vps_status_map.items():
            qb_status = self.get_qbittorrent_status(ip)
            
            status_data['vps_details'].append({
                "ip": ip,
                "name": vps_info['name'],
                "throttled": vps_info['throttled'],
                "state": qb_status['state'],
                "dl_speed": qb_status['dl_speed'],
                "ul_speed": qb_status['ul_speed'],
                "account": vps_info['account']
            })
            
            status_data['total_dl_speed'] += qb_status['dl_speed']
            status_data['total_ul_speed'] += qb_status['ul_speed']
            
            if not vps_info['throttled']:
                status_data['active_count'] += 1
            else:
                status_data['throttled_count'] += 1
        
        self.status_cache = status_data
        return status_data
    
    def check_and_control(self):
        self.load_config()
        
        current_status_map = self.get_mock_vps_status()
        scp_ips = set(current_status_map.keys())
        
        vertex_downloaders = self.get_vertex_downloaders()
        
        newly_throttled = []
        newly_recovered = []
        
        for ip, status in current_status_map.items():
            was_throttled = self.last_status_map.get(ip, {}).get('throttled', False)
            is_throttled = status['throttled']
            
            if is_throttled and not was_throttled:
                newly_throttled.append(ip)
            elif was_throttled and not is_throttled:
                newly_recovered.append(ip)
        
        if newly_throttled:
            for ip in scp_ips:
                self.control_qbittorrent(ip, 'pause_all')
            
            for downloader in vertex_downloaders:
                if (downloader.get('type') == 'qbittorrent' and 
                    downloader.get('host') in scp_ips):
                    self.control_vertex_downloader(downloader['id'], 'pause')
            
            throttle_list = ", ".join([f"{ip}({current_status_map[ip]['name']})" for ip in newly_throttled])
            self.send_telegram_message(f"🚨 检测到限速！\n受影响 VPS: {throttle_list}\n已暂停所有下载任务。")
        
        elif newly_recovered and not newly_throttled:
            all_recovered = all(not current_status_map[ip]['throttled'] for ip in scp_ips)
            
            if all_recovered:
                for ip in scp_ips:
                    self.control_qbittorrent(ip, 'resume_all')
                
                for downloader in vertex_downloaders:
                    if (downloader.get('type') == 'qbittorrent' and 
                        downloader.get('host') in scp_ips):
                        self.control_vertex_downloader(downloader['id'], 'resume')
                
                recovery_list = ", ".join([f"{ip}({current_status_map[ip]['name']})" for ip in newly_recovered])
                self.send_telegram_message(f"✅ 所有 VPS 限速解除！\n恢复的 VPS: {recovery_list}\n已恢复所有下载任务。")
        
        self.last_status_map = current_status_map
    
    def run_monitor(self):
        while True:
            try:
                self.check_and_control()
                self.collect_status_data()
            except Exception as e:
                print(f"监控循环出错: {e}")
                self.send_telegram_message(f"❌ 监控服务异常: {e}")
            
            time.sleep(self.config['monitor']['check_interval'])
    
    def run_status_server(self):
        app = Flask(__name__)
        
        @app.route('/api/status')
        def get_status():
            return jsonify(self.status_cache)
        
        app.run(host='0.0.0.0', port=5001, debug=False, use_reloader=False)
    
    def run(self):
        status_thread = threading.Thread(target=self.run_status_server, daemon=True)
        status_thread.start()
        
        self.run_monitor()

if __name__ == '__main__':
    watcher = TrafficWatcher('/app/config.json')
    watcher.run()
