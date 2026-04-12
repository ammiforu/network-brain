"""
Network device discovery using ARP scanning and MAC vendor lookup.
"""
import asyncio
import subprocess
import re
import json
import logging
from datetime import datetime
from typing import Optional
try:
    from .schemas import Device, DeviceType, ConnectionState
except Exception:
    # Allow running discovery as a script or package depending on context
    from schemas import Device, DeviceType, ConnectionState

import aiohttp
from mac_vendor_lookup import MacLookup
import time

logger = logging.getLogger('network_brain')

class MACVendorDB:
    """MAC vendor database for device vendor identification."""
    
    # Local MAC vendor prefixes for common devices
    LOCAL_VENDORS = {
        "ba:b8:f2": "BEL Limited",
        "d4:ab:61": "Technicolor",
        "ba:af:56": "GIGA-BYTE",
        "78:b6:fe": "TP-LINK",
        "e0:9d:13": "GIGA-BYTE",
        "94:83:c4": "Apple",
        "f4:4e:e3": "Apple",
        "ba:e8:67": "Apple",
        "6c:1f:f7": "Apple",
        "d0:c2:4e": "Chromebook/Google"
    }

    def __init__(self):
        self.mac_lookup = None
        try:
            self.mac_lookup = MacLookup()
            logger.debug("MacLookup initialized successfully")
        except Exception as e:
            logger.warning(f"Failed to initialize MacLookup: {e}")

    def lookup(self, mac: str) -> Optional[str]:
        """Look up vendor from MAC address."""
        if not mac:
            return None
            
        mac_clean = mac.lower().replace("-", ":")
        
        # Check local manual entries first
        prefix = mac_clean[:8]  # "XX:XX:XX"
        if prefix in self.LOCAL_VENDORS:
            return self.LOCAL_VENDORS[prefix]
        
        # Try 3-octet prefix
        prefix3 = ":".join(mac_clean.split(":")[:3])
        if prefix3 in self.LOCAL_VENDORS:
            return self.LOCAL_VENDORS[prefix3]
        
        # Try library lookup if available
        if self.mac_lookup:
            try:
                vendor = self.mac_lookup.lookup(mac_clean)
                return vendor if vendor and vendor != "Unknown" else None
            except Exception:
                pass
        
        return None
    
    async def lookup_online(self, mac: str, cache: dict = None) -> Optional[str]:
        """Look up vendor with caching."""
        if cache is None:
            cache = {}
        
        mac_clean = mac.lower().replace("-", ":")
        
        # Check cache first
        if mac_clean in cache:
            return cache[mac_clean]
        
        # Use synchronous lookup
        result = self.lookup(mac)
        cache[mac_clean] = result
        return result


class DeviceDiscovery:
    """Discovers devices on the local network."""

    def __init__(self, interface: Optional[str] = None):
        self.interface = interface or self._get_default_interface()
        self.vendor_db = MACVendorDB()
        self.vendor_cache = {}  # Cache for MAC vendor lookups

    def _get_default_interface(self) -> str:
        """Get default network interface."""
        try:
            result = subprocess.run(
                ["ip", "route", "get", "8.8.8.8"],
                capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.split("\n"):
                if "dev" in line:
                    parts = line.split("dev")
                    if len(parts) > 1:
                        return parts[1].strip().split()[0]
        except:
            pass
        return "eth0"

    def _parse_mac(self, mac: str) -> str:
        """Normalize MAC address format."""
        mac = mac.lower().replace("-", ":")
        parts = mac.split(":")
        if len(parts) == 6 and all(len(p) == 2 for p in parts):
            return ":".join(parts)
        return mac

    async def scan_arp(self) -> list['Device']:
        """Scan ARP table for active devices."""
        devices = []
        
        try:
            result = subprocess.run(
                ["ip", "neigh", "show"],
                capture_output=True, text=True, timeout=10
            )
            
            for line in result.stdout.strip().split("\n"):
                if not line or "FAILED" in line:
                    continue
                
                parts = line.split()
                if len(parts) < 4:
                    continue
                
                ip = parts[0]
                mac = None
                state = "unknown"
                
                for i, part in enumerate(parts):
                    if part.lower() == "lladdr":
                        mac = self._parse_mac(parts[i + 1])
                    if "REACHABLE" in part or "STALE" in part:
                        state = "connected"
                    elif "DELAY" in part or "PROBE" in part:
                        state = "connected"
                
                if mac and mac != "00:00:00:00:00:00":
                    # Use vendor lookup with caching
                    vendor = await self.vendor_db.lookup_online(mac, self.vendor_cache)
                    device_type = self._infer_device_type(vendor, mac)
                    
                    device = Device(
                        mac_address=mac,
                        ip_address=ip,
                        vendor=vendor,
                        device_type=device_type,
                        last_seen=datetime.now(),
                        connection_state=ConnectionState(state)
                    )
                    devices.append(device)
                    
        except subprocess.TimeoutExpired:
            logger.warning("ARP scan timeout")
        except Exception as e:
            logger.error(f"ARP scan error: {e}", exc_info=True)
        
        return devices

    async def scan_arp_scan(self) -> list['Device']:
        """Scan network using arp-scan if available."""
        # NOTE: Disabled for development - arp-scan requires sudo which can block startup
        # To enable: configure sudo to allow arp-scan without password, or run as root
        logger.debug("arp-scan disabled - requires sudo permissions")
        return []

    def _is_valid_mac(self, mac: str) -> bool:
        """Check if string is a valid MAC address."""
        pattern = r"^[0-9a-f]{2}[:\-][0-9a-f]{2}[:\-][0-9a-f]{2}[:\-][0-9a-f]{2}[:\-][0-9a-f]{2}[:\-][0-9a-f]{2}$"
        return bool(re.match(pattern, mac.lower().replace("-", ":")))

    def _infer_device_type(self, vendor: Optional[str], mac: str) -> 'DeviceType':
        """Infer device type from vendor and MAC."""
        if not vendor:
            return DeviceType.UNKNOWN
            
        vendor_lower = vendor.lower()
        mac_lower = mac.lower()
        
        if any(x in vendor_lower for x in ["apple", "iphone", "ipad"]):
            return DeviceType.PHONE
        elif any(x in vendor_lower for x in ["raspberry", "rpi"]):
            return DeviceType.SERVER
        elif any(x in vendor_lower for x in ["dell", "hp", "lenovo", "acer", "asus"]):
            return DeviceType.LAPTOP
        elif any(x in vendor_lower for x in ["samsung", "lg", "sony", "xiaomi", "oneplus"]):
            return DeviceType.PHONE
        elif any(x in vendor_lower for x in ["intel", "realtek"]):
            return DeviceType.DESKTOP
        elif any(x in vendor_lower for x in ["vmware", "virtualbox", "microsoft", "parallels"]):
            return DeviceType.SERVER
        
        return DeviceType.UNKNOWN

    async def discover_all(self) -> list['Device']:
        """Run all discovery methods and merge results."""
        from .device_classifier import DeviceClassifier
        
        devices_dict = {}
        classifier = DeviceClassifier()
        
        arp_devices = await self.scan_arp()
        for device in arp_devices:
            devices_dict[device.mac_address] = device
        
        try:
            arp_scan_devices = await self.scan_arp_scan()
            for device in arp_scan_devices:
                if device.mac_address in devices_dict:
                    existing = devices_dict[device.mac_address]
                    if not existing.hostname and device.hostname:
                        existing.hostname = device.hostname
                    if not existing.vendor and device.vendor:
                        existing.vendor = device.vendor
                else:
                    devices_dict[device.mac_address] = device
        except Exception as e:
            logger.warning(f"arp-scan discovery failed (optional): {e}")
        
        # Enhance device classification using classifier
        for device in devices_dict.values():
            device_type, os_family, confidence = classifier.classify({
                "vendor": device.vendor,
                "hostname": device.hostname,
                "ip_address": device.ip_address,
                "mac_address": device.mac_address,
            })
            
            # Update device type if classifier has higher confidence
            if confidence > 0.6:
                device.device_type = DeviceType(device_type)
        
        return list(devices_dict.values())
