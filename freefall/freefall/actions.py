"""The actions the model may choose, and strict checking of every reply.

A reply must be one JSON object:
    {"thought": "why", "action": "<name>", "args": {...}, "last": true|false}
"last": true means "if this works, the task is finished", which saves a round trip to the model.
"""
from __future__ import annotations

import json

from . import scripts

# name -> (required args, optional args, what it does). Every arg value is a string unless noted.
ACTIONS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {
    "open_app":       (("name",), (), 'Open or switch to a Mac app, e.g. "Notes", "Google Chrome".'),
    "open_url":       (("url",), ("browser",), 'Open a web address. browser only if the user named one, e.g. "Safari".'),
    "web_search":     (("query",), ("site", "browser"), 'Search the web. site is "google" (default) or "youtube". browser only if the user named one.'),
    "draft_gmail":    (("to",), ("subject", "body"), "Open a Gmail draft in the browser, filled in. It is NOT sent."),
    "run_applescript": (("script",), ("params",), "Run a script from the fixed library by name. params is an object."),
    "look":           ((), (), "Read the buttons, fields and links of the front window (you get a numbered list)."),
    "click_element":  (("id",), (), "Click an element from the latest list, by its number."),
    "see":            ((), (), "Take a screenshot of the front window and look at it. Use it when the list from look doesn't have what you need (common on web pages)."),
    "click_point":    (("x", "y", "label"), (), "Click a spot in the latest screenshot. x and y run from 0 to 1000 across the picture (0,0 = top left). label: what you're clicking, e.g. \"History link\"."),
    "type_into":      (("id", "text"), (), "Click a text field from the latest list, then type into it."),
    "scroll":         (("direction",), ("amount",), 'Scroll the front window. direction "up" or "down"; amount in lines (default 5).'),
    "hotkey":         (("keys",), (), 'Press a keyboard shortcut, e.g. "cmd+t", "cmd+l", "escape".'),
    "type_text":      (("text",), (), "Type text into whatever has keyboard focus."),
    "wait":           (("seconds",), (), "Wait for something to load (number, at most 10)."),
    "reply":          (("text",), (), "Talk to the user: answer, suggest, plan together or ask a question. Spoken aloud. Ends your turn."),
    "ask_user":       (("question",), (), "Ask the user something you need to know. Ends the task."),
    "done":           (("summary",), (), "The task is finished. summary is one short sentence for the user."),
    "fail":           (("reason",), (), "The task can't be done. reason says why, briefly."),
}
FINAL = {"reply", "ask_user", "done", "fail"}

# JSON schema handed to Ollama, so the model's output is constrained to this shape while it's generated.
OLLAMA_FORMAT = {
    "type": "object",
    "properties": {
        "thought": {"type": "string", "maxLength": 60},   # a few words: every word she writes costs time
        "action": {"type": "string", "enum": list(ACTIONS)},
        "args": {"type": "object"},
        "last": {"type": "boolean"},
    },
    "required": ["thought", "action", "args"],
}


class InvalidReply(ValueError):
    """The model's reply didn't match the schema. The message is sent back to the model to fix."""


def parse(raw: str) -> dict:
    """Check a raw model reply; return {"thought", "action", "args", "last"} or raise InvalidReply."""
    text = raw.strip()
    if text.startswith("```"):  # some models wrap JSON in a code fence
        text = text.strip("`").removeprefix("json").strip()
    try:
        reply = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InvalidReply(f"Not valid JSON ({exc.msg}). Reply with one JSON object only.") from None
    if not isinstance(reply, dict):
        raise InvalidReply("Reply must be a JSON object.")
    action = reply.get("action")
    if action not in ACTIONS:
        raise InvalidReply(f'Unknown action "{action}". Use one of: {", ".join(ACTIONS)}.')
    args = reply.get("args", {})
    if not isinstance(args, dict):
        raise InvalidReply('"args" must be an object.')
    required, optional, _ = ACTIONS[action]
    for name in required:
        if name not in args or (isinstance(args[name], str) and not args[name].strip()):
            raise InvalidReply(f'{action} needs args.{name}.')
    unknown = set(args) - set(required) - set(optional)
    if unknown:
        raise InvalidReply(f'{action} doesn\'t take: {", ".join(sorted(unknown))}.')
    if action == "run_applescript":
        if args["script"] not in scripts.LIBRARY:
            raise InvalidReply(f'No script "{args["script"]}". Library: {", ".join(scripts.LIBRARY)}.')
        if not isinstance(args.get("params", {}), dict):
            raise InvalidReply('run_applescript "params" must be an object.')
        try:
            scripts.argv_for(scripts.LIBRARY[args["script"]], args.get("params", {}))
        except ValueError as exc:
            raise InvalidReply(str(exc)) from None
    if action in ("click_element", "type_into"):
        try:
            args["id"] = int(args["id"])
        except (TypeError, ValueError):
            raise InvalidReply(f"{action}.id must be an element number from the list.") from None
    if action == "click_point":
        try:
            args["x"], args["y"] = float(args["x"]), float(args["y"])
        except (TypeError, ValueError):
            raise InvalidReply("click_point.x and .y must be numbers from 0 to 1000.") from None
        if not (0 <= args["x"] <= 1000 and 0 <= args["y"] <= 1000):
            raise InvalidReply("click_point.x and .y must be from 0 to 1000 (across the screenshot).")
    if action == "scroll" and args["direction"] not in ("up", "down"):
        raise InvalidReply('scroll.direction must be "up" or "down".')
    if action == "wait":
        try:
            if not 0 <= float(args["seconds"]) <= 10:
                raise ValueError
        except (TypeError, ValueError):
            raise InvalidReply("wait.seconds must be a number from 0 to 10.") from None
    return {"thought": str(reply.get("thought", "")), "action": action, "args": args, "last": bool(reply.get("last", False))}


def describe() -> str:
    """The action list as the model sees it."""
    lines = []
    for name, (required, optional, what) in ACTIONS.items():
        sig = ", ".join(list(required) + [o + "?" for o in optional])
        lines.append(f"  - {name}({sig}): {what}")
    return "\n".join(lines)
