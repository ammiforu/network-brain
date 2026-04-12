"""
Network usage analyzer for traffic patterns and statistics.
"""
import asyncio
import subprocess
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict

from .models import TrafficStats


class UsageAnalyzer:
    """Analyzes network usage patterns and trends."""

    def __init__(self, db):
        self.db = db

    async def get_device_usage(self, mac: str, days: int = 7) -> dict:
        """Get usage statistics for a specific device."""
        history = await self.db.get_device_history(mac, days)
        
        total_sent = sum(s.bytes_sent for s in history.get("sessions", []))
        total_recv = sum(s.bytes_received for s in history.get("sessions", []))
        total_sessions = len(history.get("sessions", []))
        total_duration = sum(
            s.duration_seconds or 0 for s in history.get("sessions", [])
        )
        
        traffic_data = history.get("traffic", [])
        hourly_traffic = defaultdict(lambda: {"sent": 0, "received": 0})
        
        for t in traffic_data:
            hour_key = t.hour.strftime("%H")
            hourly_traffic[hour_key]["sent"] += t.bytes_sent
            hourly_traffic[hour_key]["received"] += t.bytes_received
        
        peak_hour = max(
            hourly_traffic.items(),
            key=lambda x: x[1]["sent"] + x[1]["received"],
            default=(None, {"sent": 0, "received": 0})
        )
        
        return {
            "mac_address": mac,
            "days_analyzed": days,
            "total_sessions": total_sessions,
            "total_duration_seconds": total_duration,
            "total_bytes_sent": total_sent,
            "total_bytes_received": total_recv,
            "peak_activity_hour": peak_hour[0],
            "hourly_breakdown": dict(hourly_traffic),
            "event_count": len(history.get("events", []))
        }

    async def get_network_usage(self, days: int = 7) -> dict:
        """Get overall network usage statistics."""
        traffic = await self.db.get_traffic_by_hour(hours=days * 24)
        
        total_sent = sum(t["bytes_sent"] for t in traffic)
        total_recv = sum(t["bytes_received"] for t in traffic)
        
        hourly_totals = defaultdict(lambda: {"sent": 0, "received": 0, "count": 0})
        for t in traffic:
            hour = datetime.fromisoformat(t["hour"]).hour
            hourly_totals[hour]["sent"] += t["bytes_sent"]
            hourly_totals[hour]["received"] += t["bytes_received"]
            hourly_totals[hour]["count"] += 1
        
        busy_hours = sorted(
            hourly_totals.items(),
            key=lambda x: x[1]["sent"] + x[1]["received"],
            reverse=True
        )[:3]
        
        summary = await self.db.get_network_summary()
        
        return {
            "days_analyzed": days,
            "total_bytes_sent": total_sent,
            "total_bytes_received": total_recv,
            "total_mb_sent": round(total_sent / (1024 * 1024), 2),
            "total_mb_received": round(total_recv / (1024 * 1024), 2),
            "busiest_hours": [
                {"hour": h[0], "mb": round((h[1]["sent"] + h[1]["received"]) / (1024 * 1024), 2)}
                for h in busy_hours
            ],
            "total_devices": summary.get("total_devices", 0),
            "active_devices": summary.get("active_devices", 0),
            "total_sessions": summary.get("total_sessions", 0),
            "device_type_breakdown": summary.get("device_type_counts", {})
        }

    async def get_active_devices_ranking(self, days: int = 7) -> list[dict]:
        """Get devices ranked by activity level."""
        devices = await self.db.get_all_devices()
        rankings = []
        
        for device in devices:
            usage = await self.get_device_usage(device.mac_address, days)
            score = (
                usage["total_sessions"] * 10 +
                usage["total_duration_seconds"] / 3600 +
                (usage["total_bytes_sent"] + usage["total_bytes_received"]) / (1024 * 1024)
            )
            
            rankings.append({
                "mac_address": device.mac_address,
                "vendor": device.vendor,
                "hostname": device.hostname,
                "activity_score": round(score, 2),
                "total_sessions": usage["total_sessions"],
                "uptime_hours": round(usage["total_duration_seconds"] / 3600, 2),
                "data_mb": round((usage["total_bytes_sent"] + usage["total_bytes_received"]) / (1024 * 1024), 2),
                "last_seen": device.last_seen.isoformat()
            })
        
        return sorted(rankings, key=lambda x: x["activity_score"], reverse=True)

    async def get_connection_patterns(self, days: int = 7) -> dict:
        """Analyze connection patterns (time of day, duration, frequency)."""
        devices = await self.db.get_all_devices()
        patterns = {}
        
        for device in devices:
            history = await self.db.get_device_history(device.mac_address, days)
            sessions = history.get("sessions", [])
            
            if not sessions:
                continue
                
            hourly_connections = defaultdict(int)
            for session in sessions:
                hour = session.started_at.hour
                hourly_connections[hour] += 1
            
            avg_duration = sum(
                s.duration_seconds or 0 for s in sessions
            ) / len(sessions) if sessions else 0
            
            patterns[device.mac_address] = {
                "vendor": device.vendor,
                "hostname": device.hostname,
                "total_connections": len(sessions),
                "avg_session_duration_minutes": round(avg_duration / 60, 2),
                "peak_connection_hour": max(
                    hourly_connections.items(),
                    key=lambda x: x[1],
                    default=(None, 0)
                )[0],
                "connection_hours": dict(hourly_connections)
            }
        
        overall_patterns = defaultdict(lambda: {"count": 0, "devices": set()})
        for mac, pattern in patterns.items():
            peak = pattern["peak_connection_hour"]
            if peak is not None:
                overall_patterns[peak]["count"] += pattern["total_connections"]
                overall_patterns[peak]["devices"].add(mac)
        
        return {
            "device_patterns": patterns,
            "peak_hours_overall": [
                {
                    "hour": h,
                    "total_connections": d["count"],
                    "unique_devices": len(d["devices"])
                }
                for h, d in sorted(overall_patterns.items())
            ]
        }

    async def detect_anomalies(self, days: int = 1) -> list[dict]:
        """Detect unusual network activity."""
        anomalies = []
        traffic = await self.db.get_traffic_by_hour(hours=days * 24)
        
        if len(traffic) < 2:
            return anomalies
        
        values = [t["bytes_sent"] + t["bytes_received"] for t in traffic]
        avg = sum(values) / len(values)
        variance = sum((v - avg) ** 2 for v in values) / len(values)
        std_dev = variance ** 0.5
        
        threshold = avg + (2 * std_dev)
        
        for t in traffic:
            total = t["bytes_sent"] + t["bytes_received"]
            if total > threshold:
                anomalies.append({
                    "type": "high_traffic",
                    "hour": t["hour"],
                    "bytes": total,
                    "mb": round(total / (1024 * 1024), 2),
                    "threshold": round(threshold / (1024 * 1024), 2),
                    "severity": "high" if total > threshold * 1.5 else "medium"
                })
        
        recent_events = await self.db.get_recent_events(hours=24)
        new_device_events = [e for e in recent_events if e.event_type == "new_device"]
        
        if len(new_device_events) > 5:
            anomalies.append({
                "type": "many_new_devices",
                "count": len(new_device_events),
                "severity": "medium"
            })
        
        return anomalies

    async def get_bandwidth_usage(self, interface: str = None) -> dict:
        """Get current bandwidth usage for an interface."""
        try:
            result = subprocess.run(
                ["cat", "/proc/net/dev"],
                capture_output=True, text=True, timeout=5
            )
            
            stats = {}
            for line in result.stdout.split("\n")[2:]:
                if ":" not in line:
                    continue
                    
                parts = line.split(":")
                iface = parts[0].strip()
                data = parts[1].split()
                
                if len(data) >= 10:
                    stats[iface] = {
                        "rx_bytes": int(data[0]),
                        "rx_packets": int(data[1]),
                        "tx_bytes": int(data[8]),
                        "tx_packets": int(data[9])
                    }
            
            if interface:
                if interface in stats:
                    s = stats[interface]
                    return {
                        "interface": interface,
                        "rx_mb": round(s["rx_bytes"] / (1024 * 1024), 2),
                        "tx_mb": round(s["tx_bytes"] / (1024 * 1024), 2),
                        "rx_packets": s["rx_packets"],
                        "tx_packets": s["tx_packets"]
                    }
                return {}
            
            return stats
            
        except Exception as e:
            return {"error": str(e)}
