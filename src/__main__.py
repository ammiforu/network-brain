#!/usr/bin/env python3
"""
Network Brain - Main entry point.

Usage:
    python -m network_brain [command] [options]

Commands:
    scan        Scan network for devices
    devices     List all known devices
    events      Show recent network events
    summary     Show network summary
    stats       Show usage statistics
    ranking     Show device activity rankings
    monitor     Monitor network in real-time
    interactive Interactive query mode
    daemon      Run as background service
    web         Start web interface
    query       Natural language query

Examples:
    python -m network_brain scan
    python -m network_brain devices
    python -m network_brain query "what devices are online"
    python -m network_brain web --port 8080
    python -m network_brain interactive
"""

import sys
import asyncio
from .cli import main as cli_main
from .web import run_web


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "web":
        import argparse
        parser = argparse.ArgumentParser(description="Network Brain Web")
        parser.add_argument("--port", type=int, default=8080)
        parser.add_argument("--host", default="0.0.0.0")
        args = parser.parse_args(sys.argv[2:])
        run_web(port=args.port, host=args.host)
    else:
        asyncio.run(cli_main())


if __name__ == "__main__":
    main()
