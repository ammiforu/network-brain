"""
PostgreSQL database for persistent storage of network knowledge.
"""
import asyncio
import asyncpg
import logging


from datetime import datetime, timezone
from typing import Optional
from contextlib import asynccontextmanager
from .schemas import Device, DeviceType, ConnectionState, Event, Session, TrafficStatsData


logger = logging.getLogger('network_brain')


class Database:
    """Async PostgreSQL database for network brain."""

    def __init__(self, dsn: str = None):
        if dsn is None:
            from .config import get_config
            dsn = get_config().database.url
        
        self.dsn = dsn
        self._pool: Optional[asyncpg.Pool] = None

    async def connect(self):
        """Initialize database connection pool and create tables."""
        try:
            self._pool = await asyncpg.create_pool(
                self.dsn,
                min_size=2,
                max_size=10,
                command_timeout=60
            )
            async with self._pool.acquire() as conn:
                await self._create_tables(conn)
            logger.info("Database connected and initialized")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise

    async def close(self):
        """Close database connection pool."""
        if self._pool:
            await self._pool.close()
            logger.info("Database connection closed")

    async def health_check(self) -> bool:
        """Check if database connection is healthy."""
        if not self._pool:
            return False
        
        try:
            result = await self._pool.fetchval('SELECT 1')
            return result == 1
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False

    @asynccontextmanager
    async def transaction(self):
        """Async context manager for transactions."""
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                try:
                    yield
                except Exception:
                    raise

    async def _create_tables(self, conn):
        """Create all database tables (PostgreSQL)."""
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                mac_address TEXT PRIMARY KEY,
                ip_address TEXT,
                hostname TEXT,
                vendor TEXT,
                device_type TEXT DEFAULT 'unknown',
                first_seen TIMESTAMPTZ DEFAULT NOW(),
                last_seen TIMESTAMPTZ DEFAULT NOW(),
                connection_state TEXT DEFAULT 'unknown',
                is_trusted INTEGER DEFAULT 0,
                notes TEXT,
                total_sessions INTEGER DEFAULT 0,
                total_uptime_seconds INTEGER DEFAULT 0
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id SERIAL PRIMARY KEY,
                device_mac TEXT NOT NULL REFERENCES devices(mac_address) ON DELETE CASCADE,
                event_type TEXT NOT NULL,
                ip_address TEXT,
                timestamp TIMESTAMPTZ DEFAULT NOW(),
                details TEXT
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id SERIAL PRIMARY KEY,
                device_mac TEXT NOT NULL REFERENCES devices(mac_address) ON DELETE CASCADE,
                started_at TIMESTAMPTZ NOT NULL,
                ended_at TIMESTAMPTZ,
                duration_seconds INTEGER,
                bytes_sent BIGINT DEFAULT 0,
                bytes_received BIGINT DEFAULT 0
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS traffic_stats (
                id SERIAL PRIMARY KEY,
                device_mac TEXT NOT NULL REFERENCES devices(mac_address) ON DELETE CASCADE,
                hour TIMESTAMPTZ NOT NULL,
                bytes_sent BIGINT DEFAULT 0,
                bytes_received BIGINT DEFAULT 0,
                packets_sent BIGINT DEFAULT 0,
                packets_received BIGINT DEFAULT 0,
                connections_count INTEGER DEFAULT 0,
                UNIQUE(device_mac, hour)
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS network_knowledge (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)

        await conn.execute("CREATE INDEX IF NOT EXISTS idx_events_device ON events(device_mac)")
        await conn.execute("CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp)")
        await conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_device ON sessions(device_mac)")
        await conn.execute("CREATE INDEX IF NOT EXISTS idx_traffic_hour ON traffic_stats(hour)")

    async def upsert_device(self, device: 'Device') -> bool:
        """Insert or update a device. Returns True if new device."""
        async with self._pool.acquire() as conn:
            is_new = device.first_seen == device.last_seen
            await conn.execute("""
                INSERT INTO devices (mac_address, ip_address, hostname, vendor, device_type,
                    first_seen, last_seen, connection_state, is_trusted, notes,
                    total_sessions, total_uptime_seconds)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                ON CONFLICT (mac_address) DO UPDATE SET
                    ip_address = EXCLUDED.ip_address,
                    hostname = COALESCE(EXCLUDED.hostname, devices.hostname),
                    vendor = COALESCE(EXCLUDED.vendor, devices.vendor),
                    device_type = COALESCE(EXCLUDED.device_type, devices.device_type),
                    last_seen = EXCLUDED.last_seen,
                    connection_state = EXCLUDED.connection_state,
                    total_sessions = devices.total_sessions,
                    total_uptime_seconds = devices.total_uptime_seconds
            """,
                device.mac_address, device.ip_address, device.hostname, device.vendor,
                device.device_type.value, device.first_seen, device.last_seen,
                device.connection_state.value, int(device.is_trusted), device.notes,
                device.total_sessions, device.total_uptime_seconds
            )
        return is_new

    async def log_event(self, event: 'Event') -> int:
        """Log a network event."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("""
                INSERT INTO events (device_mac, event_type, ip_address, timestamp, details)
                VALUES ($1, $2, $3, $4, $5)
                RETURNING id
            """, event.device_mac, event.event_type, event.ip_address, event.timestamp, event.details)
            return row["id"]

    async def start_session(self, device_mac: str) -> int:
        """Start a new session for a device."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("""
                INSERT INTO sessions (device_mac, started_at)
                VALUES ($1, $2)
                RETURNING id
            """, device_mac, datetime.now(timezone.utc))
            
            await conn.execute("""
                UPDATE devices SET total_sessions = total_sessions + 1,
                    connection_state = 'connected'
                WHERE mac_address = $1
            """, device_mac)
            
            return row["id"]

    async def end_session(self, device_mac: str, bytes_sent: int = 0, bytes_received: int = 0):
        """End the current session for a device."""
        async with self._pool.acquire() as conn:
            await conn.execute("""
                UPDATE sessions SET ended_at = NOW(),
                    duration_seconds = EXTRACT(EPOCH FROM (NOW() - started_at))::INTEGER,
                    bytes_sent = $1, bytes_received = $2
                WHERE device_mac = $3 AND ended_at IS NULL
            """, bytes_sent, bytes_received, device_mac)
            
            await conn.execute("""
                UPDATE devices SET connection_state = 'disconnected'
                WHERE mac_address = $1
            """, device_mac)

    async def update_traffic_stats(self, stats: 'TrafficStats'):
        """Update hourly traffic statistics."""
        async with self._pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO traffic_stats (device_mac, hour, bytes_sent, bytes_received,
                    packets_sent, packets_received, connections_count)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                ON CONFLICT (device_mac, hour) DO UPDATE SET
                    bytes_sent = traffic_stats.bytes_sent + EXCLUDED.bytes_sent,
                    bytes_received = traffic_stats.bytes_received + EXCLUDED.bytes_received,
                    packets_sent = traffic_stats.packets_sent + EXCLUDED.packets_sent,
                    packets_received = traffic_stats.packets_received + EXCLUDED.packets_received,
                    connections_count = traffic_stats.connections_count + EXCLUDED.connections_count
            """,
                stats.device_mac, stats.hour, stats.bytes_sent, stats.bytes_received,
                stats.packets_sent, stats.packets_received, stats.connections_count
            )

    async def get_device(self, mac_address: str) -> Optional['Device']:
        """Get a device by MAC address."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM devices WHERE mac_address = $1", mac_address
            )
            if row:
                return self._row_to_device(row)
        return None

    async def get_all_devices(self, active_only: bool = False) -> list['Device']:
        """Get all devices, optionally filtering to active only."""
        async with self._pool.acquire() as conn:
            query = "SELECT * FROM devices"
            if active_only:
                query += " WHERE connection_state = 'connected'"
            query += " ORDER BY last_seen DESC"
            
            rows = await conn.fetch(query)
            return [self._row_to_device(row) for row in rows]

    async def get_recent_events(self, limit: int = 100, hours: int = 24) -> list['Event']:
        """Get recent network events."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT * FROM events 
                WHERE timestamp >= NOW() - MAKE_INTERVAL(hours := $1)
                ORDER BY timestamp DESC LIMIT $2
            """, hours, limit)
            
            return [self._row_to_event(row) for row in rows]

    async def get_active_sessions(self) -> list['Session']:
        """Get all currently active sessions."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM sessions WHERE ended_at IS NULL"
            )
            return [self._row_to_session(row) for row in rows]

    async def get_device_history(self, mac_address: str, days: int = 7) -> dict:
        """Get historical data for a device."""
        async with self._pool.acquire() as conn:
            events = await conn.fetch("""
                SELECT * FROM events WHERE device_mac = $1
                AND timestamp >= NOW() - MAKE_INTERVAL(days := $2)
                ORDER BY timestamp DESC
            """, mac_address, days)
            
            sessions = await conn.fetch("""
                SELECT * FROM sessions WHERE device_mac = $1
                AND started_at >= NOW() - MAKE_INTERVAL(days := $2)
                ORDER BY started_at DESC
            """, mac_address, days)
            
            traffic = await conn.fetch("""
                SELECT * FROM traffic_stats WHERE device_mac = $1
                AND hour >= NOW() - MAKE_INTERVAL(days := $2)
                ORDER BY hour DESC
            """, mac_address, days)
            
            return {
                "events": [self._row_to_event(row) for row in events],
                "sessions": [self._row_to_session(row) for row in sessions],
                "traffic": [self._row_to_traffic(row) for row in traffic]
            }

    async def get_network_summary(self) -> dict:
        """Get summary statistics for the entire network."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT 
                    COUNT(*) as total_devices,
                    SUM(CASE WHEN connection_state = 'connected' THEN 1 ELSE 0 END) as active_devices,
                    COALESCE(SUM(total_sessions), 0) as total_sessions,
                    COALESCE(SUM(total_uptime_seconds), 0) as total_uptime
                FROM devices
            """)
            
            device_type_rows = await conn.fetch(
                "SELECT device_type, COUNT(*) as count FROM devices GROUP BY device_type"
            )
            
            recent_activity = await conn.fetchrow("""
                SELECT COUNT(*) FROM events 
                WHERE timestamp >= NOW() - INTERVAL '1 hour'
            """)
            
            return {
                "total_devices": row["total_devices"] or 0,
                "active_devices": row["active_devices"] or 0,
                "total_sessions": row["total_sessions"] or 0,
                "total_uptime_seconds": row["total_uptime"] or 0,
                "device_type_counts": {r["device_type"]: r["count"] for r in device_type_rows},
                "events_last_hour": recent_activity["count"] or 0
            }

    async def get_traffic_by_hour(self, hours: int = 24) -> list[dict]:
        """Get aggregated traffic statistics by hour."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT 
                    DATE_TRUNC('hour', hour) as hour_bucket,
                    SUM(bytes_sent) as total_sent,
                    SUM(bytes_received) as total_recv
                FROM traffic_stats
                WHERE hour >= NOW() - MAKE_INTERVAL(hours := $1)
                GROUP BY hour_bucket
                ORDER BY hour_bucket
            """, hours)
            
            return [{"hour": str(row["hour_bucket"]), "bytes_sent": row["total_sent"], "bytes_received": row["total_recv"]} for row in rows]

    def _row_to_device(self, row) -> "Device":
        return Device(
            mac_address=row["mac_address"],
            ip_address=row["ip_address"],
            hostname=row["hostname"],
            vendor=row["vendor"],
            device_type=DeviceType(row["device_type"]),
            first_seen=self._to_datetime(row["first_seen"]),
            last_seen=self._to_datetime(row["last_seen"]),
            connection_state=ConnectionState(row["connection_state"]),
            is_trusted=bool(row["is_trusted"]),
            notes=row["notes"],
            total_sessions=row["total_sessions"],
            total_uptime_seconds=row["total_uptime_seconds"]
        )

    def _row_to_event(self, row) -> "Event":
        return Event(
            id=row["id"],
            device_mac=row["device_mac"],
            event_type=row["event_type"],
            ip_address=row["ip_address"],
            timestamp=self._to_datetime(row["timestamp"]),
            details=row["details"]
        )

    def _row_to_session(self, row) -> "Session":
        return Session(
            id=row["id"],
            device_mac=row["device_mac"],
            started_at=self._to_datetime(row["started_at"]),
            ended_at=self._to_datetime(row["ended_at"]) if row["ended_at"] else None,
            duration_seconds=row["duration_seconds"],
            bytes_sent=row["bytes_sent"],
            bytes_received=row["bytes_received"]
        )

    def _row_to_traffic(self, row) -> "TrafficStats":
        return TrafficStats(
            device_mac=row["device_mac"],
            hour=self._to_datetime(row["hour"]),
            bytes_sent=row["bytes_sent"],
            bytes_received=row["bytes_received"],
            packets_sent=row["packets_sent"],
            packets_received=row["packets_received"],
            connections_count=row["connections_count"]
        )

    def _to_datetime(self, val) -> datetime:
        if val is None:
            return None
        if isinstance(val, datetime):
            return val.replace(tzinfo=timezone.utc) if val.tzinfo is None else val
        return datetime.fromisoformat(str(val))

    # ==================== ANOMALY & ALERTING METHODS ====================

    async def record_baseline(self, mac: str, time_of_day: str, day_type: str, stats: dict) -> None:
        """Record traffic baseline for a device at a specific time."""
        async with self._pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO device_baselines (device_mac, time_of_day, day_of_week, 
                    avg_bytes_sent, avg_bytes_received, std_dev_sent, std_dev_received, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
                ON CONFLICT (device_mac, time_of_day, day_of_week) DO UPDATE SET
                    avg_bytes_sent = EXCLUDED.avg_bytes_sent,
                    avg_bytes_received = EXCLUDED.avg_bytes_received,
                    std_dev_sent = EXCLUDED.std_dev_sent,
                    std_dev_received = EXCLUDED.std_dev_received,
                    updated_at = NOW()
            """,
                mac, time_of_day, day_type,
                stats.get("avg_sent"), stats.get("avg_received"),
                stats.get("std_dev_sent"), stats.get("std_dev_received")
            )

    async def detect_anomaly(self, mac: str, anomaly_type: str, severity: str,
                            description: str, baseline: float = None, observed: float = None) -> int:
        """Log a detected network anomaly."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("""
                INSERT INTO anomalies (device_mac, anomaly_type, severity, description,
                    baseline_value, observed_value, confidence_score)
                VALUES ($1, $2, $3, $4, $5, $6, 0.85)
                RETURNING id
            """,
                mac, anomaly_type, severity, description, baseline, observed
            )
            logger.warning(f"Anomaly detected: {anomaly_type} on {mac} - {description}")
            return row["id"]

    async def create_alert(self, mac: str, alert_type: str, title: str,
                          threshold: float = None, current: float = None, severity: str = "warning") -> int:
        """Create an active alert."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("""
                INSERT INTO alerts (device_mac, alert_type, title, threshold_value, 
                    current_value, severity, status)
                VALUES ($1, $2, $3, $4, $5, $6, 'active')
                RETURNING id
            """,
                mac, alert_type, title, threshold, current, severity
            )
            logger.warning(f"Alert created: {title} - {severity}")
            return row["id"]

    async def resolve_alert(self, alert_id: int) -> None:
        """Mark an alert as resolved."""
        async with self._pool.acquire() as conn:
            await conn.execute("""
                UPDATE alerts SET status = 'resolved', resolved_at = NOW()
                WHERE id = $1
            """, alert_id)

    async def acknowledge_alert(self, alert_id: int) -> None:
        """Mark an alert as acknowledged."""
        async with self._pool.acquire() as conn:
            await conn.execute("""
                UPDATE alerts SET status = 'acknowledged', acknowledged_at = NOW()
                WHERE id = $1
            """, alert_id)

    async def get_active_anomalies(self, limit: int = 50) -> list[dict]:
        """Get unresolved anomalies."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT * FROM anomalies
                WHERE resolved_at IS NULL
                ORDER BY severity DESC, detected_at DESC
                LIMIT $1
            """, limit)
            return [dict(row) for row in rows]

    async def get_active_alerts(self, limit: int = 50) -> list[dict]:
        """Get active alerts."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT * FROM alerts
                WHERE status = 'active'
                ORDER BY severity DESC, created_at DESC
                LIMIT $1
            """, limit)
            return [dict(row) for row in rows]

    async def get_device_baseline(self, mac: str, time_of_day: str, day_type: str) -> dict:
        """Get traffic baseline for a device."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT * FROM device_baselines
                WHERE device_mac = $1 AND time_of_day = $2 AND day_of_week = $3
            """, mac, time_of_day, day_type)
            return dict(row) if row else None

    async def update_device_classification(self, mac: str, os_family: str = None, 
                                          open_ports: list = None, confidence: float = None) -> None:
        """Update device classification metadata."""
        async with self._pool.acquire() as conn:
            await conn.execute("""
                UPDATE devices
                SET os_family = COALESCE($2, os_family),
                    open_ports = COALESCE($3, open_ports),
                    confidence_score = COALESCE($4, confidence_score),
                    last_scan_time = NOW()
                WHERE mac_address = $1
            """,
                mac, os_family, open_ports, confidence
            )
