"""Phase 2 and conversation tests that run anywhere: the accessibility snapshot and mouse are faked."""
import json

import pytest

from freefall import actions, ax, safety, tools
from freefall.agent import Freefall
from freefall.config import Config

from test_phase1 import FakeBrain


def els():
    return [ax.Element(1, "AXButton", "Compose", 100, 200, 80, 30),
            ax.Element(2, "AXTextField", "Search mail", 300, 100, 400, 30),
            ax.Element(3, "AXButton", "Send", 600, 700, 60, 30),
            ax.Element(4, "AXTextField", "", 300, 300, 200, 30, secure=True)]


@pytest.fixture
def mac(monkeypatch):
    did = []
    monkeypatch.setattr(ax, "snapshot", lambda: ("Google Chrome", els()))
    monkeypatch.setattr(tools, "front_window", lambda: {"app": "Google Chrome", "title": "Inbox", "url": "https://mail.google.com"})
    monkeypatch.setattr(tools, "click_at", lambda x, y: did.append(("click", x, y)) or "clicked")
    monkeypatch.setattr(tools, "type_text", lambda t: did.append(("type", t)) or "typed")
    monkeypatch.setattr(tools, "execute", lambda a, args, b: did.append((a,)) or "ok")
    monkeypatch.setattr("time.sleep", lambda s: None)
    return did


def make(tmp_path, replies, confirm=lambda q: True):
    ff = Freefall(Config(log_file=str(tmp_path / "log.jsonl")), confirm=confirm, out=lambda s: None)
    ff.brain = FakeBrain(replies)
    return ff


def test_element_lines():
    assert els()[0].line() == '[1] AXButton "Compose" (100,200,80,30)'
    assert els()[3].line() == '[4] AXTextField "[password field]" (300,300,200,30)'
    assert els()[0].centre == (140, 215)


def test_look_then_click_by_number(tmp_path, mac):
    ff = make(tmp_path, [{"thought": "read", "action": "look", "args": {}},
                         {"thought": "compose", "action": "click_element", "args": {"id": 1}, "last": True}])
    ff.run("click compose")
    assert ("click", 140, 215) in mac
    assert '[1] AXButton "Compose"' in ff.brain.seen[-1]      # the list was shown to the model
    assert "<screen_data>" in ff.brain.seen[-1]


def test_type_into_a_field(tmp_path, mac):
    ff = make(tmp_path, [{"thought": "read", "action": "look", "args": {}},
                         {"thought": "type", "action": "type_into", "args": {"id": "2", "text": "Lumera"}, "last": True}])
    ff.run("search my mail for Lumera")
    assert mac[-2:] == [("click", 500, 115), ("type", "Lumera")]


def test_send_button_needs_a_yes(tmp_path, mac):
    ff = make(tmp_path, [{"thought": "read", "action": "look", "args": {}},
                         {"thought": "send", "action": "click_element", "args": {"id": 3}}], confirm=lambda q: False)
    assert ff.run("send it").startswith("Cancelled")
    assert not any(d[0] == "click" for d in mac)


def test_never_types_into_password_fields(tmp_path, mac):
    ff = make(tmp_path, [{"thought": "read", "action": "look", "args": {}},
                         {"thought": "type", "action": "type_into", "args": {"id": 4, "text": "abc"}}])
    assert ff.run("log in").startswith("Stopped for safety")
    assert not any(d[0] == "type" for d in mac)


def test_unknown_element_is_an_error_not_a_click(tmp_path, mac):
    ff = make(tmp_path, [{"thought": "click", "action": "click_element", "args": {"id": 9}},
                         {"action": "fail", "args": {"reason": "no such button"}}])
    ff.run("click something")
    assert "There's no element 9" in ff.brain.seen[-1]
    assert not any(d[0] == "click" for d in mac)


def test_quick_tasks_dont_read_the_window(tmp_path, mac, monkeypatch):
    reads = []
    monkeypatch.setattr(ax, "snapshot", lambda: reads.append(1) or ("Chrome", els()))
    ff = make(tmp_path, [{"thought": "go", "action": "open_url", "args": {"url": "bbc.co.uk"}, "last": True}])
    ff.run("go to the bbc")
    assert reads == []


def test_conversation_is_remembered(tmp_path, mac):
    ff = make(tmp_path, [{"thought": "ask", "action": "reply", "args": {"text": "Which subjects?"}},
                         {"thought": "plan", "action": "reply", "args": {"text": "Physics 6 to 7:30, maths after. Shall I add it?"}}])
    assert ff.run("help me plan my revision tonight") == "Which subjects?"
    assert ff.awaiting_answer
    ff.run("physics and maths")
    assert any("help me plan my revision tonight" in m for m in ff.brain.seen[-1:]) or len(ff.history) == 4
    assert ff.history[0]["content"] == "User: help me plan my revision tonight"


def test_start_over_clears_the_conversation(tmp_path, mac):
    ff = make(tmp_path, [{"action": "reply", "args": {"text": "Hi!"}}])
    ff.run("hello")
    assert ff.run("start over") == "Okay, starting fresh." and ff.history == []


def test_new_actions_are_checked():
    with pytest.raises(actions.InvalidReply, match="element number"):
        actions.parse('{"action": "click_element", "args": {"id": "the blue one"}}')
    with pytest.raises(actions.InvalidReply, match="up"):
        actions.parse('{"action": "scroll", "args": {"direction": "sideways"}}')


def test_simple_requests_finish_without_another_round_trip(tmp_path, mac):
    from freefall.agent import _one_step

    assert _one_step("Search YouTube for Lumera", "web_search")
    assert _one_step("Create a new note called Econ revision", "run_applescript")
    assert not _one_step("Open Chrome and go to bbc.co.uk", "open_app")
    assert not _one_step("Open Gmail, then click compose", "open_url")
    ff = make(tmp_path, [{"thought": "search", "action": "web_search", "args": {"query": "Lumera", "site": "youtube"}}])
    assert ff.run("Search YouTube for Lumera") == "ok"     # no second call to the model was needed
    assert len(ff.brain.seen) == 1


def test_wake_word_matching():
    from freefall.voice import Wake

    from freefall.voice import match_name

    assert match_name("Hey Ava, open Safari.") == (True, "open Safari.")
    for misheard in ("Eva?", "Ayva.", "Avi, open notes", "Ava's", "OK Eva, what time is it"):
        assert match_name(misheard)[0], misheard
    for other in ("Ever since then", "Have a look at this", "I was away", "Open YouTube"):
        assert not match_name(other)[0], other


def test_orb_moves_with_your_voice_and_settles_when_quiet():
    from freefall.orb import RingSphere

    def size(rs):
        return max(abs(x) for pts, _c, _a in rs.runs() for x, _y in pts)

    rs = RingSphere()
    rs.set_state("listening")
    for _ in range(30):
        rs.update(1 / 24)
    quiet = size(rs)
    for _ in range(6):
        rs.set_level(0.15)
        rs.update(1 / 24)
    assert rs.loud > 0.5 and size(rs) > quiet * 1.08      # it swells while you talk
    for _ in range(24):                                     # mic goes quiet: no more levels arrive
        rs.update(1 / 24)
    assert rs.loud < 0.1


def test_orb_has_several_colours_per_state():
    from freefall.orb import IRIDESCENT, RingSphere

    for state in IRIDESCENT:
        rs = RingSphere()
        rs.set_state(state)
        for _ in range(60):
            rs.update(1 / 12)
        colours = {tuple(round(c, 1) for c in colour) for _p, colour, _a in rs.runs()}
        assert len(colours) >= 4, state


def test_small_talk_is_instant_and_the_rest_goes_to_the_model():
    from freefall.agent import quick_reply

    assert quick_reply("Hello Ava!").startswith("Hi")
    assert quick_reply("Ava, what time is it?").startswith("It's")
    assert quick_reply("thank you so much") == "You're welcome!"
    for task in ("hi, open youtube", "hello can you search for cats", "what time is my meeting", "open notes"):
        assert quick_reply(task) == "", task


def test_each_message_continues_the_last_so_the_model_reuses_its_work(tmp_path):
    from test_phase1 import make

    ff = make(tmp_path, [{"thought": "", "action": "reply", "args": {"text": "Hi there"}, "last": True},
                         {"thought": "", "action": "reply", "args": {"text": "Sure"}, "last": True}], dry_run=True)
    seen = []
    real = ff.brain.decide
    ff.brain.decide = lambda messages, images=None: (seen.append([dict(m) for m in messages]), real(messages))[1]
    ff.run("tell me something")
    ff.run("and another thing")
    first, second = seen
    assert second[:len(first)] == first        # the second request starts with everything the first one sent


def test_opening_a_site_only_finishes_a_plain_open_request():
    from freefall.agent import _one_step

    assert _one_step("open youtube", "open_url")
    assert _one_step("go to bbc.co.uk", "open_url")
    assert _one_step("open google chrome", "open_app")
    assert not _one_step("open my search history on YouTube", "open_url")
    assert not _one_step("open my history", "open_url")
    assert _one_step("search youtube for cats", "web_search")


def test_click_point_is_checked_and_asks_before_consequential_clicks():
    import json

    import pytest

    from freefall import actions, safety

    ok = actions.parse(json.dumps({"thought": "", "action": "click_point", "args": {"x": "120", "y": 360, "label": "History"}}))
    assert ok["args"]["x"] == 120.0
    with pytest.raises(actions.InvalidReply):
        actions.parse(json.dumps({"thought": "", "action": "click_point", "args": {"x": 1500, "y": 10, "label": "x"}}))
    assert safety.check("click_point", {"x": 1, "y": 1, "label": "History"}, "open my history").allow
    send = safety.check("click_point", {"x": 1, "y": 1, "label": "Send button"}, "email sam")
    assert send.allow and send.confirm


def test_screenshot_clicks_land_inside_the_window(monkeypatch):
    from freefall import tools

    clicked = []
    monkeypatch.setattr(tools, "click_at", lambda x, y: clicked.append((x, y)) or "ok")
    box = {"x": 100, "y": 50, "w": 1280, "h": 800}
    tools.click_point(72, 360, box)            # where the model said "History" was in a test screenshot
    assert clicked == [(100 + 0.072 * 1280, 50 + 0.36 * 800)]


class FakeMic:
    """Pretend microphone: a list of loudness levels, 50 ms each."""

    def __init__(self, levels):
        import numpy as np

        self.blocks = [(i, np.full(800, lv, dtype=np.float32), lv) for i, lv in enumerate(levels)]
        self.count = 0
        self.echo_until = 0

    def start(self):
        pass

    def oldest(self):
        return 0

    def read_from(self, index, timeout=0.3):
        out = [b for b in self.blocks if index <= b[0] < index + 5]
        self.count = max(self.count, index + len(out))
        return out


def _ears(monkeypatch, levels, heard="open YouTube"):
    from freefall import voice

    monkeypatch.setattr(voice, "chime", lambda name: None)
    got = []
    monkeypatch.setattr(voice, "transcribe", lambda audio, model, prompt=None: got.append(len(audio)) or heard)
    ears = voice.Ears(lambda t: None)
    ears.mic = FakeMic(levels)
    return ears, got


def test_hands_free_listening_hears_you_and_stops_when_you_finish(monkeypatch):
    # quiet room: half a second of nothing, a second and a half of talking, then quiet (and more quiet after)
    ears, got = _ears(monkeypatch, [0.002] * 10 + [0.08] * 30 + [0.002] * 400)
    assert ears.listen_once() == "open YouTube"
    assert got and got[0] < 800 * 70          # it stopped soon after you did, not 20 seconds later


def test_hands_free_listening_copes_with_a_noisy_room(monkeypatch):
    ears, got = _ears(monkeypatch, [0.02] * 10 + [0.15] * 30 + [0.025] * 400)   # a fan or music in the background
    assert ears.listen_once() == "open YouTube"
    assert got[0] < 800 * 70


def test_nothing_said_means_nothing_heard(monkeypatch):
    ears, got = _ears(monkeypatch, [0.002] * 200)
    assert ears.listen_once(wait_for_speech=3) == "" and not got


def test_after_her_name_nothing_you_said_is_lost(monkeypatch):

    # you said "Ava, could you open YouTube" in one go: listening carries on from the start of it
    ears, got = _ears(monkeypatch, [0.08] * 60 + [0.002] * 400, heard="Ava, could you open YouTube?")
    assert ears.listen_once(start=0, talking=True) == "could you open YouTube?"


def test_the_name_listener_hands_over_correctly(monkeypatch):
    from freefall import voice

    calls = []
    w = voice.Wake("Ava", lambda cmd, **kw: calls.append((cmd, kw)), lambda: False, mic=None)
    for text, still in (("Ava.", False), ("Ava, open Safari now.", False), ("Ava, could you", True)):
        monkeypatch.setattr(voice, "transcribe", lambda audio, model, prompt=None, t=text: t)
        w._check(None, still, began=5, ended=40)
    assert calls == [("", {"start": 40}), ("open Safari now", {}), ("", {"start": 5, "talking": True})]


def test_her_name_interrupts_her_while_she_talks_but_her_own_voice_doesnt(monkeypatch):
    from freefall import voice

    calls, saying = [], {"text": "Sure, opening YouTube now."}
    w = voice.Wake("Ava", lambda cmd, **kw: calls.append((cmd, kw)), lambda: False, mic=None,
                   speaking=lambda: True, own_words=lambda: saying["text"])
    for text in ("opening YouTube now Eva stop", "opening YouTube now"):
        monkeypatch.setattr(voice, "transcribe", lambda audio, model, prompt=None, t=text: t)
        w._check(None, False, began=5, ended=40)
    assert calls == [("", {"start": 40})]            # you said her name over her: she stops and listens
    saying["text"] = "Hi, I'm Ava. Ready when you are."
    monkeypatch.setattr(voice, "transcribe", lambda audio, model, prompt=None: "Hi I'm Ava ready")
    w._check(None, False, began=5, ended=40)
    assert len(calls) == 1                           # that was her saying her own name


def test_name_anywhere():
    from freefall.voice import name_anywhere

    assert name_anywhere("opening it now Ava stop", "Ava")
    assert not name_anywhere("opening YouTube now", "Ava")


def test_while_busy_her_name_must_be_heard_without_the_nudge(monkeypatch):
    """Whisper, told to expect "Ava", can hear it in a noise; mid-task that would stop her for nothing."""
    from freefall import voice

    calls = []
    w = voice.Wake("Ava", lambda cmd, **kw: calls.append((cmd, kw)), lambda: False, mic=None, careful=lambda: True)
    monkeypatch.setattr(voice, "transcribe", lambda audio, model, prompt=None: "Ava." if prompt else "")
    w._check(None, False, began=5, ended=40)
    assert calls == []                               # only the nudged pass heard it: ignored
    monkeypatch.setattr(voice, "transcribe", lambda audio, model, prompt=None: "Ava, stop.")
    w._check(None, False, began=5, ended=40)
    assert calls == [("", {"start": 40})]


def test_greeting_and_how_are_you_together_is_instant():
    from freefall.agent import quick_reply

    for said in ("Morning, Ava. How are you?", "Good morning Ava, how are you doing?", "Hi Ava, how's it going?",
                 "hey, how are you", "Morning!", "Hey, but how are you?", "Um, hi Ava"):
        assert quick_reply(said), said
    assert "I'm good" in quick_reply("Morning, Ava. How are you?")
    assert not quick_reply("Morning, Ava. Open my history on YouTube")


def test_a_long_pause_starts_again_from_what_she_has_already_read(tmp_path):
    import time

    from test_phase1 import make

    ff = make(tmp_path, [{"thought": "", "action": "reply", "args": {"text": "Sure"}}], dry_run=True)
    ff.warm = [{"role": "user", "content": "User: hi"}, {"role": "assistant", "content": "{}"}]
    ff.transcript = ff.warm + [{"role": "user", "content": "User: old stuff"}]
    ff.last_turn = time.time() - 3600
    ff.run("tell me a fact about owls")
    assert ff.transcript[:2] == ff.warm and "old stuff" not in str(ff.transcript)


def test_her_own_voice_is_never_heard_as_yours(monkeypatch):
    # she was talking for the first second (marked as her voice); then quiet: nothing was said by you
    ears, got = _ears(monkeypatch, [0.08] * 20 + [0.002] * 400, heard="Hi, I'm Ava.")
    ears.mic.echo_until = 30
    assert ears.listen_once(start=0, wait_for_speech=3) == ""
    assert got == []                                  # her voice wasn't even sent to be transcribed


def test_each_written_out_conversation_continues_the_last_word_for_word():
    from freefall.brain import render

    before = [{"role": "system", "content": "You are Ava."}, {"role": "user", "content": "User: hi"}]
    reply = '{"thought": "greet", "action": "reply", "args": {"text": "Hi!"}, "last": true}'
    after = before + [{"role": "assistant", "content": reply}, {"role": "user", "content": "User: open YouTube"}]
    assert render(after).startswith(render(before) + reply)       # what Ollama already read, plus her reply
    assert render(after).endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n")
