"""
Alert engine for Network Brain.
Evaluates alert rules, creates alerts, and sends notifications.
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Dict

logger = logging.getLogger('network_brain')


class AlertRule:
    """Define alert thresholds and triggering conditions."""
    
    def __init__(self, rule_id: str, alert_type: str, title: str, 
                 severity: str = "warning", enabled: bool = True, **conditions):
        self.rule_id = rule_id
        self.alert_type = alert_type
        self.title = title
        self.severity = severity
        self.enabled = enabled
        self.conditions = conditions


class AlertEngine:
    """Evaluate alert rules and manage notifications."""
    
    # Built-in alert rules
    BUILTIN_RULES = [
        AlertRule(
            "offline_device",
            "device_offline",
            "Device offline",
            severity="critical",
            threshold_seconds=300  # 5 minutes
        ),
        AlertRule(
            "high_traffic",
            "high_traffic",
            "High traffic detected",
            severity="warning",
            threshold_bytes=100_000_000  # 100 MB/hour
        ),
        AlertRule(
            "new_device",
            "new_device",
            "New device detected",
            severity="info"
        ),
        AlertRule(
            "device_returned",
            "device_returned",
            "Device reconnected",
            severity="info"
        ),
    ]

    def __init__(self, db, baseline_calc=None):
        self.db = db
        self.baseline_calc = baseline_calc
        self.rules = self.BUILTIN_RULES.copy()
        self.active_alerts = {}  # Track active alerts to avoid duplicates

    def add_rule(self, rule: AlertRule) -> None:
        """Add a custom alert rule."""
        self.rules.append(rule)
        logger.info(f"Added alert rule: {rule.rule_id}")

    async def evaluate_rules(self) -> List[Dict]:
        """Evaluate all active rules and create alerts."""
        new_alerts = []
        
        try:
            devices = await self.db.get_all_devices()
            network_summary = await self.db.get_network_summary()
            
            for device in devices:
                # Check offline rule
                if device.connection_state.value == "disconnected":
                    last_seen = device.last_seen
                    seconds_offline = (datetime.now(timezone.utc) - last_seen).total_seconds()
                    
                    if seconds_offline > 300:  # 5 minutes
                        alert = await self._check_offline_rule(device, seconds_offline)
                        if alert:
                            new_alerts.append(alert)
                
                # Check high traffic rule
                traffic = await self.db.get_traffic_by_hour(hours=1)
                if traffic:
                    recent_traffic = traffic[0]  # Most recent hour
                    if recent_traffic["device_mac"] == device.mac_address:
                        total_bytes = recent_traffic["bytes_sent"] + recent_traffic["bytes_received"]
                        if total_bytes > 100_000_000:  # 100 MB
                            alert = await self._check_high_traffic_rule(device, total_bytes)
                            if alert:
                                new_alerts.append(alert)
                
                # Check baseline anomalies
                if self.baseline_calc:
                    # Get recent traffic for this device
                    history = await self.db.get_device_history(device.mac_address, days=1)
                    traffic_samples = history.get("traffic", [])
                    
                    if traffic_samples:
                        latest = traffic_samples[0]
                        is_anomalous, details = await self.baseline_calc.is_anomalous(
                            device.mac_address,
                            latest.get("bytes_sent", 0),
                            latest.get("bytes_received", 0)
                        )
                        
                        if is_anomalous:
                            alert = await self._check_anomaly_alert(device, details)
                            if alert:
                                new_alerts.append(alert)
            
            logger.info(f"Alert evaluation complete: {len(new_alerts)} new alerts")
            return new_alerts
            
        except Exception as e:
            logger.error(f"Alert evaluation failed: {e}", exc_info=True)
            return []

    async def _check_offline_rule(self, device, seconds_offline: int) -> Dict:
        """Check if device should trigger offline alert."""
        alert_key = f"offline_{device.mac_address}"
        
        # Avoid duplicate alerts for same device
        if alert_key in self.active_alerts:
            return None
        
        alert_id = await self.db.create_alert(
            device.mac_address,
            alert_type="device_offline",
            title=f"Device offline: {device.hostname or device.mac_address}",
            threshold=300,
            current=seconds_offline,
            severity="critical"
        )
        
        self.active_alerts[alert_key] = alert_id
        logger.warning(f"Device {device.mac_address} offline for {seconds_offline}s")
        
        return {
            "alert_id": alert_id,
            "type": "device_offline",
            "device": device.mac_address,
            "severity": "critical"
        }

    async def _check_high_traffic_rule(self, device, bytes_total: int) -> Dict:
        """Check if device should trigger high traffic alert."""
        alert_key = f"high_traffic_{device.mac_address}"
        
        if alert_key in self.active_alerts:
            return None
        
        alert_id = await self.db.create_alert(
            device.mac_address,
            alert_type="high_traffic",
            title=f"High traffic from {device.hostname or device.mac_address}",
            threshold=100_000_000,
            current=bytes_total,
            severity="warning"
        )
        
        self.active_alerts[alert_key] = alert_id
        logger.warning(f"High traffic from {device.mac_address}: {bytes_total / 1_000_000:.1f} MB")
        
        return {
            "alert_id": alert_id,
            "type": "high_traffic",
            "device": device.mac_address,
            "severity": "warning"
        }

    async def _check_anomaly_alert(self, device, details: Dict) -> Dict:
        """Check if anomaly should trigger alert."""
        anomaly_type = details.get("anomaly_type", "unknown")
        alert_key = f"anomaly_{device.mac_address}_{anomaly_type}"
        
        if alert_key in self.active_alerts:
            return None
        
        # Log anomaly in database
        anomaly_id = await self.db.detect_anomaly(
            device.mac_address,
            anomaly_type=anomaly_type,
            severity="warning",
            description=f"Traffic pattern anomaly: {anomaly_type}",
            baseline=details.get("baseline_received"),
            observed=details.get("observed_received")
        )
        
        # Create corresponding alert
        alert_id = await self.db.create_alert(
            device.mac_address,
            alert_type="anomaly",
            title=f"Traffic anomaly from {device.hostname or device.mac_address}",
            threshold=details.get("baseline_received"),
            current=details.get("observed_received"),
            severity="warning"
        )
        
        self.active_alerts[alert_key] = alert_id
        
        return {
            "alert_id": alert_id,
            "anomaly_id": anomaly_id,
            "type": "anomaly",
            "device": device.mac_address,
            "severity": "warning"
        }

    async def resolve_alert(self, alert_id: int) -> None:
        """Mark alert as resolved and remove from active tracking."""
        await self.db.resolve_alert(alert_id)
        
        # Remove from active tracking
        for key, aid in list(self.active_alerts.items()):
            if aid == alert_id:
                del self.active_alerts[key]
                break
        
        logger.info(f"Alert {alert_id} resolved")

    async def acknowledge_alert(self, alert_id: int) -> None:
        """Mark alert as acknowledged."""
        await self.db.acknowledge_alert(alert_id)
        logger.info(f"Alert {alert_id} acknowledged")

    async def send_notification(self, alert: Dict) -> None:
        """
        Send alert notification (syslog only in Phase 1).
        Extended in Phase 3 for email, Slack, etc.
        """
        alert_type = alert.get("type", "unknown")
        severity = alert.get("severity", "info")
        device = alert.get("device", "unknown")
        
        # Log to syslog
        if severity == "critical":
            logger.critical(f"[ALERT] {alert_type} on {device}")
        elif severity == "warning":
            logger.warning(f"[ALERT] {alert_type} on {device}")
        else:
            logger.info(f"[ALERT] {alert_type} on {device}")
