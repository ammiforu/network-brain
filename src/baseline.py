"""
Baseline calculator for network traffic anomaly detection.
Computes normal traffic patterns per device/time/day-of-week.
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

logger = logging.getLogger('network_brain')


class BaselineCalculator:
    """Calculate and manage traffic baselines for anomaly detection."""

    def __init__(self, db):
        self.db = db

    async def update_baselines(self, days: int = 30) -> int:
        """
        Calculate baselines from recent traffic data (default: last 30 days).
        Groups traffic by device, time-of-day, and day-of-week.
        Returns number of baselines updated.
        """
        baselines_updated = 0
        
        try:
            devices = await self.db.get_all_devices()
            
            for device in devices:
                # Get last N days of traffic for this device
                history = await self.db.get_device_history(device.mac_address, days=days)
                traffic = history.get("traffic", [])
                
                if not traffic:
                    continue
                
                # Group traffic by time-of-day and day-of-week
                grouped = self._group_traffic_by_time(traffic)
                
                # Calculate statistics and save baselines
                for (time_of_day, day_type), traffic_samples in grouped.items():
                    if not traffic_samples:
                        continue
                    
                    stats = self._calculate_stats(traffic_samples)
                    await self.db.record_baseline(
                        device.mac_address, time_of_day, day_type, stats
                    )
                    baselines_updated += 1
            
            logger.info(f"Updated {baselines_updated} traffic baselines")
            
        except Exception as e:
            logger.error(f"Failed to update baselines: {e}", exc_info=True)
        
        return baselines_updated

    async def is_anomalous(self, mac: str, bytes_sent: int, bytes_received: int,
                           confidence_threshold: float = 0.8) -> Tuple[bool, dict]:
        """
        Check if current traffic deviates significantly from baseline.
        Returns (is_anomalous, details) tuple.
        
        Anomaly = value deviates > 2 standard deviations from baseline.
        """
        now = datetime.now(timezone.utc)
        time_of_day = self._get_time_of_day(now)
        day_type = self._get_day_type(now)
        
        baseline = await self.db.get_device_baseline(mac, time_of_day, day_type)
        
        if not baseline:
            # No baseline yet; assume normal
            return False, {"reason": "no_baseline"}
        
        details = {
            "time_of_day": time_of_day,
            "day_type": day_type,
            "baseline_sent": baseline.get("avg_bytes_sent"),
            "baseline_received": baseline.get("avg_bytes_received"),
            "observed_sent": bytes_sent,
            "observed_received": bytes_received,
        }
        
        # Check sent traffic
        if baseline.get("avg_bytes_sent") and baseline.get("std_dev_sent"):
            if self._is_outlier(
                bytes_sent,
                baseline["avg_bytes_sent"],
                baseline["std_dev_sent"],
                threshold=2.0
            ):
                details["anomaly_type"] = "high_traffic_sent"
                return True, details
        
        # Check received traffic
        if baseline.get("avg_bytes_received") and baseline.get("std_dev_received"):
            if self._is_outlier(
                bytes_received,
                baseline["avg_bytes_received"],
                baseline["std_dev_received"],
                threshold=2.0
            ):
                details["anomaly_type"] = "high_traffic_received"
                return True, details
        
        return False, details

    def _is_outlier(self, value: float, mean: float, std_dev: float, threshold: float = 2.0) -> bool:
        """Check if value is an outlier (> threshold * std_dev from mean)."""
        if std_dev == 0:
            return abs(value - mean) > 0
        
        z_score = abs((value - mean) / std_dev)
        return z_score > threshold

    def _group_traffic_by_time(self, traffic: list) -> dict:
        """Group traffic samples by (time_of_day, day_of_week)."""
        grouped = {}
        
        for sample in traffic:
            try:
                hour = sample.get("hour")
                if isinstance(hour, str):
                    dt = datetime.fromisoformat(hour)
                else:
                    dt = hour
                
                time_of_day = self._get_time_of_day(dt)
                day_type = self._get_day_type(dt)
                
                key = (time_of_day, day_type)
                if key not in grouped:
                    grouped[key] = []
                
                grouped[key].append({
                    "bytes_sent": sample.get("bytes_sent", 0),
                    "bytes_received": sample.get("bytes_received", 0),
                })
            except Exception as e:
                logger.warning(f"Failed to parse traffic sample: {e}")
                continue
        
        return grouped

    def _calculate_stats(self, samples: list) -> dict:
        """Calculate mean and std_dev for a set of traffic samples."""
        if not samples:
            return {}
        
        sent_values = [s["bytes_sent"] for s in samples if s["bytes_sent"] >= 0]
        received_values = [s["bytes_received"] for s in samples if s["bytes_received"] >= 0]
        
        return {
            "avg_sent": self._mean(sent_values),
            "avg_received": self._mean(received_values),
            "std_dev_sent": self._std_dev(sent_values),
            "std_dev_received": self._std_dev(received_values),
        }

    def _mean(self, values: list) -> float:
        """Calculate arithmetic mean."""
        if not values:
            return 0
        return sum(values) / len(values)

    def _std_dev(self, values: list) -> float:
        """Calculate standard deviation."""
        if len(values) < 2:
            return 0
        
        mean = self._mean(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        return variance ** 0.5

    def _get_time_of_day(self, dt: datetime) -> str:
        """Classify hour into time-of-day bucket."""
        hour = dt.hour
        
        if 6 <= hour < 12:
            return "morning"
        elif 12 <= hour < 17:
            return "afternoon"
        elif 17 <= hour < 21:
            return "evening"
        else:
            return "night"

    def _get_day_type(self, dt: datetime) -> str:
        """Classify day as weekday or weekend."""
        # Monday=0, Sunday=6
        return "weekend" if dt.weekday() >= 5 else "weekday"
