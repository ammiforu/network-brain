"""
Local LLM integration using Ollama for natural language queries about the network.
"""
import asyncio
import json
import logging
from datetime import datetime
from typing import Optional
from dataclasses import dataclass

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False

logger = logging.getLogger('network_brain')


@dataclass
class QueryResult:
    """Result of a natural language query."""
    answer: str
    sources: list[str]
    confidence: float
    query_time_ms: float


class NetworkBrainLLM:
    """Natural language interface to network knowledge using Ollama."""

    SYSTEM_PROMPT = """You are Network Brain, a local AI assistant that knows everything about the user's network.
You have access to network device data, connection history, traffic statistics, and usage patterns.

Key information you have:
- All devices on the network (MAC addresses, IPs, vendors, types)
- When devices connect and disconnect
- Traffic patterns and bandwidth usage
- Device uptime and session history

Be helpful, concise, and informative. If you don't have specific data, say so.
Format your responses in a friendly, conversational way.
Never make up device names or data - only use what you actually have access to.
If a question is about specific device details you don't have, suggest running a discovery scan."""

    def __init__(
        self,
        db,
        model: str = None,
        base_url: str = None
    ):
        from .config import get_config
        
        config = get_config()
        
        self.db = db
        self.model = model or config.ollama.model
        self.base_url = base_url or config.ollama.base_url
        self._available = False
        self._check_availability()

    def _check_availability(self):
        """Check if Ollama is available."""
        if not OLLAMA_AVAILABLE:
            self._available = False
            return
            
        try:
            if OLLAMA_AVAILABLE:
                response = ollama.list()
                self._available = True
        except:
            self._available = False

    @property
    def is_available(self) -> bool:
        """Check if Ollama LLM is available."""
        return self._available

    async def _build_context(self) -> str:
        """Build context string from network knowledge."""
        context_parts = []
        
        context_parts.append("=== CURRENT NETWORK STATE ===")
        summary = await self.db.get_network_summary()
        context_parts.append(f"Total devices known: {summary.get('total_devices', 0)}")
        context_parts.append(f"Currently active: {summary.get('active_devices', 0)}")
        context_parts.append(f"Total sessions recorded: {summary.get('total_sessions', 0)}")
        
        context_parts.append("\n=== DEVICE TYPE BREAKDOWN ===")
        for dtype, count in summary.get("device_type_counts", {}).items():
            context_parts.append(f"- {dtype}: {count}")
        
        context_parts.append("\n=== RECENT EVENTS (last 24h) ===")
        recent_events = await self.db.get_recent_events(hours=24, limit=20)
        for event in recent_events[:10]:
            context_parts.append(
                f"[{event.timestamp.strftime('%Y-%m-%d %H:%M')}] "
                f"{event.event_type}: {event.device_mac[:17]}"
            )
        
        context_parts.append("\n=== ALL DEVICES ===")
        devices = await self.db.get_all_devices()
        for device in devices[:20]:
            status = "ONLINE" if device.connection_state.value == "connected" else "OFFLINE"
            context_parts.append(
                f"- {device.vendor or 'Unknown'} | "
                f"{device.hostname or 'No hostname'} | "
                f"{device.ip_address or 'No IP'} | "
                f"{device.mac_address} | "
                f"{status} | "
                f"Last seen: {device.last_seen.strftime('%Y-%m-%d %H:%M')}"
            )
        
        return "\n".join(context_parts)

    async def _build_traffic_context(self) -> str:
        """Build traffic statistics context."""
        context_parts = []
        
        context_parts.append("\n=== TRAFFIC STATISTICS (last 24h) ===")
        traffic = await self.db.get_traffic_by_hour(hours=24)
        if traffic:
            total_sent = sum(t["bytes_sent"] for t in traffic)
            total_recv = sum(t["bytes_received"] for t in traffic)
            context_parts.append(f"Total sent: {round(total_sent / (1024*1024), 2)} MB")
            context_parts.append(f"Total received: {round(total_recv / (1024*1024), 2)} MB")
            
            context_parts.append("\nHourly breakdown:")
            for t in traffic[-12:]:
                hour = datetime.fromisoformat(t["hour"]).strftime("%H:%M")
                sent_mb = round(t["bytes_sent"] / (1024 * 1024), 2)
                recv_mb = round(t["bytes_received"] / (1024 * 1024), 2)
                context_parts.append(f"  {hour}: ↓{recv_mb}MB ↑{sent_mb}MB")
        
        return "\n".join(context_parts)

    async def query(self, question: str) -> QueryResult:
        """Query the network knowledge base with natural language."""
        import time
        start_time = time.time()
        
        if not self._available:
            return QueryResult(
                answer="Ollama is not available. Please install and start Ollama to enable natural language queries.\n"
                       "Install: `curl -fsSL https://ollama.com/install.sh | sh`\n"
                       "Start server: `ollama serve`\n"
                       "Pull model: `ollama pull llama3.2`",
                sources=["system"],
                confidence=1.0,
                query_time_ms=(time.time() - start_time) * 1000
            )
        
        context = await self._build_context()
        context += await self._build_traffic_context()
        
        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "system", "content": f"\n=== NETWORK DATA ===\n{context}\n=== END DATA ==="},
            {"role": "user", "content": question}
        ]
        
        try:
            response = ollama.chat(
                model=self.model,
                messages=messages,
                options={"temperature": 0.3}
            )
            
            answer = response["message"]["content"]
            
            return QueryResult(
                answer=answer,
                sources=["network_knowledge_base", "traffic_stats"],
                confidence=0.9,
                query_time_ms=(time.time() - start_time) * 1000
            )
            
        except Exception as e:
            return QueryResult(
                answer=f"I encountered an error processing your query: {str(e)}\n\n"
                       f"Make sure Ollama is running with `ollama serve` and "
                       f"the model '{self.model}' is available.",
                sources=["error"],
                confidence=0.0,
                query_time_ms=(time.time() - start_time) * 1000
            )

    async def get_network_summary_text(self) -> str:
        """Get a text summary of the network."""
        if not self._available:
            return "Ollama not available. Using basic summary instead."
        
        result = await self.query(
            "Give me a brief summary of my network: how many devices, "
            "who's online, and any notable activity?"
        )
        return result.answer

    async def explain_device(self, mac: str) -> str:
        """Explain what we know about a specific device."""
        device = await self.db.get_device(mac)
        if not device:
            return f"I don't have any records for device {mac}"
        
        usage = await self.get_device_usage_text(mac)
        return f"### Device: {device.vendor or 'Unknown'} ({mac})\n\n{usage}"

    async def get_device_usage_text(self, mac: str) -> str:
        """Get device usage information."""
        result = await self.query(
            f"Tell me about this device (MAC: {mac}): "
            f"when it connects, how long it stays, how much data it uses?"
        )
        return result.answer
