"""
Network Brain Web Interface.
"""
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import asyncio
from datetime import datetime
from pathlib import Path

from .db import Database
from .discovery import DeviceDiscovery
from .monitor import EventMonitor, TrafficMonitor
from .analyzer import UsageAnalyzer
from .llm import NetworkBrainLLM

app = FastAPI(title="Network Brain")

BASE_DIR = Path(__file__).parent.parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

db: Database = None
discovery: DeviceDiscovery = None
monitor: EventMonitor = None
traffic_monitor: TrafficMonitor = None
analyzer: UsageAnalyzer = None
llm: NetworkBrainLLM = None


@app.on_event("startup")
async def startup():
    """Initialize on startup."""
    global db, discovery, monitor, traffic_monitor, analyzer, llm
    
    db = Database("data/network_brain.db")
    await db.connect()
    
    discovery = DeviceDiscovery()
    monitor = EventMonitor(db, check_interval=30)
    traffic_monitor = TrafficMonitor(db, sample_interval=60)
    analyzer = UsageAnalyzer(db)
    llm = NetworkBrainLLM(db)
    
    await monitor.start()
    await traffic_monitor.start()


@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown."""
    if monitor:
        await monitor.stop()
    if traffic_monitor:
        await traffic_monitor.stop()
    if db:
        await db.close()


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Main dashboard."""
    summary = await db.get_network_summary()
    devices = await db.get_all_devices()
    recent_events = await db.get_recent_events(hours=24, limit=20)
    traffic = await db.get_traffic_by_hour(hours=24)
    
    total_traffic = sum(t["bytes_sent"] + t["bytes_received"] for t in traffic)
    
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "summary": summary,
            "devices": devices,
            "events": recent_events,
            "total_traffic_mb": round(total_traffic / (1024 * 1024), 2),
            "now": datetime.now()
        }
    )


@app.get("/devices", response_class=HTMLResponse)
async def devices_page(request: Request):
    """Devices page."""
    devices = await db.get_all_devices()
    return templates.TemplateResponse(
        "devices.html",
        {"request": request, "devices": devices, "now": datetime.now()}
    )


@app.get("/events", response_class=HTMLResponse)
async def events_page(request: Request, hours: int = 24):
    """Events page."""
    events = await db.get_recent_events(hours=hours)
    return templates.TemplateResponse(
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


@app.get("/query", response_class=HTMLResponse)
async def query_page(request: Request):
    """Natural language query page."""
    return templates.TemplateResponse(
        "query.html",
        {"request": request, "answer": None, "now": datetime.now()}
    )


@app.post("/query", response_class=HTMLResponse)
async def query_submit(request: Request, question: str = Form(...)):
    """Handle query submission."""
    result = await llm.query(question)
    return templates.TemplateResponse(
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


def run_web(port: int = 8080, host: str = "0.0.0.0"):
    """Run the web server."""
    import uvicorn
    uvicorn.run(app, host=host, port=port)
