"""
Network traffic monitoring for bandwidth and protocol analysis.
Tracks data usage per device without capturing packet content.
"""
import asyncio
import subprocess
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List
from dataclasses import dataclass, asdict

logger = logging.getLogger('network_brain')


@dataclass
class TrafficStats:
    """Traffic statistics for a device."""
    mac_address: str
    ip_address: Optional[str]
    bytes_sent: int = 0
    bytes_received: int = 0
    packets_sent: int = 0
    packets_received: int = 0
    timestamp: str = ""
    
    @property
    def total_bytes(self) -> int:
        return self.bytes_sent + self.bytes_received
    
    @property
    def total_packets(self) -> int:
        return self.packets_sent + self.packets_received


class TrafficMonitor:
    """Monitors network traffic per device."""

    def __init__(self, db, interface: Optional[str] = None):
        self.db = db
        self.interface = interface or "eth0"
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self.traffic_stats: Dict[str, TrafficStats] = {}  # MAC -> stats

    async def start(self):
        """Start traffic monitoring."""
        if self._running:
            logger.info("Traffic monitor already running")
            return
        
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("Traffic monitor started")

    async def stop(self):
        """Stop traffic monitoring."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Traffic monitor stopped")

    async def _monitor_loop(self):
        """Main monitoring loop."""
        while self._running:
            try:
                await self._update_traffic()
                await asyncio.sleep(10)  # Update every 10 seconds
            except asyncio.CancelledError:
                logger.info("Traffic monitor loop cancelled")
                break
            except Exception as e:
                logger.warning(f"Traffic monitoring error: {e}")
                await asyncio.sleep(10)

    async def _update_traffic(self):
        """Update traffic statistics from arp-scan or iftop."""
        try:
            # Try using nethogs for per-process traffic
            await self._read_nethogs()
        except Exception:
            # Fallback to parsing arp-scan output
            await self._parse_arp_traffic()

    async def _read_nethogs(self):
        """Read traffic data from nethogs (requires sudo)."""
        try:
            result = subprocess.run(
                ["sudo", "nethogs", "-b", "-c", "1", self.interface],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.stdout:
                self._parse_nethogs_output(result.stdout)
        except (FileNotFoundError, subprocess.TimeoutExpired, PermissionError):
            pass

    def _parse_nethogs_output(self, output: str):
        """Parse nethogs output for traffic statistics."""
        try:
            for line in output.split("\n"):
                if not line.strip() or line.startswith("Refreshing"):
                    continue
                
                # nethogs output format: PID USER PROGRAM DEV SENT RECEIVED
                parts = line.split()
                if len(parts) >= 5:
                    try:
                        sent = self._parse_bytes(parts[-2])
                        received = self._parse_bytes(parts[-1])
                        
                        if sent > 0 or received > 0:
                            logger.debug(f"Traffic: sent={sent} recv={received}")
                    except (ValueError, IndexError):
                        pass
        except Exception as e:
            logger.debug(f"nethogs parse error: {e}")

    async def _parse_arp_traffic(self):
        """Parse traffic data from arp-scan."""
        try:
            result = subprocess.run(
                ["sudo", "arp-scan", "-l", "--interface", self.interface],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            # arp-scan doesn't provide bandwidth info, but we can count packets
            if result.stdout:
                logger.debug("ARP scan response received")
        except Exception:
            pass

    @staticmethod
    def _parse_bytes(value: str) -> int:
        """Parse byte value with units (B, KB, MB, GB)."""
        if not value:
            return 0
        
        value = value.strip().upper()
        multipliers = {
            'B': 1,
            'KB': 1024,
            'MB': 1024 * 1024,
            'GB': 1024 * 1024 * 1024
        }
        
        for unit, mult in multipliers.items():
            if unit in value:
                try:
                    num = float(value.replace(unit, "").strip())
                    return int(num * mult)
                except ValueError:
                    return 0
        
        try:
            return int(float(value))
        except ValueError:
            return 0

    async def record_traffic(self, mac_address: str, ip_address: str, bytes_sent: int, bytes_received: int):
        """Record traffic statistics for a device."""
        try:
            if mac_address not in self.traffic_stats:
                self.traffic_stats[mac_address] = TrafficStats(
                    mac_address=mac_address,
                    ip_address=ip_address,
                    timestamp=datetime.now().isoformat()
                )
            
            stats = self.traffic_stats[mac_address]
            stats.bytes_sent += bytes_sent
            stats.bytes_received += bytes_received
            stats.timestamp = datetime.now().isoformat()
            
            logger.debug(f"Traffic recorded for {mac_address}: {bytes_sent + bytes_received} bytes")
        except Exception as e:
            logger.error(f"Error recording traffic: {e}")

    async def get_device_traffic(self, mac_address: str) -> Optional[Dict]:
        """Get traffic statistics for a device."""
        if mac_address in self.traffic_stats:
            stats = self.traffic_stats[mac_address]
            return {
                "mac_address": stats.mac_address,
                "ip_address": stats.ip_address,
                "bytes_sent": stats.bytes_sent,
                "bytes_received": stats.bytes_received,
                "total_bytes": stats.total_bytes,
                "packets_sent": stats.packets_sent,
                "packets_received": stats.packets_received,
                "total_packets": stats.total_packets,
                "timestamp": stats.timestamp
            }
        return None

    async def get_top_talkers(self, limit: int = 10) -> List[Dict]:
        """Get devices using the most bandwidth."""
        sorted_devices = sorted(
            self.traffic_stats.values(),
            key=lambda x: x.total_bytes,
            reverse=True
        )[:limit]
        
        return [
            {
                "mac_address": stats.mac_address,
                "ip_address": stats.ip_address,
                "bytes_sent": stats.bytes_sent,
                "bytes_received": stats.bytes_received,
                "total_bytes": stats.total_bytes,
                "mb_sent": round(stats.bytes_sent / (1024*1024), 2),
                "mb_received": round(stats.bytes_received / (1024*1024), 2),
                "mb_total": round(stats.total_bytes / (1024*1024), 2)
            }
            for stats in sorted_devices
        ]

    async def reset_stats(self):
        """Reset all traffic statistics."""
        self.traffic_stats.clear()
        logger.info("Traffic statistics reset")
