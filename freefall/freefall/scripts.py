"""The fixed AppleScript library: the ONLY AppleScripts Freefall will ever run.

Each script is plain text you can read below. Values (a note title, an event time…) are never pasted into the
script: they're handed to it as arguments (`on run argv`), so nothing the model writes can change what a script
does. To add a script, add an entry here; the model can then ask for it by name.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Script:
    name: str
    description: str          # what the model sees
    params: tuple[str, ...]   # argument names, in order
    source: str               # the AppleScript; parameters arrive in argv, in the order above
    confirm: bool = False     # ask you first (y/n) before running it


LIBRARY: dict[str, Script] = {s.name: s for s in [
    Script(
        "notes_new", "Create a new note in Apple Notes and show it.", ("title", "body"),
        '''on run argv
    set theTitle to item 1 of argv
    set theBody to item 2 of argv
    tell application "Notes"
        activate
        set n to make new note with properties {name:theTitle, body:"<h1>" & theTitle & "</h1>" & theBody}
        show n
    end tell
end run'''),
    Script(
        "reminders_add", "Add a reminder to the Reminders app.", ("title",),
        '''on run argv
    tell application "Reminders" to make new reminder with properties {name:(item 1 of argv)}
end run'''),
    Script(
        "calendar_add_event",
        "Add an event to Calendar. start is local time as YYYY-MM-DDTHH:MM; minutes is its length.",
        ("title", "start", "minutes"),
        # the date is built from numbers (split in Python), so it works whatever your Mac's date format is
        '''on run argv
    set {theTitle, y, mo, d, h, mi, dur} to argv
    set s to current date
    set day of s to 1
    set year of s to (y as integer)
    set month of s to (mo as integer)
    set day of s to (d as integer)
    set hours of s to (h as integer)
    set minutes of s to (mi as integer)
    set seconds of s to 0
    set e to s + (dur as integer) * minutes
    tell application "Calendar"
        tell (first calendar whose writable is true)
            make new event with properties {summary:theTitle, start date:s, end date:e}
        end tell
    end tell
end run'''),
    Script(
        "media_control", 'Control music. app is "Music" or "Spotify"; command is "playpause", "next" or "previous".',
        ("app", "command"),
        '''on run argv
    set {theApp, cmd} to argv
    if theApp is "Spotify" then
        tell application "Spotify"
            if cmd is "next" then
                next track
            else if cmd is "previous" then
                previous track
            else
                playpause
            end if
        end tell
    else
        tell application "Music"
            if cmd is "next" then
                next track
            else if cmd is "previous" then
                previous track
            else
                playpause
            end if
        end tell
    end if
end run'''),
    Script(
        "window_snap",
        'Move an app\'s front window. app is the app name (e.g. "Finder"); where is "left", "right", "full" or "center".',
        ("app", "where"),
        '''on run argv
    set {theApp, whereTo} to argv
    tell application "Finder" to set {x0, y0, sw, sh} to bounds of window of desktop
    set top to 38 -- below the menu bar
    tell application theApp to activate
    tell application "System Events" to tell process theApp
        set w to front window
        if whereTo is "left" then
            set position of w to {0, top}
            set size of w to {sw div 2, sh - top}
        else if whereTo is "right" then
            set position of w to {sw div 2, top}
            set size of w to {sw div 2, sh - top}
        else if whereTo is "full" then
            set position of w to {0, top}
            set size of w to {sw, sh - top}
        else
            set size of w to {sw * 2 div 3, (sh - top) * 3 div 4}
            set position of w to {sw div 6, top + (sh - top) div 8}
        end if
    end tell
end run'''),
]}


def argv_for(script: Script, params: dict) -> list[str]:
    """Turn the model's named parameters into the script's argument list (and check them)."""
    missing = [p for p in script.params if str(params.get(p, "")).strip() == "" and p != "body"]
    if missing:
        raise ValueError(f"{script.name} needs: {', '.join(missing)}")
    if script.name == "calendar_add_event":
        import re

        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})", str(params["start"]).strip())
        if not m:
            raise ValueError("start must look like 2026-12-16T15:00")
        return [str(params["title"]), *m.groups(), str(int(params.get("minutes") or 60))]
    if script.name == "media_control":
        if params["app"] not in ("Music", "Spotify") or params["command"] not in ("playpause", "next", "previous"):
            raise ValueError('media_control: app must be Music or Spotify; command playpause, next or previous')
    if script.name == "window_snap" and params["where"] not in ("left", "right", "full", "center"):
        raise ValueError("window_snap: where must be left, right, full or center")
    return [str(params.get(p, "")) for p in script.params]


def describe() -> str:
    """The library as the model sees it."""
    return "\n".join(f'  - {s.name}({", ".join(s.params)}): {s.description}' for s in LIBRARY.values())
