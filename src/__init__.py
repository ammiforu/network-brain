"""
Network Brain - A local AI that learns your network topology, device connections, and usage patterns.
"""
__version__ = "0.1.0"

from .discovery import DeviceDiscovery

def get_event_monitor():
    from .monitor import EventMonitor
    return EventMonitor
from .analyzer import UsageAnalyzer
from .llm import NetworkBrainLLM

__all__ = [
    "Database",
    "DeviceDiscovery", 
    "EventMonitor",
    "UsageAnalyzer",
    "NetworkBrainLLM",
    "Device",
    "Event",
    "Session",
    "TrafficStats",
]
