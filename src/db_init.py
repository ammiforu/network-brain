
import asyncio
from src.db import Base, engine
from .models import Device, Event, TrafficStats, ConnectionState, LatencyMetric, BandwidthMetric, RouterHealth, CongestionScore, Diagnosis

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

if __name__ == "__main__":
    asyncio.run(init_db())
