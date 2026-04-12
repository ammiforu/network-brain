
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, JSON
from sqlalchemy.dialects.postgresql import INET
from .base import Base
import datetime
from enum import Enum

class TrafficStats(Base):
    __tablename__ = "traffic_stats"
    id = Column(Integer, primary_key=True, index=True)
    device_mac = Column(String, nullable=False)
    hour = Column(DateTime, nullable=False)
    bytes_sent = Column(Integer, default=0)
    bytes_received = Column(Integer, default=0)
    packets_sent = Column(Integer, default=0)
    packets_received = Column(Integer, default=0)
    connections_count = Column(Integer, default=0)

class ConnectionState(Enum):
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    UNKNOWN = "unknown"

class Event(Base):
    __tablename__ = "events"
    id = Column(Integer, primary_key=True, index=True)
    device_mac = Column(String, nullable=False)
    event_type = Column(String, nullable=False)
    ip_address = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    details = Column(String, nullable=True)

class Device(Base):
    __tablename__ = "devices"
    id = Column(Integer, primary_key=True, index=True)
    mac_address = Column(String, unique=True, index=True, nullable=False)
    ip_address = Column(INET, nullable=True)
    hostname = Column(String, nullable=True)
    vendor = Column(String, nullable=True)
    os = Column(String, nullable=True)
    open_ports = Column(JSON, nullable=True)
    first_seen = Column(DateTime, default=datetime.datetime.utcnow)
    last_seen = Column(DateTime, default=datetime.datetime.utcnow)
    is_active = Column(Boolean, default=True)

class LatencyMetric(Base):
    __tablename__ = "latency_metrics"
    id = Column(Integer, primary_key=True, index=True)
    target = Column(String, nullable=False)
    avg_latency = Column(Float)
    jitter = Column(Float)
    packet_loss = Column(Float)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

class BandwidthMetric(Base):
    __tablename__ = "bandwidth_metrics"
    id = Column(Integer, primary_key=True, index=True)
    iface = Column(String, nullable=False)
    rx_bytes = Column(Float)
    tx_bytes = Column(Float)
    utilization_pct = Column(Float)
    top_device = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

class RouterHealth(Base):
    __tablename__ = "router_health"
    id = Column(Integer, primary_key=True, index=True)
    router = Column(String, nullable=False)
    cpu = Column(Float)
    memory = Column(Float)
    sessions = Column(Integer, nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

class CongestionScore(Base):
    __tablename__ = "congestion_scores"
    id = Column(Integer, primary_key=True, index=True)
    score = Column(Float)
    state = Column(String)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

class Diagnosis(Base):
    __tablename__ = "diagnosis"
    id = Column(Integer, primary_key=True, index=True)
    summary = Column(String)
    root_cause = Column(String)
    confidence = Column(Float)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
