# Network Brain 🧠

**Autonomous 24/7 AI-Powered Network Monitoring & Analytics**

Network Brain is a self-hosted network monitoring system that provides real-time visibility into your network devices, traffic patterns, and network anomalies using machine learning and local LLM integration.

## 🚀 Features

### Device Discovery & Management
- **Automatic Device Discovery** - Scans network using ARP to find connected devices
- **MAC Vendor Identification** - Identifies device manufacturers from MAC addresses using OUI database
- **Device Tracking** - Monitors device connection/disconnection events with timestamps
- **Device Classification** - Automatically classifies devices (laptop, phone, IoT, server, etc.)
- **Device History** - Maintains 30-day connection history per device
- **Trusted Device Management** - Mark devices as trusted for anomaly detection

### Network Analytics
- **DNS Query Monitoring** - Track domains visited by devices (requires tcpdump/dnsmasq)
- **Bandwidth Monitoring** - Monitor data usage per device and protocol
- **Top Talkers** - Identify devices using most bandwidth
- **Traffic Analysis** - Hourly traffic statistics and trends
- **Protocol Detection** - Identify HTTP, HTTPS, FTP, VPN and other traffic types
- **Connection Patterns** - Track IP pairs, ports, and session duration

### Anomaly Detection & Alerting
- **Baseline Learning** - Machine learning baseline from 7+ days of activity
- **Anomaly Detection** - Detect unusual network behavior (unusual times, destinations, volumes)
- **Smart Alerting** - Configurable alerts for security and monitoring events
- **Historical Analysis** - Query network history with 90-day retention

### Web Dashboard
- **Real-time Dashboard** - Live view of 10+ active devices
- **Device Details Page** - Per-device information, history, and analytics
- **Events Timeline** - Connect/disconnect events with 24h view
- **Statistics Page** - Network usage trends, top users, session analytics
- **Analytics Page** - Bandwidth usage, domain statistics, legal monitoring info
- **Query Page** - Natural language network queries via AI (requires Ollama)
- **Anomalies Page** - Active alerts and detected anomalies

### Database & Persistence
- **PostgreSQL/TimescaleDB** - Time-series data optimized storage
- **Automatic Backups** - Database snapshots and recovery
- **5 Core Tables**:
  - `devices` - Device registry with MAC, IP, vendor, type
  - `events` - Connection/disconnection timeline
  - `sessions` - Device activity sessions
  - `traffic_stats` - Hourly bandwidth per device
  - `network_knowledge` - Network metadata and analysis results

### AI Integration
- **Local LLM Support** - Ollama integration for on-premises AI
- **Smart Network Queries** - Natural language network questions
- **Pattern Recognition** - AI-powered traffic analysis and insights
- **Autonomous Diagnosis** - AI identifies network issues automatically

### Legal Compliance
✅ **What You CAN Monitor:**
- DNS queries (which domains, not content)
- Bandwidth and data usage
- Protocol types (HTTP, HTTPS, FTP, etc.)
- Connection patterns and times
- Traffic anomalies
- Device activity and behavior

❌ **What's Illegal to Monitor:**
- Passwords and login credentials
- HTTPS/TLS encrypted content (without victim's key)
- Cookie and session data
- Email and private messages
- Page content and browsing data

**Note:** Password/HTTPS interception violates federal wiretap laws (ECPA, GDPR, CCPA)

## 📋 Requirements

- **OS**: Linux (Ubuntu 20.04+, Debian, etc.)
- **Python**: 3.10+
- **PostgreSQL**: 12+ (or TimescaleDB)
- **Network**: Direct network access or configured DHCP/ARP sniffing

### Optional
- **Ollama**: For AI-powered network queries (local LLM)
- **tcpdump**: For DNS query monitoring
- **dnsmasq**: Alternative DNS logging backend
- **nethogs**: For per-process traffic monitoring (optional)

## 🔧 Installation

### 1. Prerequisites
```bash
# Ubuntu/Debian
sudo apt update
sudo apt install python3.10 python3-pip python3-venv postgresql postgresql-contrib
sudo apt install tcpdump # Optional, for DNS monitoring

# Create database
sudo -u postgres createdb network_brain
```

### 2. Clone and Setup
```bash
git clone https://github.com/ammiforu/network-brain.git
cd network-brain

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create database tables
alembic upgrade head
```

### 3. Configuration
```bash
# Copy .env template
cp .env.example .env

# Edit configuration
nano .env
```

Required environment variables:
```env
# PostgreSQL
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=network_brain
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_password

# Network
LAN_CIDR=192.168.8.0/24              # Your network CIDR
PARENT_ROUTER=192.168.1.254           # Parent gateway
GLM_ROUTER=192.168.8.1                # Primary router

# Ollama (optional, for AI features)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3.5:9b

# Monitoring
SCAN_INTERVAL=300                      # Device scan interval (seconds)
LATENCY_INTERVAL=5                     # Latency check interval
BANDWIDTH_INTERVAL=30                  # Bandwidth sample interval

# Web Server
WEB_HOST=0.0.0.0
WEB_PORT=8080
SECRET_KEY=change_this_to_random_key   # Change to random string
```

### 4. Run Server
```bash
# Activate virtual environment
source venv/bin/activate

# Start web server
python3 -m src web --host 0.0.0.0 --port 8080

# Access at http://localhost:8080
```

## 📊 Web Interface

### Dashboard (`/`)
Real-time network overview with:
- Total devices discovered
- Active devices now
- Total sessions today  
- Traffic usage (24h)
- Active devices list with vendors and IPs
- Recent connection events

### Devices (`/devices`)
Complete device inventory with filtering and details:
- MAC address, IP address, hostname
- Vendor identification
- Device type (smartphone, laptop, IoT, etc.)
- Connection status
- First/last seen timestamps
- Total sessions per device

### Events (`/events`)
Timeline of network activity:
- Connect/disconnect events
- Timestamps with 24-hour histograms
- Device identification
- Event type filtering

### Statistics (`/stats`)
Historical analytics:
- Network usage trends (7-30 days)
- Top devices ranking
- Session duration statistics
- Hourly traffic breakdown
- Bandwidth caps and trends

### Analytics (`/analytics`)
Legal network monitoring:
- Bandwidth usage per device
- Top domains visited (DNS queries)
- Protocol analysis
- Traffic anomalies
- API documentation

### Query (`/query`)
Natural language network intelligence:
- Ask questions like "which device used most bandwidth?"
- "What domains were visited in the last 24 hours?"
- "Show devices connected from 8pm to 10pm"
- Requires Ollama for AI responses

### Anomalies (`/anomalies`)
Security and behavior analysis:
- Unusual connection times
- Unexpected destinations
- Anomalous traffic volumes
- Device behavior changes
- Historical baselines

## 🔌 API Endpoints

### Device Management
```
GET    /api/devices                    # List all devices
GET    /api/device/{mac}               # Get device details
POST   /api/device/{mac}/trust         # Mark device as trusted
```

### Analytics
```
GET    /api/summary                    # Network summary stats
GET    /api/events?hours=24            # Recent events
GET    /api/traffic?hours=24           # Historical traffic
GET    /api/traffic/top-talkers        # Top bandwidth users
GET    /api/device/{mac}/traffic       # Device traffic stats
```

### Network Intelligence
```
GET    /api/dns/top-domains            # Most visited domains
GET    /api/device/{mac}/dns-queries   # Device DNS history
GET    /api/anomalies                  # Current anomalies
GET    /api/ranking                    # Device usage ranking
```

### Network Operations
```
POST   /api/scan                       # Trigger device scan
GET    /health                         # Health check
```

## 🏗️ Architecture

```
network-brain/
├── src/
│   ├── __main__.py          # CLI entry point
│   ├── web.py               # FastAPI web server & routes
│   ├── db.py                # PostgreSQL async client
│   ├── models.py            # SQLAlchemy ORM models
│   ├── schemas.py           # Pydantic data schemas
│   ├── discovery.py         # ARP device discovery
│   ├── monitor.py           # Event & traffic monitors
│   ├── dns_monitor.py       # DNS query tracking
│   ├── traffic_monitor.py   # Bandwidth analytics
│   ├── analyzer.py          # Network usage analysis
│   ├── llm.py               # Ollama AI integration
│   ├── baseline.py          # Anomaly baseline learning
│   ├── alerts.py            # Alert engine
│   ├── device_classifier.py # Device type inference
│   └── config.py            # Configuration loader
├── templates/               # Jinja2 HTML templates
├── static/                  # CSS styling
├── alembic/                 # Database migrations
├── data/                    # Data storage (scans, etc.)
├── logs/                    # Application logs
├── requirements.txt         # Python dependencies
├── .env                     # Configuration (local)
└── README.md               # This file
```

## 📦 Key Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | 0.109+ | Web framework |
| uvicorn | 0.27+ | ASGI server |
| asyncpg | 0.29+ | PostgreSQL async driver |
| sqlalchemy | 2.0+ | ORM layer |
| pydantic | 2.5+ | Data validation |
| jinja2 | 3.1+ | Template engine |
| ollama | 0.3+ | Local LLM client |
| mac-vendor-lookup | 0.1.15+ | MAC OUI database |
| python-nmap | 0.7+ | Network scanning |
| aiohttp | 3.9+ | Async HTTP client |

## 🔐 Security Considerations

1. **Change SECRET_KEY** - Update in .env before production
2. **Database Credentials** - Use strong passwords, never commit `.env`
3. **Network Access** - Restrict web UI access to trusted networks
4. **HTTPS** - Use reverse proxy (nginx) for HTTPS in production
5. **Data Retention** - Configure automatic data cleanup for compliance
6. **Firewall Rules** - Only allow access from authorized subnets

## 📈 Performance Tips

1. **Database Indexing** - Automatic indexes on MAC, IP, timestamp
2. **Time-Series Compression** - TimescaleDB usage for 70%+ storage savings
3. **Caching** - In-memory caching of device lookups
4. **Batch Operations** - Device discovery in parallel
5. **Async Processing** - All I/O operations are non-blocking

## 🚨 Troubleshooting

### Server won't start
```bash
# Check Python version
python3 --version  # Should be 3.10+

# Check PostgreSQL connection
psql -h localhost -U postgres -d network_brain

# Check port availability
lsof -i :8080

# View logs
tail -f logs/network_brain.log
```

### No devices discovered
```bash
# Verify network interface
ip link show

# Test ARP scanning
ip neigh show

# Check permissions for ARP operations
sudo usermod -a -G kvm $USER
```

### DNS monitoring not working
```bash
# Verify tcpdump is installed
which tcpdump

# Allow unprivileged tcpdump
sudo setcap cap_net_raw,cap_net_admin=eip /usr/bin/tcpdump

# Or run server with sudo
sudo python3 -m src web --host 0.0.0.0 --port 8080
```

## 🤝 Contributing

Found a bug? Want to contribute?

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

MIT License - see LICENSE file for details

## 🙋 Support

- **Issues**: GitHub Issues
- **Discussions**: GitHub Discussions
- **Email**: Check repository for contact info

---

**Network Brain** - Monitor your network, understand your devices, detect anomalies. Locally. Privately. Legally.

*Built with FastAPI, PostgreSQL, and Machine Learning for autonomous network intelligence.*
