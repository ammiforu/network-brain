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


logger = logging.getLogger('network_brain')

class MACVendorDB:
    """Local MAC vendor database for quick lookups."""
    
    VENDORS = {
        "00:1a:2b": "ASUSTek",
        "00:1c:b3": "Apple",
        "00:50:56": "VMware",
        "08:00:27": "VirtualBox",
        "00:15:5d": "Hyper-V",
        "00:1c:42": "Parallels",
        "b8:27:eb": "Raspberry Pi",
        "dc:a6:32": "Raspberry Pi",
        "e4:5f:01": "Raspberry Pi",
        "ec:b5:fa": "Apple",
        "f0:18:98": "Apple",
        "3c:22:fb": "Apple",
        "a4:83:e7": "Apple",
        "f8:1e:df": "Apple",
        "b4:f0:ab": "Apple",
        "64:20:0c": "Apple",
        "a8:5c:2c": "Apple",
        "34:c0:59": "HP",
        "00:21:5a": "HP",
        "00:1e:68": "Quanta",
        "c8:3d:d4": "Xiaomi",
        "74:51:ba": "Xiaomi",
        "34:80:b3": "Xiaomi",
        "f8:a4:5f": "Xiaomi",
        "58:44:98": "Xiaomi",
        "04:cf:8c": "Xiaomi",
        "98:fa:e3": "Xiaomi",
        "20:f3:a3": "Google",
        "3c:5a:b4": "Google",
        "54:60:09": "Google",
        "f4:f5:d8": "Google",
        "94:eb:2c": "Google",
        "18:d6:c7": "Google",
        "64:16:66": "Belkin",
        "b4:75:0e": "Belkin",
        "94:10:3e": "Belkin",
        "ec:1a:59": "Belkin",
        "08:86:3b": "Belkin",
        "00:22:75": "D-Link",
        "1c:af:f7": "D-Link",
        "28:10:7b": "D-Link",
        "00:1e:58": "D-Link",
        "14:d6:4d": "D-Link",
        "00:24:01": "D-Link",
        "00:1b:21": "Intel",
        "00:1e:67": "Intel",
        "00:1f:3b": "Intel",
        "00:20:e0": "Intel",
        "00:22:fa": "Intel",
        "00:24:d7": "Intel",
        "00:26:c6": "Intel",
        "3c:97:0e": "Intel",
        "60:67:20": "Intel",
        "68:05:ca": "Intel",
        "74:e5:43": "Intel",
        "78:92:9c": "Intel",
        "80:86:f2": "Intel",
        "84:3a:4b": "Intel",
        "88:53:95": "Intel",
        "8c:a9:82": "Intel",
        "98:4f:ee": "Intel",
        "9c:4f:da": "Intel",
        "a0:36:9f": "Intel",
        "a4:02:b9": "Intel",
        "a4:34:d9": "Intel",
        "a4:4e:31": "Intel",
        "ac:7b:a1": "Intel",
        "b4:96:91": "Intel",
        "b4:b6:76": "Intel",
        "b8:08:cf": "Intel",
        "c8:1f:66": "Intel",
        "c8:f7:50": "Intel",
        "d4:3b:04": "Intel",
        "d4:c9:ef": "Intel",
        "dc:53:60": "Intel",
        "e8:b1:fc": "Intel",
        "f4:06:69": "Intel",
        "f8:16:54": "Intel",
        "f8:34:41": "Intel",
        "fc:f8:ae": "Intel",
        "00:0d:56": "Dell",
        "00:12:3f": "Dell",
        "00:14:22": "Dell",
        "00:15:c5": "Dell",
        "00:16:f1": "Dell",
        "00:18:8b": "Dell",
        "00:19:b9": "Dell",
        "00:1a:a0": "Dell",
        "00:1c:23": "Dell",
        "00:1d:09": "Dell",
        "00:1e:4f": "Dell",
        "00:1e:c9": "Dell",
        "00:21:70": "Dell",
        "00:21:9b": "Dell",
        "00:22:19": "Dell",
        "00:23:ae": "Dell",
        "00:24:e8": "Dell",
        "00:25:64": "Dell",
        "00:26:b9": "Dell",
        "14:18:77": "Dell",
        "14:b3:1f": "Dell",
        "14:fe:b5": "Dell",
        "18:03:73": "Dell",
        "18:66:da": "Dell",
        "18:a9:9b": "Dell",
        "18:db:f2": "Dell",
        "20:47:47": "Dell",
        "24:6e:96": "Dell",
        "24:b6:fd": "Dell",
        "28:f1:0e": "Dell",
        "34:17:eb": "Dell",
        "34:e6:d7": "Dell",
        "38:2c:4a": "Dell",
        "3c:d9:2b": "Dell",
        "44:a8:42": "Dell",
        "50:9a:4c": "Dell",
        "54:9f:35": "Dell",
        "5c:26:0a": "Dell",
        "5c:f9:dd": "Dell",
        "64:00:6a": "Dell",
        "74:86:7a": "Dell",
        "74:e6:e2": "Dell",
        "78:2b:cb": "Dell",
        "78:45:c4": "Dell",
        "80:18:44": "Dell",
        "84:2b:2b": "Dell",
        "84:7b:eb": "Dell",
        "90:b1:1c": "Dell",
        "98:90:96": "Dell",
        "98:fc:11": "Dell",
        "a4:1f:72": "Dell",
        "a4:ba:db": "Dell",
        "ac:22:0b": "Dell",
        "b0:83:fe": "Dell",
        "b4:e1:0f": "Dell",
        "b8:2a:72": "Dell",
        "b8:ca:3a": "Dell",
        "bc:30:5b": "Dell",
        "d0:67:e5": "Dell",
        "d4:81:d7": "Dell",
        "d4:be:d9": "Dell",
        "e0:db:55": "Dell",
        "ec:f4:bb": "Dell",
        "f0:1f:af": "Dell",
        "f4:8e:38": "Dell",
        "f8:b1:56": "Dell",
        "f8:bc:12": "Dell",
        "f8:ca:b8": "Dell",
        "f8:db:88": "Dell",
        "fc:f8:ae": "Dell",
        "00:17:88": "Philips Hue",
        "d0:73:d5": "Philips Hue",
        "00:1a:79": "TCL",
        "50:32:37": "Samsung",
        "5c:0a:5b": "Samsung",
        "94:35:0a": "Samsung",
        "7c:bb:8a": "Samsung",
        "cc:6e:a4": "Samsung",
        "d8:31:34": "Samsung",
        "10:f1:f2": "Samsung",
        "94:65:2d": "OnePlus",
        "94:10:3e": "Belkin",
        "94:35:0a": "Samsung",
        "3c:5a:b4": "Google",
        "10:1c:0c": "iRobot",
        "00:17:88": "Signify",
        "ac:cf:85": "ESP32",
        "24:0a:c4": "ESP32",
        "24:6f:28": "ESP8266",
        "bc:dd:c2": "ESP8266",
    }

    @classmethod
    def lookup(cls, mac: str) -> Optional[str]:
        """Look up vendor from MAC address prefix."""
        mac_clean = mac.lower().replace("-", ":")
        prefix = ":".join(mac_clean.split(":")[:3])
        return cls.VENDORS.get(prefix)


class DeviceDiscovery:
    """Discovers devices on the local network."""

    def __init__(self, interface: Optional[str] = None):
        self.interface = interface or self._get_default_interface()
        self.vendor_db = MACVendorDB()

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
                    vendor = self.vendor_db.lookup(mac)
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
        devices = []
        
        try:
            result = subprocess.run(
                ["sudo", "arp-scan", "--localnet"],
                capture_output=True, text=True, timeout=30
            )
            
            for line in result.stdout.split("\n"):
                parts = line.strip().split("\t")
                if len(parts) >= 2 and self._is_valid_mac(parts[0]):
                    mac = self._parse_mac(parts[0])
                    ip = parts[1] if len(parts) > 1 else None
                    hostname = parts[2] if len(parts) > 2 else None
                    vendor = self.vendor_db.lookup(mac)
                    device_type = self._infer_device_type(vendor, mac)
                    
                    device = Device(
                        mac_address=mac,
                        ip_address=ip,
                        hostname=hostname,
                        vendor=vendor,
                        device_type=device_type,
                        last_seen=datetime.now(),
                        connection_state=ConnectionState.CONNECTED
                    )
                    devices.append(device)
                    
        except FileNotFoundError:
            print("arp-scan not installed")
        except Exception as e:
            print(f"arp-scan error: {e}")
        
        return devices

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
