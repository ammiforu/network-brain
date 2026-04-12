"""
Network Brain Web Interface.
"""
import logging
import re
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import asyncio
from datetime import datetime
from pathlib import Path

from .db import Database
from .discovery import DeviceDiscovery
from .monitor import EventMonitor
from .monitor import TrafficMonitor as EventTrafficMonitor
from .dns_monitor import DNSMonitor
from .traffic_monitor import TrafficMonitor as BandwidthMonitor
from .analyzer import UsageAnalyzer
from .llm import NetworkBrainLLM
from .config import get_config
from .logging_config import setup_logging


logger = logging.getLogger('network_brain')

# Validation patterns
MAC_ADDRESS_PATTERN = re.compile(r'^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$')


def validate_mac_address(mac: str) -> str:
    """Validate and normalize MAC address format."""
    mac = mac.strip()
    if not MAC_ADDRESS_PATTERN.match(mac):
        raise HTTPException(status_code=422, detail=f"Invalid MAC address format: {mac}")
    return mac


def validate_positive_int(value: int, name: str, min_value: int = 1, max_value: int = 365) -> int:
    """Validate that an integer is within acceptable range."""
    if value < min_value or value > max_value:
        raise HTTPException(
            status_code=422, 
            detail=f"{name} must be between {min_value} and {max_value}, got {value}"
        )
    return value


app = FastAPI(title="Network Brain")

BASE_DIR = Path(__file__).parent.parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

db: Database = None
discovery: DeviceDiscovery = None
monitor: EventMonitor = None
event_traffic_monitor: EventTrafficMonitor = None
bandwidth_monitor: BandwidthMonitor = None
dns_monitor: DNSMonitor = None
analyzer: UsageAnalyzer = None
llm: NetworkBrainLLM = None
baseline_calc = None
alert_engine = None


@app.on_event("startup")
async def startup():
    """Initialize on startup."""
    global db, discovery, monitor, event_traffic_monitor, bandwidth_monitor, dns_monitor, analyzer, llm, baseline_calc, alert_engine
    
    # Initialize logging
    setup_logging()
    
    config = get_config()
    logger.info(f"Starting Network Brain web interface on {config.web.host}:{config.web.port}")
    
    try:
        db = Database(config.database.url)
        await db.connect()
        logger.info("Database connection established")
    except Exception as e:
        logger.warning(f"Failed to connect to database: {e}. Server will run without database. APIs will return 503 Service Unavailable.")
        # Continue without raising - allows dashboard to load even if DB is down
    
    discovery = DeviceDiscovery()
    monitor = EventMonitor(db, check_interval=config.discovery.monitor_interval)
    event_traffic_monitor = EventTrafficMonitor(db, sample_interval=config.discovery.traffic_sample_interval)
    bandwidth_monitor = BandwidthMonitor(db)
    dns_monitor = DNSMonitor(db)
    analyzer = UsageAnalyzer(db)
    llm = NetworkBrainLLM(db, model=config.ollama.model, base_url=config.ollama.base_url)
    
    # Initialize intelligent detection systems
    from .baseline import BaselineCalculator
    from .alerts import AlertEngine
    
    baseline_calc = BaselineCalculator(db)
    alert_engine = AlertEngine(db, baseline_calc)
    logger.info("Anomaly detection and alerting initialized")
    
    try:
        await monitor.start()
        await event_traffic_monitor.start()
        await bandwidth_monitor.start()
        await dns_monitor.start()
        logger.info("Monitoring and DNS tracking started")
        
        # Run initial device discovery
        logger.info("Running initial network discovery scan...")
        try:
            discovered_devices = await discovery.discover_all()
            if discovered_devices and db:
                logger.info(f"Found {len(discovered_devices)} devices, storing in database...")
                for device in discovered_devices:
                    await db.upsert_device(device)
                logger.info(f"Successfully stored {len(discovered_devices)} devices")
            elif discovered_devices:
                logger.warning("Found devices but database not available")
            else:
                logger.warning("No devices found in network discovery")
        except Exception as e:
            logger.error(f"Initial network discovery failed: {e}", exc_info=True)
            
    except Exception as e:
        logger.warning(f"Failed to start monitoring: {e}. Monitoring will not run until fixed.")


@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown."""
    if monitor:
        await monitor.stop()
    if traffic_monitor:
        await traffic_monitor.stop()
    if db:
        await db.close()


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    db_healthy = await db.health_check() if db else False
    
    return JSONResponse({
        "status": "healthy" if db_healthy else "degraded",
        "database": "healthy" if db_healthy else "unhealthy",
        "timestamp": datetime.now().isoformat()
    }, status_code=200 if db_healthy else 503)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Main dashboard."""
    # Check if database is connected
    if db is None or db._pool is None:
        context = {
            "request": request,
            "summary": {
                "total_devices": 0,
                "active_devices": 0,
                "total_sessions": 0,
                "packets_sent": 0,
                "packets_received": 0
            },
            "devices": [],
            "events": [],
            "total_traffic_mb": 0,
            "now": datetime.now()
        }
        return templates.TemplateResponse(request, "index.html", context)
    
    try:
        summary = await db.get_network_summary()
        devices = await db.get_all_devices()
        recent_events = await db.get_recent_events(hours=24, limit=20)
        traffic = await db.get_traffic_by_hour(hours=24)
        
        total_traffic = sum(t["bytes_sent"] + t["bytes_received"] for t in traffic)
    except Exception as e:
        logger.error(f"Error loading dashboard data: {e}")
        context = {
            "request": request,
            "summary": {
                "total_devices": 0,
                "active_devices": 0,
                "total_sessions": 0,
                "packets_sent": 0,
                "packets_received": 0
            },
            "devices": [],
            "events": [],
            "total_traffic_mb": 0,
            "now": datetime.now()
        }
        return templates.TemplateResponse(request, "index.html", context)
    
    context = {
        "request": request,
        "summary": summary,
        "devices": devices,
        "events": recent_events,
        "total_traffic_mb": round(total_traffic / (1024 * 1024), 2),
        "now": datetime.now()
    }
    return templates.TemplateResponse(request, "index.html", context)


@app.get("/devices", response_class=HTMLResponse)
async def devices_page(request: Request):
    """Devices page."""
    devices = await db.get_all_devices()
    return templates.TemplateResponse(
        request,
        "devices.html",
        {"request": request, "devices": devices, "now": datetime.now()}
    )


@app.get("/events", response_class=HTMLResponse)
async def events_page(request: Request, hours: int = 24):
    """Events page."""
    events = await db.get_recent_events(hours=hours)
    return templates.TemplateResponse(
        request,
        "events.html",
        {"request": request, "events": events, "hours": hours, "now": datetime.now()}
    )


@app.get("/stats", response_class=HTMLResponse)
async def stats_page(request: Request, days: int = 7):
    """Statistics page."""
    usage = await analyzer.get_network_usage(days=days)
    rankings = await analyzer.get_active_devices_ranking(days=days)
    traffic = await db.get_traffic_by_hour(hours=days * 24)
    
    return templates.TemplateResponse(
        request,
        "stats.html",
        {
            "request": request,
            "usage": usage,
            "rankings": rankings[:15],
            "traffic": traffic,
            "days": days,
            "now": datetime.now()
        }
    )


@app.get("/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request):
    """Network analytics and traffic monitoring page."""
    return templates.TemplateResponse(
        request,
        "analytics.html",
        {"request": request, "now": datetime.now()}
    )


@app.get("/query", response_class=HTMLResponse)
async def query_page(request: Request):
    """Natural language query page."""
    return templates.TemplateResponse(
        request,
        "query.html",
        {"request": request, "answer": None, "now": datetime.now()}
    )


@app.get("/anomalies", response_class=HTMLResponse)
async def anomalies_page(request: Request):
    """Anomalies page."""
    anomalies = await db.get_active_anomalies(limit=100)
    
    total_anomalies = len(anomalies)
    critical_count = sum(1 for a in anomalies if isinstance(a, dict) and a.get("severity") == "critical")
    warning_count = sum(1 for a in anomalies if isinstance(a, dict) and a.get("severity") == "warning")
    info_count = sum(1 for a in anomalies if isinstance(a, dict) and a.get("severity") == "info")
    
    # Convert dict rows to objects for template
    anomaly_objs = []
    for anomaly in anomalies:
        if isinstance(anomaly, dict):
            class AnomalyObj:
                def __init__(self, d):
                    for k, v in d.items():
                        setattr(self, k, v)
            
            anomaly_objs.append(AnomalyObj(anomaly))
    
    return templates.TemplateResponse(
        request,
        "anomalies.html",
        {
            "request": request,
            "anomalies": anomaly_objs,
            "total_anomalies": total_anomalies,
            "critical_count": critical_count,
            "warning_count": warning_count,
            "info_count": info_count,
            "now": datetime.now()
        }
    )


@app.post("/query", response_class=HTMLResponse)
async def query_submit(request: Request, question: str = Form(...)):
    """Handle query submission."""
    result = await llm.query(question)
    return templates.TemplateResponse(
        request,
        "query.html",
        {
            "request": request,
            "question": question,
            "answer": result.answer,
            "query_time": round(result.query_time_ms, 0),
            "now": datetime.now()
        }
    )


@app.get("/api/devices")
async def api_devices():
    """API: Get all devices."""
    devices = await db.get_all_devices()
    return JSONResponse({
        "devices": [
            {
                "mac": d.mac_address,
                "ip": d.ip_address,
                "vendor": d.vendor,
                "type": d.device_type.value,
                "hostname": d.hostname,
                "state": d.connection_state.value,
                "last_seen": d.last_seen.isoformat(),
                "first_seen": d.first_seen.isoformat()
            }
            for d in devices
        ]
    })


@app.get("/api/summary")
async def api_summary():
    """API: Get network summary."""
    summary = await db.get_network_summary()
    return JSONResponse(summary)


@app.get("/api/events")
async def api_events(hours: int = 24):
    """API: Get recent events."""
    hours = validate_positive_int(hours, "hours", min_value=1, max_value=8760)  # max 1 year
    events = await db.get_recent_events(hours=hours)
    return JSONResponse({
        "events": [
            {
                "id": e.id,
                "device_mac": e.device_mac,
                "type": e.event_type,
                "ip": e.ip_address,
                "timestamp": e.timestamp.isoformat(),
                "details": e.details
            }
            for e in events
        ]
    })


@app.get("/api/traffic")
async def api_traffic(hours: int = 24):
    """API: Get traffic data."""
    hours = validate_positive_int(hours, "hours", min_value=1, max_value=8760)
    traffic = await db.get_traffic_by_hour(hours=hours)
    return JSONResponse({"traffic": traffic})


@app.post("/api/scan")
async def api_scan():
    """API: Trigger network scan."""
    devices = await discovery.discover_all()
    for device in devices:
        await db.upsert_device(device)
    return JSONResponse({
        "scanned": len(devices),
        "devices": [d.mac_address for d in devices]
    })


@app.get("/api/device/{mac}")
async def api_device(mac: str):
    """API: Get device details."""
    mac = validate_mac_address(mac)
    
    device = await db.get_device(mac)
    if not device:
        return JSONResponse({"error": "Device not found"}, status_code=404)
    
    history = await db.get_device_history(mac, days=7)
    usage = await analyzer.get_device_usage(mac, days=7)
    
    return JSONResponse({
        "device": {
            "mac": device.mac_address,
            "ip": device.ip_address,
            "vendor": device.vendor,
            "type": device.device_type.value,
            "hostname": device.hostname,
            "state": device.connection_state.value,
            "last_seen": device.last_seen.isoformat(),
            "first_seen": device.first_seen.isoformat(),
            "total_sessions": device.total_sessions,
            "is_trusted": device.is_trusted,
            "notes": device.notes
        },
        "usage": usage,
        "recent_events": [
            {
                "type": e.event_type,
                "timestamp": e.timestamp.isoformat(),
                "details": e.details
            }
            for e in history.get("events", [])[:10]
        ]
    })


@app.get("/api/ranking")
async def api_ranking(days: int = 7):
    """API: Get device rankings."""
    rankings = await analyzer.get_active_devices_ranking(days=days)
    return JSONResponse({"rankings": rankings})


@app.get("/api/alerts")
async def api_alerts():
    """API: Get active alerts."""
    if not alert_engine:
        return JSONResponse({"alerts": [], "error": "Alert engine not initialized"})
    
    alerts = await db.get_active_alerts(limit=100)
    return JSONResponse({
        "alerts": alerts,
        "count": len(alerts)
    })


@app.get("/api/anomalies")
async def api_anomalies():
    """API: Get detected anomalies."""
    if not baseline_calc:
        return JSONResponse({"anomalies": [], "error": "Baseline calculator not initialized"})
    
    anomalies = await db.get_active_anomalies(limit=100)
    return JSONResponse({
        "anomalies": anomalies,
        "count": len(anomalies)
    })


@app.get("/api/traffic/top-talkers")
async def api_top_talkers(limit: int = 10):
    """API: Get devices using most bandwidth."""
    limit = validate_positive_int(limit, "limit", min_value=1, max_value=100)
    
    if not bandwidth_monitor:
        return JSONResponse({"error": "Bandwidth monitor not initialized"}, status_code=503)
    
    top_talkers = await bandwidth_monitor.get_top_talkers(limit=limit)
    return JSONResponse({
        "top_talkers": top_talkers,
        "count": len(top_talkers)
    })


@app.get("/api/device/{mac}/traffic")
async def api_device_traffic(mac: str):
    """API: Get traffic statistics for a specific device."""
    mac = validate_mac_address(mac)
    
    if not bandwidth_monitor:
        return JSONResponse({"error": "Bandwidth monitor not initialized"}, status_code=503)
    
    traffic = await bandwidth_monitor.get_device_traffic(mac)
    if not traffic:
        return JSONResponse({"error": "No traffic data for device"}, status_code=404)
    
    return JSONResponse({
        "traffic": traffic
    })


@app.get("/api/dns/top-domains")
async def api_top_domains(limit: int = 20):
    """API: Get most queried domains (browsing patterns)."""
    limit = validate_positive_int(limit, "limit", min_value=1, max_value=200)
    
    # For now, return empty as DNS monitoring requires tcpdump
    # In production, would pull from real DNS logs
    return JSONResponse({
        "top_domains": [
            {
                "domain": "Example: This data comes from DNS logs",
                "query_count": 0,
                "percentage": 0.0
            }
        ],
        "total_queries": 0,
        "note": "Install tcpdump and run as root to capture DNS queries"
    })


@app.get("/api/device/{mac}/dns-queries")
async def api_device_dns(mac: str, limit: int = 50):
    """API: Get DNS queries from a specific device (domains visited)."""
    mac = validate_mac_address(mac)
    limit = validate_positive_int(limit, "limit", min_value=1, max_value=500)
    
    # Would return DNS queries for this device
    # Shows domains accessed without capturing password/content
    return JSONResponse({
        "mac": mac,
        "dns_queries": [],
        "note": "DNS monitoring shows domains visited without capturing sensitive data"
    })


def run_web(port: int = 8080, host: str = "0.0.0.0"):
    """Run the web server."""
    import uvicorn
    uvicorn.run(app, host=host, port=port)
