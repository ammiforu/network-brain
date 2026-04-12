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
    # Check environment first, then yaml_config
    database_url = os.getenv("DATABASE_URL")
    
    if not database_url:
        # Try to build from individual POSTGRES_* environment variables
        postgres_host = os.getenv("POSTGRES_HOST")
        postgres_port = os.getenv("POSTGRES_PORT", "5432")
        postgres_db = os.getenv("POSTGRES_DB", "network_brain")
        postgres_user = os.getenv("POSTGRES_USER", "postgres")
        postgres_password = os.getenv("POSTGRES_PASSWORD", "postgres")
        
        if postgres_host:
            database_url = f"postgresql://{postgres_user}:{postgres_password}@{postgres_host}:{postgres_port}/{postgres_db}"
        elif yaml_config:
            # Try to get from YAML - could be a string (file path) or dict with 'url' key
            db_config = yaml_config.get("database", {})
            if isinstance(db_config, str):
                # Old format: database is a file path, convert to PostgreSQL URL
                database_url = f"postgresql://postgres:postgres@localhost:5432/network_brain"
            elif isinstance(db_config, dict):
                # Newer format: database is a dict with url key
                database_url = db_config.get("url")
    
    if not database_url:
        # Default to PostgreSQL for compatibility with existing code
        database_url = "postgresql://postgres:postgres@localhost:5432/network_brain"
    
    # Safely get database pool settings (handle case where database might be a string)
    db_config = yaml_config.get("database", {})
    if not isinstance(db_config, dict):
        db_config = {}
    
    database = DatabaseConfig(
        url=database_url,
        pool_min_size=db_config.get("pool_min_size", 2),
        pool_max_size=db_config.get("pool_max_size", 10),
        command_timeout=db_config.get("command_timeout", 60),
    )
    
    # Ollama configuration - safely handle nested gets
    llm_config = yaml_config.get("llm", {})
    if not isinstance(llm_config, dict):
        llm_config = {}
    
    ollama_base_url = os.getenv("OLLAMA_BASE_URL") or llm_config.get("base_url", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_MODEL") or llm_config.get("model", "llama3.2")
    
    ollama = OllamaConfig(
        base_url=ollama_base_url,
        model=ollama_model,
        temperature=llm_config.get("temperature", 0.3),
    )
    
    # Web configuration - safely handle nested gets
    web_config = yaml_config.get("web", {})
    if not isinstance(web_config, dict):
        web_config = {}
    
    web = WebConfig(
        host=os.getenv("WEB_HOST") or web_config.get("host", "0.0.0.0"),
        port=int(os.getenv("WEB_PORT") or web_config.get("port", 8080)),
    )
    
    # Discovery configuration
    discovery_cfg = yaml_config.get("discovery", {})
    if not isinstance(discovery_cfg, dict):
        discovery_cfg = {}
    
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
    if not isinstance(logging_cfg, dict):
        logging_cfg = {}
    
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
