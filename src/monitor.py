"""
Network event monitor for tracking device connections/disconnections.
"""
import asyncio
import subprocess
import re
import logging
from datetime import datetime
from typing import Callable, Optional, Set
from dataclasses import dataclass, field

from .schemas import Device, Event, ConnectionState
from .discovery import DeviceDiscovery


logger = logging.getLogger('network_brain')


@dataclass
class MonitorState:
    """Tracks current network state for change detection."""
    known_macs: Set[str] = field(default_factory=set)
    active_macs: Set[str] = field(default_factory=set)
    session_ids: dict[str, int] = field(default_factory=dict)


class EventMonitor:
    """Monitors network for device connect/disconnect events."""

    def __init__(
        self,
        db,
        check_interval: int = 30,
        on_event: Optional[Callable[[Event], None]] = None
    ):
        self.db = db
        self.check_interval = check_interval
        self.on_event = on_event
        self.discovery = DeviceDiscovery()
        self.state = MonitorState()
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self):
        """Start monitoring network."""
        if self._running:
            return
        
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        
        current_devices = await self.discovery.discover_all()
        for device in current_devices:
            self.state.known_macs.add(device.mac_address)
            self.state.active_macs.add(device.mac_address)

    async def stop(self):
        """Stop monitoring."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _monitor_loop(self):
        """Main monitoring loop with error handling and backoff."""
        consecutive_errors = 0
        max_consecutive_errors = 3
        
        while self._running:
            try:
                await self._check_changes()
                consecutive_errors = 0  # Reset on success
                await asyncio.sleep(self.check_interval)
            except asyncio.CancelledError:
                logger.info("Monitor loop cancelled")
                break
            except Exception as e:
                consecutive_errors += 1
                logger.error(f"Monitor error (attempt {consecutive_errors}): {e}", exc_info=True)
                
                if consecutive_errors >= max_consecutive_errors:
                    logger.critical(f"Monitor failed {max_consecutive_errors} times in a row, entering backoff mode")
                    await asyncio.sleep(self.check_interval * 5)  # 5x backoff
                else:
                    await asyncio.sleep(self.check_interval)

    async def _check_changes(self):
        """Check for network changes and emit events."""
        devices = await self.discovery.discover_all()
        current_macs = {d.mac_address for d in devices}
        current_devices = {d.mac_address: d for d in devices}

        new_macs = current_macs - self.state.known_macs
        departed_macs = self.state.known_macs - current_macs
        returned_macs = current_macs & self.state.known_macs - self.state.active_macs
        
        for mac in new_macs:
            await self._handle_connect(mac, current_devices.get(mac))
            
        for mac in departed_macs:
            await self._handle_disconnect(mac)
            
        for mac in returned_macs:
            await self._handle_return(mac, current_devices.get(mac))
        
        self.state.active_macs = current_macs
        for mac in current_macs:
            if mac not in self.state.known_macs:
                self.state.known_macs.add(mac)

    async def _handle_connect(self, mac: str, device: Optional[Device]):
        """Handle new device connection."""
        now = datetime.now()
        
        event = Event(
            device_mac=mac,
            event_type="connect",
            ip_address=device.ip_address if device else None,
            timestamp=now,
            details=f"New device connected: {device.vendor or 'Unknown'}"
        )
        
        await self.db.log_event(event)
        self.state.active_macs.add(mac)
        self.state.known_macs.add(mac)
        
        if device:
            device.connection_state = ConnectionState.CONNECTED
            await self.db.upsert_device(device)
        
        session_id = await self.db.start_session(mac)
        self.state.session_ids[mac] = session_id
        
        if self.on_event:
            self.on_event(event)

    async def _handle_disconnect(self, mac: str):
        """Handle device disconnection."""
        now = datetime.now()
        
        event = Event(
            device_mac=mac,
            event_type="disconnect",
            timestamp=now,
            details="Device disconnected"
        )
        
        await self.db.log_event(event)
        self.state.active_macs.discard(mac)
        
        if mac in self.state.session_ids:
            await self.db.end_session(mac)
            del self.state.session_ids[mac]
        
        device = await self.db.get_device(mac)
        if device:
            device.connection_state = ConnectionState.DISCONNECTED
            await self.db.upsert_device(device)
        
        if self.on_event:
            self.on_event(event)

    async def _handle_return(self, mac: str, device: Optional[Device]):
        """Handle device returning after being disconnected."""
        now = datetime.now()
        
        event = Event(
            device_mac=mac,
            event_type="connect",
            ip_address=device.ip_address if device else None,
            timestamp=now,
            details="Device reconnected"
        )
        
        await self.db.log_event(event)
        self.state.active_macs.add(mac)
        
        if device:
            device.connection_state = ConnectionState.CONNECTED
            await self.db.upsert_device(device)
        
        session_id = await self.db.start_session(mac)
        self.state.session_ids[mac] = session_id
        
        if self.on_event:
            self.on_event(event)

    async def get_current_state(self) -> dict:
        """Get current monitoring state."""
        return {
            "running": self._running,
            "known_devices": len(self.state.known_macs),
            "active_devices": len(self.state.active_macs),
            "active_macs": list(self.state.active_macs)
        }


class TrafficMonitor:
    """Monitors network traffic statistics."""

    def __init__(self, db, sample_interval: int = 60):
        self.db = db
        self.sample_interval = sample_interval
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._last_stats: dict = {}

    async def start(self):
        """Start traffic monitoring."""
        if self._running:
            return
        
        self._running = True
        self._last_stats = await self._get_interface_stats()
        self._task = asyncio.create_task(self._monitor_loop())

    async def stop(self):
        """Stop traffic monitoring."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _monitor_loop(self):
        """Main monitoring loop."""
        while self._running:
            try:
                await asyncio.sleep(self.sample_interval)
                await self._record_stats()
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Traffic monitor error: {e}")

    async def _get_interface_stats(self) -> dict:
        """Get current interface statistics."""
        stats = {}
        try:
            result = subprocess.run(
                ["cat", "/proc/net/dev"],
                capture_output=True, text=True, timeout=5
            )
            
            for line in result.stdout.split("\n")[2:]:
                if ":" in line:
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
        except Exception as e:
            print(f"Error reading interface stats: {e}")
        
        return stats

    async def _record_stats(self):
        """Record traffic statistics."""
        current_stats = await self._get_interface_stats()
        
        for iface, stats in current_stats.items():
            if iface in self._last_stats:
                last = self._last_stats[iface]
                
                rx_bytes = stats["rx_bytes"] - last["rx_bytes"]
                tx_bytes = stats["tx_bytes"] - last["tx_bytes"]
                rx_packets = stats["rx_packets"] - last["rx_packets"]
                tx_packets = stats["tx_packets"] - last["tx_packets"]
                
                from models import TrafficStats
                
                traffic = TrafficStats(
                    device_mac="00:00:00:00:00:00",
                    hour=datetime.now().replace(minute=0, second=0, microsecond=0),
                    bytes_sent=tx_bytes,
                    bytes_received=rx_bytes,
                    packets_sent=tx_packets,
                    packets_received=rx_packets,
                    connections_count=0
                )
                
                await self.db.update_traffic_stats(traffic)
        
        self._last_stats = current_stats
