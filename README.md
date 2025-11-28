#  Netcup VPS 集群智能监控系统

## 快速开始

### 1. 启动服务
```bash
./start.sh
```

### 2. 访问配置界面
打开浏览器访问: http://localhost:5000

### 3. 配置参数
- 添加 Netcup SCP 账号
- 配置 qBittorrent 统一认证
- 配置 Vertex 连接信息
- 设置监控参数

### 4. 查看监控仪表盘
访问: http://localhost:5000/dashboard

## 功能特性
- 🔍 自动发现所有 VPS
- 📊 实时集群状态监控
- 🚨 智能限速防护
- 📱 Telegram 通知
- 🎯 精准批量管控

## 管理命令
- 启动: ./start.sh
- 停止: ./stop.sh
- 查看日志: docker-compose logs -f

## 技术支持
如有问题，请检查配置参数和网络连接。
