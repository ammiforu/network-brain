"""
Device classification engine for network intelligence.
Infers device type, OS family, and security posture.
"""
import logging
from typing import Tuple

logger = logging.getLogger('network_brain')


class DeviceClassifier:
    """
    Classify network devices based on multiple signals.
    Signals include: vendor OUI, IP patterns, hostname, open ports, TTL.
    """

    # Device type keywords by vendor
    VENDOR_TYPE_MAP = {
        # Apple devices
        "Apple": "smartphone",  # Default for Apple, refined by other signals
        "iPhone": "smartphone",
        "iPad": "tablet",
        "MacBook": "laptop",
        "iMac": "desktop",
        "Apple Mac": "laptop",
        "AirPort": "network_device",
        
        # Google devices
        "Google": "smartphone",
        "Google Pixel": "smartphone",
        "Google Home": "iot",
        "Android": "smartphone",
        "Chromecast": "iot",
        
        # Microsoft/Windows
        "Microsoft": "desktop",
        "Windows": "desktop",
        "Xbox": "gaming",
        "Surface": "tablet",
        
        # Amazon
        "Amazon": "iot",
        "Echo": "iot",
        "Fire": "tablet",
        "Fire TV": "iot",
        
        # Xiaomi
        "Xiaomi": "smartphone",
        "Redmi": "smartphone",
        "Mi Band": "iot",
        "Mi Home": "iot",
        
        # Samsung
        "Samsung": "smartphone",
        "Galaxy": "smartphone",
        "SmartTV": "tv",
        "Samsung TV": "tv",
        
        # Intel/AMD processors
        "Intel": "laptop",  # Default; could be server
        "AMD": "laptop",
        
        # Raspberry Pi
        "Raspberry": "server",  # Often used as IoT edge device
        
        # Networking equipment
        "Cisco": "network_device",
        "D-Link": "network_device",
        "TP-Link": "network_device",
        "Netgear": "network_device",
        "Linksys": "network_device",
        "ASUS": "network_device",
        "Huawei": "network_device",
        "Ubiquiti": "network_device",
        "Arista": "network_device",
        
        # Printers/Scanners
        "Xerox": "printer",
        "HP": "printer",
        "Epson": "printer",
        "Brother": "printer",
        "Canon": "printer",
        
        # IoT/Smart Home
        "Philips": "iot",
        "Hue": "iot",
        "Belkin": "iot",
        "Nest": "iot",
        "Ecobee": "iot",
        "LIFX": "iot",
        "Lutron": "iot",
        
        # Virtual machines
        "VMware": "server",
        "VirtualBox": "server",
        "Hyper-V": "server",
        "QEMU": "server",
        "Xen": "server",
    }

    OS_SIGNALS = {
        "Apple": "macOS/iOS",
        "Cisco": "IOS/IOS-XE",
        "Juniper": "JunOS",
        "Arista": "EOS",
        "Windows": "Windows",
        "Linux": "Linux",
        "Ubuntu": "Linux",
        "Debian": "Linux",
        "Android": "Android",
    }

    def classify(self, device_data: dict) -> Tuple[str, str, float]:
        """
        Classify device based on available signals.
        
        Signals:
        - vendor (MAC OUI lookup)
        - hostname (from DHCP/mDNS)
        - ip_address (pattern matching)
        - open_ports (if available)
        
        Returns: (device_type, os_family, confidence_score)
        """
        # Handle None or non-dict input
        if device_data is None or not isinstance(device_data, dict):
            return ("unknown", "unknown", 0.0)
        
        vendor = (device_data.get("vendor") or "").strip()
        hostname = (device_data.get("hostname") or "").strip().lower()
        ip_address = (device_data.get("ip_address") or "").strip()
        mac_address = device_data.get("mac_address") or ""
        
        device_type = "unknown"
        os_family = "unknown"
        confidence = 0.5
        
        # Signal 1: Vendor OUI lookup
        if vendor:
            device_type, vendor_confidence = self._classify_by_vendor(vendor)
            confidence = max(confidence, vendor_confidence)
            
            # Infer OS from vendor
            os_family = self._get_os_family(vendor)
        
        # Signal 2: Hostname patterns
        if hostname:
            refined_type, hostname_confidence = self._classify_by_hostname(hostname)
            
            if hostname_confidence > confidence:
                device_type = refined_type
                confidence = hostname_confidence
        
        # Signal 3: IP address patterns (heuristic)
        if ip_address:
            refined_type, ip_confidence = self._classify_by_ip(ip_address)
            
            if ip_confidence > confidence:
                device_type = refined_type
                confidence = ip_confidence
        
        # Signal 4: MAC address patterns (last resort)
        if not device_type or device_type == "unknown":
            device_type, mac_confidence = self._classify_by_mac(mac_address)
            if mac_confidence > 0.3:
                confidence = mac_confidence
        
        # Normalize confidence to 0-1 range
        confidence = min(1.0, max(0.0, confidence))
        
        return device_type, os_family, confidence

    def _classify_by_vendor(self, vendor: str) -> Tuple[str, float]:
        """Classify device primarily by vendor name."""
        vendor_lower = vendor.lower()
        
        # Direct lookup
        for key, device_type in self.VENDOR_TYPE_MAP.items():
            if key.lower() in vendor_lower:
                return device_type, 0.85
        
        # Heuristic: vendor name contains obvious type keywords
        if any(x in vendor_lower for x in ["phone", "mobile", "cellular"]):
            return "smartphone", 0.8
        elif any(x in vendor_lower for x in ["pad", "tablet"]):
            return "tablet", 0.8
        elif any(x in vendor_lower for x in ["laptop", "book", "portable"]):
            return "laptop", 0.8
        elif any(x in vendor_lower for x in ["desktop", "workstation"]):
            return "desktop", 0.8
        elif any(x in vendor_lower for x in ["server"]):
            return "server", 0.8
        elif any(x in vendor_lower for x in ["gateway", "router", "switch", "bridge"]):
            return "network_device", 0.8
        elif any(x in vendor_lower for x in ["camera", "nvr", "dvr"]):
            return "iot", 0.7
        elif any(x in vendor_lower for x in ["tv", "display"]):
            return "tv", 0.8
        elif any(x in vendor_lower for x in ["printer", "scanner", "copier"]):
            return "printer", 0.8
        
        return "unknown", 0.3

    def _classify_by_hostname(self, hostname: str) -> Tuple[str, float]:
        """Classify device by hostname patterns."""
        hostname_lower = hostname.lower()
        
        # Device type keywords in hostname
        patterns = {
            "iphone": "smartphone",
            "ipad": "tablet",
            "macbook": "laptop",
            "imac": "desktop",
            "pixel": "smartphone",
            "galaxy": "smartphone",
            "nexus": "smartphone",
            "oneplus": "smartphone",
            "redmi": "smartphone",
            "poco": "smartphone",
            "laptop": "laptop",
            "desktop": "desktop",
            "server": "server",
            "router": "network_device",
            "gateway": "network_device",
            "switch": "network_device",
            "ap": "network_device",
            "access-point": "network_device",
            "nas": "server",
            "nvr": "iot",
            "dvr": "iot",
            "camera": "iot",
            "printer": "printer",
            "scanner": "iot",
            "xbox": "gaming",
            "playstation": "gaming",
            "ps4": "gaming",
            "ps5": "gaming",
            "switch": "gaming",
            "tv": "tv",
            "smart-tv": "tv",
            "smart_tv": "tv",
            "alexa": "iot",
            "echo": "iot",
            "google-home": "iot",
            "nest": "iot",
            "thermostat": "iot",
            "doorbell": "iot",
            "lock": "iot",
        }
        
        for pattern, device_type in patterns.items():
            if pattern in hostname_lower:
                return device_type, 0.87
        
        return "unknown", 0.2

    def _classify_by_ip(self, ip_address: str) -> Tuple[str, float]:
        """Classify device by IP address heuristics."""
        # Very weak signal, mostly for fallback
        # Could detect reserved ranges, but 192.168/10.0/172.16 are too generic
        return "unknown", 0.1

    def _classify_by_mac(self, mac_address: str) -> Tuple[str, float]:
        """Classify device by MAC address patterns (very weak)."""
        # MAC-based detection is unreliable (easy to spoof)
        # Only use if no other signals available
        return "unknown", 0.1

    def _get_os_family(self, vendor: str) -> str:
        """Infer OS family from vendor."""
        vendor_lower = vendor.lower()
        
        for key, os_family in self.OS_SIGNALS.items():
            if key.lower() in vendor_lower:
                return os_family
        
        return "unknown"
