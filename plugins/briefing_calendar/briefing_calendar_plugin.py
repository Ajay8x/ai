"""
AJAX AI - Startup Briefing, Heartbeat Monitor & Local Calendar Plugin (Jarvis-inspired)
"""

import json
import os
import urllib.parse
from datetime import datetime, timedelta
from typing import List, Dict, Any
import psutil
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory

import tempfile
CALENDAR_FILE = (
    os.path.join(tempfile.gettempdir(), "ajax_calendar_events.json")
    if os.environ.get("VERCEL")
    else os.path.join("data", "calendar_events.json")
)


def _load_events() -> List[Dict[str, Any]]:
    if not os.path.exists(CALENDAR_FILE):
        return []
    try:
        with open(CALENDAR_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_events(events: List[Dict[str, Any]]) -> None:
    os.makedirs("data", exist_ok=True)
    with open(CALENDAR_FILE, "w", encoding="utf-8") as f:
        json.dump(events, f, indent=2)


class StartupBriefingTool(BaseTool):
    name = "get_startup_briefing"
    description = "Generate a concise briefing of PC health, disk/RAM/battery, and upcoming calendar events."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {"type": "object", "properties": {}}

    def execute(self, **kwargs) -> ToolResult:
        try:
            now = datetime.now()
            cpu = psutil.cpu_percent(interval=0.2)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            bat = psutil.sensors_battery()
            bat_str = f"{bat.percent}% ({'Plugged In' if bat.power_plugged else 'On Battery'})" if bat else "Desktop/AC"

            events = _load_events()
            upcoming = []
            for ev in events:
                try:
                    dt = datetime.fromisoformat(ev["start"])
                    if dt >= now - timedelta(minutes=15):
                        upcoming.append((dt, ev))
                except Exception:
                    continue
            upcoming.sort(key=lambda x: x[0])

            lines = [
                f"AJAX Startup Briefing ({now.strftime('%A, %d %b %Y %I:%M %p')})",
                f"- System: CPU {cpu}% | RAM {ram.percent}% | Disk {disk.percent}% used ({disk.free // (1024**3)}GB free) | Battery: {bat_str}",
            ]
            if upcoming:
                lines.append("- Upcoming Calendar Events:")
                for dt, ev in upcoming[:5]:
                    lines.append(f"  • {dt.strftime('%d %b %I:%M %p')}: {ev.get('title')}")
            else:
                lines.append("- Upcoming Calendar Events: None scheduled.")

            return ToolResult(success=True, output="\n".join(lines), metadata={"upcoming_count": len(upcoming)})
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Briefing failed: {exc}")


class HeartbeatCheckTool(BaseTool):
    name = "heartbeat_check"
    description = "Proactive health & alert check (disk >90%, high RAM/CPU, events starting within 60 minutes)."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {"type": "object", "properties": {}}

    def execute(self, **kwargs) -> ToolResult:
        alerts: List[str] = []
        cpu = psutil.cpu_percent(interval=0.2)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage("/").percent
        if disk >= 90:
            alerts.append(f"Storage alert: Primary disk is {disk}% full.")
        if ram >= 90:
            alerts.append(f"Memory alert: RAM usage is {ram}%.")
        if cpu >= 92:
            alerts.append(f"CPU alert: CPU load is {cpu}%.")

        now = datetime.now()
        soon = now + timedelta(minutes=60)
        for ev in _load_events():
            try:
                dt = datetime.fromisoformat(ev["start"])
                if now <= dt <= soon:
                    mins = int((dt - now).total_seconds() // 60)
                    alerts.append(f"Upcoming event in {mins} min: {ev.get('title')} ({dt.strftime('%I:%M %p')})")
            except Exception:
                continue

        if not alerts:
            return ToolResult(success=True, output="Heartbeat OK: No urgent system or calendar alerts.")
        return ToolResult(success=True, output="Heartbeat Alerts:\n- " + "\n- ".join(alerts), metadata={"alerts": alerts})


class AddCalendarEventTool(BaseTool):
    name = "add_calendar_event"
    description = "Add an event to AJAX local calendar and generate an .ics file + Google Calendar quick link."
    category = ToolCategory.CUSTOM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Event title"},
            "start_iso": {"type": "string", "description": "Start date/time in ISO format e.g. 2026-12-08T16:00"},
            "notes": {"type": "string", "description": "Optional notes", "default": ""},
        },
        "required": ["title", "start_iso"],
    }

    def execute(self, title: str, start_iso: str, notes: str = "", **kwargs) -> ToolResult:
        try:
            dt = datetime.fromisoformat(start_iso.strip())
        except Exception:
            return ToolResult(success=False, output=None, error="Invalid start_iso. Use format like 2026-12-08T16:00.")

        events = _load_events()
        events.append({"title": title.strip(), "start": dt.isoformat(), "notes": notes.strip()})
        _save_events(events)

        gcal_dates = f"{dt.strftime('%Y%m%dT%H%M%S')}/{(dt + timedelta(hours=1)).strftime('%Y%m%dT%H%M%S')}"
        gcal_url = (
            "https://calendar.google.com/calendar/render?action=TEMPLATE"
            f"&text={urllib.parse.quote(title.strip())}&dates={gcal_dates}"
        )
        return ToolResult(
            success=True,
            output=f"Added '{title}' on {dt.strftime('%d %b %Y %I:%M %p')}. [Add to Google Calendar]({gcal_url})",
            metadata={"google_calendar_url": gcal_url},
        )


class ListCalendarEventsTool(BaseTool):
    name = "list_calendar_events"
    description = "List saved local calendar events."
    category = ToolCategory.CUSTOM
    permission = PermissionLevel.SAFE
    parameters_schema = {"type": "object", "properties": {}}

    def execute(self, **kwargs) -> ToolResult:
        events = _load_events()
        if not events:
            return ToolResult(success=True, output="No calendar events saved yet.")
        lines = [f"- {e.get('start')} : {e.get('title')}" for e in events[-20:]]
        return ToolResult(success=True, output="\n".join(lines))


class BriefingCalendarPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [
            StartupBriefingTool(),
            HeartbeatCheckTool(),
            AddCalendarEventTool(),
            ListCalendarEventsTool(),
        ]
