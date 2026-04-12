"""
DNS query monitoring for network activity tracking.
Logs which domains devices query - shows browsing patterns without capturing data.
"""
import asyncio
import subprocess
import logging
import json
from datetime import datetime
from typing import Optional, Dict, List
from dataclasses import dataclass, asdict

try:
    from .schemas import Device
except Exception:
    from schemas import Device

logger = logging.getLogger('network_brain')


@dataclass
class DNSQuery:
    """Represents a DNS query from a device."""
    timestamp: str
    ip_address: str
    mac_address: Optional[str]
    domain: str
    query_type: str  # A, AAAA, CNAME, etc.
    query_count: int = 1  # How many times queried


class DNSMonitor:
    """Monitors DNS queries to track website access patterns."""

    def __init__(self, db, interface: Optional[str] = None):
        self.db = db
        self.interface = interface or "eth0"
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self.dns_cache: Dict[str, List[DNSQuery]] = {}  # MAC -> list of queries

    async def start(self):
        """Start monitoring DNS queries."""
        if self._running:
            logger.info("DNS monitor already running")
            return
        
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("DNS monitor started")

    async def stop(self):
        """Stop monitoring DNS queries."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("DNS monitor stopped")

    async def _monitor_loop(self):
        """Main monitoring loop for DNS queries."""
        while self._running:
            try:
                await self._capture_dns()
                await asyncio.sleep(5)  # Check every 5 seconds
            except asyncio.CancelledError:
                logger.info("DNS monitor loop cancelled")
                break
            except Exception as e:
                logger.warning(f"DNS monitoring error: {e}")
                await asyncio.sleep(10)

    async def _capture_dns(self):
        """Capture DNS queries using tcpdump or similar."""
        try:
            # Try using tcpdump to capture DNS (port 53)
            result = subprocess.run(
                [
                    "timeout", "4",  # Run for 4 seconds
                    "tcpdump", "-i", self.interface, "-n", "-l",
                    "udp port 53",
                    "-e",  # Include MAC addresses
                    "-A"   # ASCII output
                ],
                capture_output=True,
                text=True,
                timeout=6
            )
            
            if result.stdout:
                self._parse_dns_output(result.stdout)
        except FileNotFoundError:
            logger.debug("tcpdump not available, trying dnsmasq logs")
            await self._read_dnsmasq_logs()
        except subprocess.TimeoutExpired:
            pass  # Normal timeout
        except Exception as e:
            logger.debug(f"DNS capture error: {e}")

    def _parse_dns_output(self, output: str):
        """Parse tcpdump DNS output."""
        try:
            for line in output.split("\n"):
                if not line.strip() or "DNS" not in line:
                    continue
                
                # Extract IP and domain from tcpdump output
                # Format: IP.port > IP.53: queries
                if "queries" in line or "A?" in line or "AAAA?" in line:
                    try:
                        parts = line.split()
                        # Very basic parsing - real implementation would be more robust
                        for part in parts:
                            if part.endswith("?"):
                                domain = part[:-1]
                                logger.debug(f"DNS query: {domain}")
                    except (IndexError, AttributeError):
                        pass
        except Exception as e:
            logger.debug(f"DNS parse error: {e}")

    async def _read_dnsmasq_logs(self):
        """Read DNS queries from dnsmasq logs if available."""
        try:
            result = subprocess.run(
                ["tail", "-n", "50", "/var/log/dnsmasq.log"],
                capture_output=True,
                text=True,
                timeout=2
            )
            
            if result.stdout:
                for line in result.stdout.split("\n"):
                    if "query" in line.lower() or "reply" in line.lower():
                        logger.debug(f"DNS activity: {line[:100]}")
        except Exception:
            pass  # Log file not available

    async def get_device_queries(self, mac_address: str) -> List[Dict]:
        """Get DNS queries for a specific device."""
        if mac_address in self.dns_cache:
            return [asdict(q) for q in self.dns_cache[mac_address]]
        return []

    async def get_top_domains(self, limit: int = 20) -> List[Dict]:
        """Get most queried domains across all devices."""
        domain_counts: Dict[str, int] = {}
        
        for queries in self.dns_cache.values():
            for query in queries:
                domain_counts[query.domain] = domain_counts.get(query.domain, 0) + query.query_count
        
        # Sort by count and return top N
        sorted_domains = sorted(
            domain_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:limit]
        
        return [
            {
                "domain": domain,
                "query_count": count,
                "percentage": round((count / sum(domain_counts.values())) * 100, 2) if domain_counts else 0
            }
            for domain, count in sorted_domains
        ]

    async def log_dns_query(self, ip_address: str, mac_address: str, domain: str, query_type: str = "A"):
        """Log a DNS query to tracking database."""
        try:
            query = DNSQuery(
                timestamp=datetime.now().isoformat(),
                ip_address=ip_address,
                mac_address=mac_address,
                domain=domain,
                query_type=query_type
            )
            
            if mac_address not in self.dns_cache:
                self.dns_cache[mac_address] = []
            
            # Check if domain already exists in cache
            existing = next(
                (q for q in self.dns_cache[mac_address] if q.domain == domain),
                None
            )
            
            if existing:
                existing.query_count += 1
            else:
                self.dns_cache[mac_address].append(query)
            
            logger.debug(f"Logged DNS: {mac_address} -> {domain}")
        except Exception as e:
            logger.error(f"Error logging DNS: {e}")
