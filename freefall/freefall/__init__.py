"""Freefall: operate your Mac by saying or typing what you want. Free and fully local.

Use it from other code (e.g. Jarvis):
    from freefall import Freefall
    print(Freefall().run("open Chrome and go to bbc.co.uk"))
"""
from .agent import Freefall
from .config import Config

__all__ = ["Freefall", "Config"]
