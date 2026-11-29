"""Recipe for the self-check add-on: every kind of chain step, including a crash and a hang
in the middle. addoncanary.py must restart Blender after each and still reach the last steps."""
from chain import Check, Prep, Test

GUI = False
SETTLE = 1.0


def mark_fallback(ctx):
    ctx.data["fallback"] = True


def fallback_ran(ctx):
    assert ctx.data.get("fallback"), "fallback of the crashed step did not run"


STEPS = [
    Test("ok1", "canary_selftest.ok"),
    Test("crash", "canary_selftest.crash", fallback=mark_fallback),
    Check("fallback_ran", fallback_ran, label="state rebuilt by the fallback after the crash"),
    Test("fail", "canary_selftest.fail"),
    Test("handler", "canary_selftest.handler_error"),
    Prep("prep", lambda ctx: None),
    Test("hang", "canary_selftest.hang"),
    Test("ok2", "canary_selftest.ok"),
    Test("skipped", "canary_selftest.ok", when=lambda ctx: False),
]

EXPECTED = {"ok1": "OK", "crash": "CRASH", "fallback_ran": "OK", "fail": "ERROR",
            "handler": "CONSOLE_ERROR", "prep": "OK", "hang": "TIMEOUT", "ok2": "OK", "skipped": "SKIPPED"}
