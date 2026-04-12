"""
Network Brain CLI and main entry point.
"""
import asyncio
import argparse
import sys
import logging
from datetime import datetime
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich import print as rprint

from .db import Database
from .discovery import DeviceDiscovery
from .monitor import EventMonitor, TrafficMonitor
from .analyzer import UsageAnalyzer
from .llm import NetworkBrainLLM
from .config import get_config
from .logging_config import setup_logging


console = Console()
logger = logging.getLogger('network_brain')


class NetworkBrainCLI:
    """Interactive CLI for Network Brain."""

    def __init__(self, dsn: str = None):
        # dsn may be a PostgreSQL DSN or a local DB path; only connect if it looks like a DSN
        if dsn is None:
            dsn = get_config().database.url
        
        self._dsn = dsn
        self.db = None
        self.discovery = DeviceDiscovery()
        self.monitor: EventMonitor = None
        self.traffic_monitor: TrafficMonitor = None
        self.analyzer: UsageAnalyzer = None
        self.llm: NetworkBrainLLM = None

    async def initialize(self):
        """Initialize all components."""
        # Only initialize DB-backed components when a DSN is provided (contains '://')
        if self._dsn and '://' in str(self._dsn):
            self.db = Database(self._dsn)
            await self.db.connect()
            self.monitor = EventMonitor(self.db, check_interval=30)
            self.traffic_monitor = TrafficMonitor(self.db, sample_interval=60)
            self.analyzer = UsageAnalyzer(self.db)
            self.llm = NetworkBrainLLM(self.db)
        else:
            # Running without DB; components will operate in read-only or in-memory mode
            self.db = None
            self.monitor = None
            self.traffic_monitor = None
            self.analyzer = None
            self.llm = None

    async def close(self):
        """Clean shutdown."""
        if self.monitor:
            await self.monitor.stop()
        if self.traffic_monitor:
            await self.traffic_monitor.stop()
        if self.db:
            await self.db.close()

    async def cmd_scan(self):
        """Scan for devices."""
        console.print("[cyan]Scanning network...[/cyan]")
        devices = await self.discovery.discover_all()
        
        table = Table(title="Discovered Devices")
        table.add_column("MAC Address", style="cyan")
        table.add_column("IP Address", style="green")
        table.add_column("Vendor", style="yellow")
        table.add_column("Type", style="magenta")
        table.add_column("Hostname", style="white")
        
        for device in devices:
            table.add_row(
                device.mac_address,
                device.ip_address or "N/A",
                device.vendor or "Unknown",
                device.device_type.value,
                device.hostname or "N/A"
            )
            
            device.connection_state = device.connection_state
            if self.db:
                await self.db.upsert_device(device)
            else:
                console.print("[yellow]DB not configured; skipping persistence for discovered devices.[/yellow]")
        
        console.print(table)
        console.print(f"\n[green]Found {len(devices)} devices[/green]")

    async def cmd_devices(self):
        """List known devices."""
        if not self.db:
            console.print("[yellow]DB not configured; cannot list known devices.[/yellow]")
            return

        devices = await self.db.get_all_devices()
        
        table = Table(title="Known Devices")
        table.add_column("Status", width=8)
        table.add_column("MAC Address", style="cyan")
        table.add_column("Vendor", style="yellow")
        table.add_column("IP Address", style="green")
        table.add_column("Last Seen", style="white")
        
        for device in devices:
            status = "[green]●[/green]" if device.connection_state.value == "connected" else "[red]○[/red]"
            table.add_row(
                status,
                device.mac_address,
                device.vendor or "Unknown",
                device.ip_address or "N/A",
                device.last_seen.strftime("%Y-%m-%d %H:%M")
            )
        
        console.print(table)

    async def cmd_events(self, hours: int = 24):
        """Show recent events."""
        if not self.db:
            console.print("[yellow]DB not configured; cannot show events.[/yellow]")
            return

        events = await self.db.get_recent_events(hours=hours)
        
        table = Table(title=f"Recent Events (Last {hours}h)")
        table.add_column("Time", style="cyan")
        table.add_column("Type", style="yellow")
        table.add_column("Device", style="white")
        table.add_column("Details", style="dim")
        
        for event in events:
            table.add_row(
                event.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                event.event_type.upper(),
                event.device_mac[:17],
                event.details or ""
            )
        
        console.print(table)
        console.print(f"\n[green]{len(events)} events[/green]")

    async def cmd_summary(self):
        """Show network summary."""
        if not self.db:
            console.print("[yellow]DB not configured; cannot show summary.[/yellow]")
            return

        summary = await self.db.get_network_summary()
        usage = await self.analyzer.get_network_usage()
        
        console.print(Panel(
            f"[bold]Total Devices:[/bold] {summary.get('total_devices', 0)}\n"
            f"[bold]Active Now:[/bold] {summary.get('active_devices', 0)}\n"
            f"[bold]Total Sessions:[/bold] {summary.get('total_sessions', 0)}\n"
            f"[bold]Traffic (24h):[/bold] ↓{usage.get('total_mb_received', 0)}MB ↑{usage.get('total_mb_sent', 0)}MB",
            title="Network Summary"
        ))
        
        if usage.get("device_type_breakdown"):
            console.print("\n[bold]Device Types:[/bold]")
            for dtype, count in usage["device_type_breakdown"].items():
                console.print(f"  {dtype}: {count}")

    async def cmd_stats(self, days: int = 7):
        """Show usage statistics."""
        if not self.db:
            console.print("[yellow]DB not configured; cannot show stats.[/yellow]")
            return

        usage = await self.analyzer.get_network_usage(days=days)
        
        console.print(Panel(
            f"[bold]Period:[/bold] Last {days} days\n"
            f"[bold]Data Received:[/bold] {usage.get('total_mb_received', 0)} MB\n"
            f"[bold]Data Sent:[/bold] {usage.get('total_mb_sent', 0)} MB\n"
            f"[bold]Busiest Hours:[/bold] {', '.join(str(h['hour']) + ':00' for h in usage.get('busiest_hours', [])[:3])}",
            title="Usage Statistics"
        ))

    async def cmd_ranking(self):
        """Show device rankings."""
        if not self.db:
            console.print("[yellow]DB not configured; cannot show rankings.[/yellow]")
            return

        rankings = await self.analyzer.get_active_devices_ranking(days=7)
        
        table = Table(title="Device Activity Ranking")
        table.add_column("Rank", width=4)
        table.add_column("Vendor", style="cyan")
        table.add_column("Hostname", style="green")
        table.add_column("Score", style="yellow", justify="right")
        table.add_column("Sessions", justify="right")
        table.add_column("Uptime (h)", justify="right")
        table.add_column("Data (MB)", justify="right")
        
        for i, device in enumerate(rankings[:15], 1):
            table.add_row(
                str(i),
                device["vendor"] or "Unknown",
                device["hostname"] or "N/A",
                str(device["activity_score"]),
                str(device["total_sessions"]),
                str(device["uptime_hours"]),
                str(device["data_mb"])
            )
        
        console.print(table)

    async def cmd_query(self, question: str):
        """Query using natural language."""
        console.print("[cyan]Thinking...[/cyan]")
        if not self.llm:
            console.print("[yellow]LLM not configured; cannot execute query.[/yellow]")
            return

        result = await self.llm.query(question)
        console.print(Panel(result.answer, title="Answer"))
        console.print(f"[dim]Query time: {result.query_time_ms:.0f}ms[/dim]")

    async def cmd_monitor(self, duration: int = 60):
        """Monitor network for a duration."""
        console.print(f"[cyan]Starting monitoring for {duration} seconds...[/cyan]")
        console.print("[yellow]Press Ctrl+C to stop early[/yellow]\n")
        
        await self.monitor.start()
        await self.traffic_monitor.start()
        
        try:
            for i in range(duration):
                await asyncio.sleep(1)
                if i % 10 == 0:
                    state = await self.monitor.get_current_state()
                    console.print(
                        f"[dim][{i}s] Active: {state['active_devices']}, "
                        f"Known: {state['known_devices']}[/dim]"
                    )
        except asyncio.CancelledError:
            pass
        finally:
            await self.monitor.stop()
            await self.traffic_monitor.stop()
            console.print("[green]Monitoring stopped[/green]")

    async def cmd_interactive(self):
        """Interactive query mode."""
        console.print(Panel(
            "[bold cyan]Network Brain Interactive Mode[/bold cyan]\n"
            "Ask questions about your network in natural language.\n"
            "Type 'help' for commands, 'exit' to quit."
        ))
        
        while True:
            try:
                question = await asyncio.to_thread(
                    Prompt.ask, "\n[bold green]>[/bold green]"
                )
                
                if question.lower() in ["exit", "quit", "q"]:
                    break
                elif question.lower() in ["help", "h", "?"]:
                    console.print("\n[bold]Available commands:[/bold]")
                    console.print("  - Ask anything about your network")
                    console.print("  - 'devices' - List all devices")
                    console.print("  - 'scan' - Scan for new devices")
                    console.print("  - 'events' - Show recent events")
                    console.print("  - 'summary' - Network overview")
                    console.print("  - 'stats' - Usage statistics")
                    console.print("  - 'ranking' - Most active devices")
                    console.print("  - 'exit' - Quit\n")
                elif question.lower() == "devices":
                    await self.cmd_devices()
                elif question.lower() == "scan":
                    await self.cmd_scan()
                elif question.lower() == "events":
                    await self.cmd_events()
                elif question.lower() == "summary":
                    await self.cmd_summary()
                elif question.lower() == "stats":
                    await self.cmd_stats()
                elif question.lower() == "ranking":
                    await self.cmd_ranking()
                else:
                    await self.cmd_query(question)
                    
            except KeyboardInterrupt:
                break
        
        console.print("\n[cyan]Goodbye![/cyan]")

    async def run_daemon(self):
        """Run as background service."""
        console.print("[cyan]Starting Network Brain daemon...[/cyan]")
        await self.monitor.start()
        await self.traffic_monitor.start()
        
        console.print(Panel(
            "[green]Network Brain is running!\n\n"
            "Press Ctrl+C to stop.[/green]"
        ))
        
        try:
            while True:
                await asyncio.sleep(60)
                state = await self.monitor.get_current_state()
                console.print(
                    f"[dim]{datetime.now().strftime('%H:%M:%S')} - "
                    f"Active: {state['active_devices']}, "
                    f"Known: {state['known_devices']}[/dim]"
                )
        except asyncio.CancelledError:
            pass
        finally:
            await self.monitor.stop()
            await self.traffic_monitor.stop()


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Network Brain - Learn your network")
    parser.add_argument("command", nargs="?", default="interactive",
                        choices=["scan", "devices", "events", "summary", "stats", 
                                "ranking", "monitor", "interactive", "daemon", "query"])
    parser.add_argument("--db", default="data/network_brain.db", help="Database path (ignored if --dsn is set)")
    parser.add_argument("--dsn", default=None, help="PostgreSQL DSN, e.g. postgresql://user:pass@host:port/db")
    parser.add_argument("--duration", type=int, default=60, help="Monitor duration (seconds)")
    parser.add_argument("--hours", type=int, default=24, help="Event history hours")
    parser.add_argument("--days", type=int, default=7, help="Statistics days")
    parser.add_argument("--question", "-q", help="Question for query command")

    args = parser.parse_args()

    if args.dsn:
        cli = NetworkBrainCLI(args.dsn)
    else:
        cli = NetworkBrainCLI(args.db)
    
    try:
        await cli.initialize()
        
        if args.command == "scan":
            await cli.cmd_scan()
        elif args.command == "devices":
            await cli.cmd_devices()
        elif args.command == "events":
            await cli.cmd_events(args.hours)
        elif args.command == "summary":
            await cli.cmd_summary()
        elif args.command == "stats":
            await cli.cmd_stats(args.days)
        elif args.command == "ranking":
            await cli.cmd_ranking()
        elif args.command == "monitor":
            await cli.cmd_monitor(args.duration)
        elif args.command == "daemon":
            await cli.run_daemon()
        elif args.command == "interactive":
            await cli.cmd_interactive()
        elif args.command == "query" and args.question:
            await cli.cmd_query(args.question)
            
    finally:
        await cli.close()


if __name__ == "__main__":
    asyncio.run(main())
