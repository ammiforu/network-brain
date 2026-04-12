"""
Configuration management for Network Brain.
Loads configuration from environment variables and YAML files.
"""
import os
from pathlib import Path
from typing import Optional
import yaml
from dataclasses import dataclass, field
from dotenv import load_dotenv

# Load environment variables from .env file
project_root = Path(__file__).parent.parent
env_file = project_root / ".env"
if env_file.exists():
    load_dotenv(env_file)


@dataclass
class DatabaseConfig:
    """Database configuration."""
    url: str
    pool_min_size: int = 2
    pool_max_size: int = 10
    command_timeout: int = 60


@dataclass
class OllamaConfig:
    """Ollama LLM configuration."""
    base_url: str
    model: str
    temperature: float = 0.3


@dataclass
class WebConfig:
    """Web server configuration."""
    host: str = "0.0.0.0"
    port: int = 8080


@dataclass
class DiscoveryConfig:
    """Network discovery configuration."""
    interface: str = "auto"
    scan_interval: int = 300
    monitor_interval: int = 30
    traffic_sample_interval: int = 60
    use_arp_scan: bool = True
    use_nmap: bool = False
    scan_timeout: int = 30


@dataclass
class LoggingConfig:
    """Logging configuration."""
    level: str = "INFO"
    file: Optional[str] = "logs/network_brain.log"
    use_syslog: bool = True


@dataclass
class NetworkBrainConfig:
    """Complete Network Brain configuration."""
    database: DatabaseConfig
    ollama: OllamaConfig
    web: WebConfig
    discovery: DiscoveryConfig
    logging: LoggingConfig


def load_config() -> NetworkBrainConfig:
    """
    Load configuration from environment variables and YAML config file.
    Environment variables take precedence over YAML.
    """
    # Path to config.yaml
    config_file = Path(__file__).parent.parent / "config" / "config.yaml"
    
    # Load YAML config
    yaml_config = {}
    if config_file.exists():
        with open(config_file) as f:
            yaml_data = yaml.safe_load(f) or {}
            yaml_config = yaml_data.get("network_brain", {})
    
    # Database configuration from environment or YAML
    database_url = os.getenv("DATABASE_URL") or yaml_config.get("database", {}).get("url")
    if not database_url:
        # Default to PostgreSQL for compatibility with existing code
        database_url = "postgresql://postgres:postgres@localhost:5432/network_brain"
    
    database = DatabaseConfig(
        url=database_url,
        pool_min_size=yaml_config.get("database", {}).get("pool_min_size", 2),
        pool_max_size=yaml_config.get("database", {}).get("pool_max_size", 10),
        command_timeout=yaml_config.get("database", {}).get("command_timeout", 60),
    )
    
    # Ollama configuration
    ollama_base_url = os.getenv("OLLAMA_BASE_URL") or yaml_config.get("llm", {}).get("base_url", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_MODEL") or yaml_config.get("llm", {}).get("model", "llama3.2")
    
    ollama = OllamaConfig(
        base_url=ollama_base_url,
        model=ollama_model,
        temperature=yaml_config.get("llm", {}).get("temperature", 0.3),
    )
    
    # Web configuration
    web = WebConfig(
        host=os.getenv("WEB_HOST") or yaml_config.get("web", {}).get("host", "0.0.0.0"),
        port=int(os.getenv("WEB_PORT") or yaml_config.get("web", {}).get("port", 8080)),
    )
    
    # Discovery configuration
    discovery_cfg = yaml_config.get("discovery", {})
    discovery = DiscoveryConfig(
        interface=os.getenv("NETWORK_INTERFACE") or discovery_cfg.get("interface", "auto"),
        scan_interval=discovery_cfg.get("scan_interval", 300),
        monitor_interval=discovery_cfg.get("monitor_interval", 30),
        traffic_sample_interval=discovery_cfg.get("traffic_sample_interval", 60),
        use_arp_scan=discovery_cfg.get("use_arp_scan", True),
        use_nmap=discovery_cfg.get("use_nmap", False),
        scan_timeout=discovery_cfg.get("scan_timeout", 30),
    )
    
    # Logging configuration
    logging_cfg = yaml_config.get("logging", {})
    logging = LoggingConfig(
        level=os.getenv("LOG_LEVEL") or logging_cfg.get("level", "INFO"),
        file=logging_cfg.get("file", "logs/network_brain.log"),
        use_syslog=True,
    )
    
    return NetworkBrainConfig(
        database=database,
        ollama=ollama,
        web=web,
        discovery=discovery,
        logging=logging,
    )


# Singleton config instance
config: Optional[NetworkBrainConfig] = None


def get_config() -> NetworkBrainConfig:
    """Get or create the global config instance."""
    global config
    if config is None:
        config = load_config()
    return config
