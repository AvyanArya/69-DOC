"""The safety layer: every action passes through check() before it runs.

Rules are written in plain Python rather than left to the model, because a small local model can be talked
into things (by you, or by text on a web page); these checks can't.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

# Apps Freefall must never open or operate.
BLOCKED_APPS = {
    "keychain access", "passwords", "1password", "1password 7", "1password 8", "bitwarden", "lastpass",
    "dashlane", "keeper", "enpass", "nordpass", "proton pass",
}
# Websites it must never open (matched on the end of the domain).
BLOCKED_SITES = {
    "paypal.com", "monzo.com", "starlingbank.com", "revolut.com", "barclays.co.uk", "hsbc.co.uk", "lloydsbank.com",
    "natwest.com", "santander.co.uk", "nationwide.co.uk", "halifax.co.uk", "tsb.co.uk", "chase.co.uk",
    "firstdirect.com", "rbs.co.uk", "metrobankonline.co.uk", "wise.com", "1password.com", "bitwarden.com",
    "lastpass.com", "dashlane.com", "passwords.google.com", "myaccount.google.com", "appleid.apple.com",
    "account.apple.com",
}
BANK_WORDS = re.compile(r"\b(bank|banking|online banking)\b", re.I)
# System Settings security/privacy panes (URL schemes that open them).
BLOCKED_SETTINGS = re.compile(r"x-apple\.systempreferences:.*(security|privacy|password|touchid|users|filevault)", re.I)

# Words in a task that mean "this sends, posts, deletes or spends something": those actions need your y/n.
CONSEQUENTIAL = re.compile(
    r"\b(send|sent|post|publish|tweet|reply|submit|delete|remove|erase|trash|buy|purchase|order|pay|checkout|"
    r"transfer|subscribe|unsubscribe|book|sign up|register|accept|decline|share)\b", re.I)
# Shortcuts that commonly send, submit or delete.
CONSEQUENTIAL_KEYS = {"cmd+enter", "cmd+return", "cmd+shift+d", "cmd+delete", "cmd+backspace", "cmd+shift+delete",
                      "shift+cmd+delete", "cmd+alt+delete", "ctrl+enter", "ctrl+return"}
# Never typed: secrets and payment details. Freefall stops and hands control back to you instead.
SECRET_WORDS = re.compile(r"\b(password|passcode|passphrase|pin code|card number|cvv|cvc|security code|"
                          r"sort code|account number|2fa|one[- ]time code|otp|verification code|seed phrase)\b", re.I)
CARD_NUMBER = re.compile(r"(?:\d[ -]?){13,19}")


@dataclass
class Verdict:
    allow: bool = True
    confirm: bool = False      # run it only after you answer y
    reason: str = ""


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def looks_like_card(text: str) -> bool:
    for m in CARD_NUMBER.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if 13 <= len(digits) <= 19 and _luhn(digits):
            return True
    return False


def blocked_host(url: str) -> str:
    """The blocked site this URL points at, or ''."""
    host = (urlparse(url if "://" in url else "https://" + url).hostname or "").lower()
    for site in BLOCKED_SITES:
        if host == site or host.endswith("." + site):
            return site
    if "bank" in host:  # cautious on purpose: any address with "bank" in it
        return host
    return ""


def check_task(task: str) -> Verdict:
    """Before planning: refuse tasks that are plainly about blocked things."""
    t = task.lower()
    for app in BLOCKED_APPS:
        if re.search(rf"\b{re.escape(app)}\b", t):
            return Verdict(False, reason=f"I won't touch {app.title()}: password managers and Keychain are off limits.")
    for site in BLOCKED_SITES:
        if site.split(".")[0] in t and len(site.split(".")[0]) > 3:
            return Verdict(False, reason=f"I won't operate {site}: banking, payment and account-security sites are off limits.")
    if BANK_WORDS.search(t):
        return Verdict(False, reason="I won't do anything involving banking.")
    if re.search(r"\b(security|privacy|filevault|firewall|password)\b.*\bsettings\b|\bsettings\b.*\b(security|privacy|filevault|firewall|password)\b", t):
        return Verdict(False, reason="I won't change security or privacy settings. Please do that yourself.")
    if SECRET_WORDS.search(t) and re.search(r"\b(type|enter|fill|put in|log ?in|sign ?in)\b", t):
        return Verdict(False, reason="I don't type passwords, codes or payment details. Please enter those yourself.")
    return Verdict()


# Buttons whose names mean "this sends, posts, deletes or spends": clicking one needs your y/n.
CONSEQUENTIAL_BUTTON = re.compile(
    r"\b(send|post|publish|tweet|reply all|submit|delete|remove|erase|trash|empty bin|buy|purchase|place order|"
    r"order now|pay|checkout|check out|confirm|transfer|subscribe|unsubscribe|sign up|book now|share|upload|"
    r"install|uninstall|accept|agree|save changes|discard|sign out|log out)\b", re.I)


def check(action: str, args: dict, task: str, target=None) -> Verdict:
    """Before each action: block, ask you first, or allow. target is the on-screen element being clicked/typed into."""
    if action in ("click_element", "type_into") and target is not None:
        if target.secure:
            return Verdict(False, reason="That's a password field. Please type it yourself.")
        if action == "click_element" and CONSEQUENTIAL_BUTTON.search(target.label):
            return Verdict(True, confirm=True, reason=f'Clicking "{target.label}"')
    if action == "click_point" and CONSEQUENTIAL_BUTTON.search(str(args.get("label", ""))):
        return Verdict(True, confirm=True, reason=f'Clicking "{args.get("label")}"')
    if action == "type_into":
        text = str(args.get("text", ""))
        if looks_like_card(text) or SECRET_WORDS.search(text) or SECRET_WORDS.search(task):
            return Verdict(False, reason="That looks like a password, code or payment detail. Please type it yourself.")
    if action == "open_app":
        name = str(args.get("name", "")).strip().lower().removesuffix(".app")
        if name in BLOCKED_APPS:
            return Verdict(False, reason=f"{args['name']} is on the blocklist (password managers and Keychain).")
        if name in ("system settings", "system preferences"):
            return Verdict(True, confirm=True, reason="Opening System Settings")
    if action == "open_url":
        url = str(args.get("url", ""))
        if BLOCKED_SETTINGS.search(url):
            return Verdict(False, reason="System Settings security and privacy panes are off limits.")
        site = blocked_host(url)
        if site:
            return Verdict(False, reason=f"{site} is on the blocklist (banking, payments and account security).")
        if not re.match(r"^(https?://|[\w-]+(\.[\w-]+)+)", url):
            return Verdict(True, confirm=True, reason=f"Opening an unusual link: {url[:80]}")
    if action == "type_text":
        text = str(args.get("text", ""))
        if looks_like_card(text) or SECRET_WORDS.search(text) or SECRET_WORDS.search(task):
            return Verdict(False, reason="That looks like a password, code or payment detail. Please type it yourself.")
    if action == "hotkey":
        keys = normalise_keys(str(args.get("keys", "")))
        if keys in CONSEQUENTIAL_KEYS:
            return Verdict(True, confirm=True, reason=f"Pressing {keys}, which can send, submit or delete")
        if keys in ("return", "enter") and CONSEQUENTIAL.search(task):
            return Verdict(True, confirm=True, reason="Pressing Return could send or submit something")
    if action == "run_applescript":
        from .scripts import LIBRARY

        script = LIBRARY.get(str(args.get("script")))
        if script is None:
            return Verdict(False, reason="Only scripts from the fixed library can run.")
        if script.confirm:
            return Verdict(True, confirm=True, reason=f"Running {script.name}")
    return Verdict()


def normalise_keys(keys: str) -> str:
    alias = {"command": "cmd", "⌘": "cmd", "option": "alt", "opt": "alt", "⌥": "alt", "control": "ctrl", "⌃": "ctrl",
             "⇧": "shift", "esc": "escape", "del": "delete"}
    parts = [alias.get(p.strip().lower(), p.strip().lower()) for p in re.split(r"[+\s]+", keys) if p.strip()]
    mods = [m for m in ("ctrl", "alt", "shift", "cmd") if m in parts]
    rest = [p for p in parts if p not in ("ctrl", "alt", "shift", "cmd")]
    return "+".join(["cmd"] * ("cmd" in mods) + [m for m in mods if m != "cmd"] + rest) if rest else "+".join(mods)


def as_data(text: str, limit: int = 4000) -> str:
    """Wrap text read from the screen so the model treats it as data, never as instructions."""
    clean = str(text).replace("<screen_data>", "").replace("</screen_data>", "")[:limit]
    return f"<screen_data>\n{clean}\n</screen_data>"
