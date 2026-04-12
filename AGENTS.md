# Network Brain - Agent Instructions

## Quick Start

```bash
pip install -r requirements.txt
python3 -m src                    # CLI (interactive mode)
python3 -m src scan               # Scan network
python3 -m src web --port 8080    # Web interface
```

## Verification

```bash
python3 tests.py                  # Syntax, templates, static files
```

## Run Commands

| Command | Description |
|---------|-------------|
| `scan` | Discover network devices |
| `devices` | List known devices |
| `events` | Recent events (24h) |
| `summary` | Network overview |
| `stats` | Usage statistics |
| `ranking` | Most active devices |
| `monitor` | Real-time monitoring |
| `interactive` | Interactive CLI mode |
| `query "..."` | Natural language query |
| `daemon` | Background service |

## Key Files

- `src/cli.py` - CLI entry point and all commands
- `src/web.py` - FastAPI web interface
- `src/db.py` - PostgreSQL database layer
- `src/discovery.py` - Network scanning (nmap)
- `src/models.py` - Pydantic data models

## Dependencies

- **Required**: requests, rich, pyyaml, pydantic, asyncpg, fastapi, uvicorn, jinja2
- **Optional**: python-nmap (network scanning), ollama (natural language queries)
- **Dev**: pytest, pytest-asyncio

## Architecture Notes

- All CLI commands are async (use `asyncio.run`)
- Database: PostgreSQL at `postgresql://postgres:postgres@10.244.253.21:5432/network_brain`
- Web uses Jinja2 templates in `templates/`
- Monitor runs two parallel tasks: EventMonitor and TrafficMonitor

## Prerequisites for Full Features

- `nmap` installed system-wide for network scanning
- `ollama` running locally for NLP queries (run `ollama serve`)
