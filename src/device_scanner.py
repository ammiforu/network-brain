
import argparse
import asyncio
import nmap
from sqlalchemy.ext.asyncio import AsyncSession
import datetime
import os
import sys
from dotenv import load_dotenv
from types import SimpleNamespace
import json

# Robust imports: prefer package imports when running as a module, fall back to local imports when running from src/ directory
try:
    from src.schemas import Device
    from src.db import Database
except Exception:
    try:
        from models import Device
        from db import Database
    except Exception:
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
        from models import Device
        from db import Database
class DeviceScanner:
    def __init__(self, network_cidr: str):
        self.network_cidr = network_cidr
        self.nm = nmap.PortScanner()

    async def scan(self):
        loop = asyncio.get_event_loop()
        # nmap scan is blocking, run in executor
        result = await loop.run_in_executor(None, self.nm.scan, self.network_cidr, '-O -T4')
        return result

    async def mock_scan(self):
        """Produce a deterministic mock scan result for local testing."""
        scan = {
            "scan": {
                "192.168.8.10": {
                    "addresses": {"ipv4": "192.168.8.10", "mac": "b8:27:eb:12:34:56"},
                    "hostnames": [{"name": "raspberrypi"}],
                    "vendor": {"b8:27:eb:12:34:56": "Raspberry Pi"},
                    "osmatch": [{"name": "Raspbian"}],
                    "tcp": {22: {}, 80: {}}
                },
                "192.168.8.20": {
                    "addresses": {"ipv4": "192.168.8.20", "mac": "f4:5f:d8:11:22:33"},
                    "hostnames": [{"name": "phone-xy"}],
                    "vendor": {"f4:5f:d8:11:22:33": "Google"},
                    "osmatch": [{"name": "Android"}],
                    "tcp": {443: {}}
                }
            }
        }
        return scan

    async def save_scan(self, scan_result):
        # Try to connect to Database; if unavailable, write scan to disk for later ingestion.
        db = None
        dsn = os.getenv("DATABASE_DSN")
        if dsn:
            try:
                db = Database(dsn)
                await db.connect()
            except Exception as e:
                db = None
                print(f"DB unavailable, will save scan to disk: {e}")

        scans = []
        for ip, data in scan_result.get('scan', {}).items():
            mac = data.get('addresses', {}).get('mac')
            hostname = data.get('hostnames', [{}])[0].get('name')
            vendor = data.get('vendor', {}).get(mac)
            os_name = data.get('osmatch', [{}])[0].get('name')
            open_ports = [p for p in data.get('tcp', {})]
            now = datetime.datetime.now(datetime.timezone.utc)

            # Build a simple object with expected attributes for db.upsert_device
            class _EnumLike:
                def __init__(self, v):
                    self.value = v

            device_obj = SimpleNamespace(
                mac_address=(mac or ip),
                ip_address=ip,
                hostname=hostname,
                vendor=vendor,
                os=os_name,
                open_ports=open_ports,
                first_seen=now,
                last_seen=now,
                device_type=_EnumLike('unknown'),
                connection_state=_EnumLike('unknown'),
                is_trusted=False,
                notes=None,
                total_sessions=0,
                total_uptime_seconds=0,
                is_active=True
            )

            if db:
                try:
                    await db.upsert_device(device_obj)
                except Exception as e:
                    print(f"DB upsert failed for {device_obj.mac_address}: {e}")
            else:
                scans.append({
                    "mac": device_obj.mac_address,
                    "ip": device_obj.ip_address,
                    "hostname": device_obj.hostname,
                    "vendor": device_obj.vendor,
                    "os": device_obj.os,
                    "open_ports": device_obj.open_ports,
                    "first_seen": device_obj.first_seen.isoformat(),
                })

        if not db:
            out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'scans'))
            os.makedirs(out_dir, exist_ok=True)
            fname = os.path.join(out_dir, f"scan_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json")
            with open(fname, 'w') as f:
                json.dump(scans, f, indent=2)

        if db:
            await db.close()

    async def upsert_device(self, session: AsyncSession, device: Device):
        existing = await session.execute(
            Device.__table__.select().where(Device.mac_address == device.mac_address)
        )
        row = existing.first()
        if row:
            await session.execute(
                Device.__table__.update().where(Device.mac_address == device.mac_address).values(
                    ip_address=device.ip_address,
                    hostname=device.hostname,
                    vendor=device.vendor,
                    os=device.os,
                    open_ports=device.open_ports,
                    last_seen=device.last_seen,
                    is_active=True
                )
            )
        else:
            session.add(device)

async def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description='Device scanner for Network Brain')
    parser.add_argument('--mock', action='store_true', help='Use mock discovery data (no network required)')
    parser.add_argument('--cidr', default=os.getenv("LAN_CIDR", "192.168.8.0/24"), help='Network CIDR to scan')
    args = parser.parse_args()

    scanner = DeviceScanner(args.cidr)
    if args.mock:
        print("Running mock scan...")
        result = await scanner.mock_scan()
    else:
        result = await scanner.scan()
    await scanner.save_scan(result)

if __name__ == "__main__":
    asyncio.run(main())
