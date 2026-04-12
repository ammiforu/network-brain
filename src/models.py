"""
Data models for Network Brain.
"""
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class DeviceType(str, Enum):
    UNKNOWN = "unknown"
    LAPTOP = "laptop"
    PHONE = "phone"
    TABLET = "tablet"
    DESKTOP = "desktop"
    SERVER = "server"
    IOT = "iot"
    NETWORK_DEVICE = "network_device"
    GAMING = "gaming"
    TV = "tv"
    PRINTER = "printer"


class ConnectionState(str, Enum):
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    UNKNOWN = "unknown"


class Device(BaseModel):
    """Represents a network device."""
    mac_address: str = Field(..., description="MAC address (primary key)")
    ip_address: Optional[str] = Field(None, description="Current/last known IP")
    hostname: Optional[str] = Field(None, description="Device hostname from DHCP/DNS")
    vendor: Optional[str] = Field(None, description="Manufacturer from MAC OUI lookup")
    device_type: DeviceType = Field(default=DeviceType.UNKNOWN)
    first_seen: datetime = Field(default_factory=datetime.now)
    last_seen: datetime = Field(default_factory=datetime.now)
    connection_state: ConnectionState = Field(default=ConnectionState.UNKNOWN)
    is_trusted: bool = Field(default=False)
    notes: Optional[str] = None
    total_sessions: int = Field(default=0)
    total_uptime_seconds: int = Field(default=0)

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class Event(BaseModel):
    """Represents a network event (connect/disconnect/activity)."""
    id: Optional[int] = None
    device_mac: str
    event_type: str  # connect, disconnect, traffic_spike, new_device
    ip_address: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)
    details: Optional[str] = None

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class Session(BaseModel):
    """Represents a device connection session."""
    id: Optional[int] = None
    device_mac: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    bytes_sent: int = 0
    bytes_received: int = 0

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}



class TrafficStatsData(BaseModel):
    """Hourly traffic statistics per device."""
    device_mac: str
    hour: datetime
    bytes_sent: int = 0
    bytes_received: int = 0
    packets_sent: int = 0
    packets_received: int = 0
    connections_count: int = 0


class NetworkSnapshot(BaseModel):
    """Current state of the network."""
    timestamp: datetime
    devices: list[Device]
    total_devices: int
    active_devices: int
    total_traffic_mb: float
