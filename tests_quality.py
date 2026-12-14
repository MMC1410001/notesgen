"""Tests for routing short lectures to a smaller model.

Run: python3 tests_quality.py
"""

FAILURES = []


def check(label, condition, detail=""):
    if condition:
        print(f"  ok    {label}")
    else:
        FAILURES.append(label)
        print(f"  FAIL  {label}  {detail}")


GOOD_NOTES = """### Summary
**Objective:** loops.
""" + "word " * 400 + """
### Cheat-sheet
```python
for i in range(3):
    print(i)
```
### Recall
""" + "".join(f"**Q:** q{i}\n**A:** a{i}\n\n" for i in range(6)) + """
### Code walkthrough
Step one prints `i`.
"""


def test_quality_gate():
    print("\nquality.check")
    from notesgen import quality

    transcript = "we talk about loops " * 150   # 600 words, no code
    check("passes complete notes", quality.check(GOOD_NOTES, 600, transcript) == [],
          str(quality.check(GOOD_NOTES, 600, transcript)))

    missing = GOOD_NOTES.replace("### Recall", "### Questions")
    check("fails a renamed heading", quality.check(missing, 600, transcript))
    extra = GOOD_NOTES.replace("### Code walkthrough", "### Extra\n\n### Code walkthrough")
    check("fails an extra heading", quality.check(extra, 600, transcript))
    check("ignores # comments inside code",
          quality.check(GOOD_NOTES.replace("print(i)", "# comment\n    print(i)"),
                        600, transcript) == [])
    few = GOOD_NOTES.replace("**Q:** q5", "q5")
    check("fails too few recall questions", quality.check(few, 600, transcript))
    check("fails notes too short for the transcript",
          quality.check(GOOD_NOTES, 4000, "word " * 4000))

    codey = "def print import return " * 150
    no_code = GOOD_NOTES.replace("Step one prints `i`.", "_No code in this lecture._")
    check("fails 'no code' on a code heavy transcript", quality.check(no_code, 600, codey))
    check("allows 'no code' on a talk", quality.check(no_code, 600, transcript) == [])


def test_routing():
    print("\ngenerate.write_lecture")
    from notesgen import engine, generate, quality
    from notesgen.providers import Result

    off = quality.Routing("opus")
    check("off by default", off.pick(100) == "opus")
    on = quality.Routing("opus", "sonnet", 1500)
    check("short lecture goes light", on.pick(1500) == "sonnet")
    check("long lecture stays on main", on.pick(1501) == "opus")

    calls = []
    real = engine.call

    def fake(replies):
        def call(prompt, *, model=None, **_):
            calls.append(model)
            return Result(text=replies[model], cost_usd=0.5, duration_ms=10)
        return call

    transcript = "we talk about loops " * 150
    try:
        engine.call = fake({"sonnet": GOOD_NOTES, "opus": "opus notes"})
        calls.clear()
        result, used, escalated = generate.write_lecture("p", 600, transcript, on)
        check("keeps light notes that pass", (used, escalated, calls) == ("sonnet", False, ["sonnet"]),
              f"{used} {escalated} {calls}")

        engine.call = fake({"sonnet": "### Summary\nshort", "opus": GOOD_NOTES})
        calls.clear()
        result, used, escalated = generate.write_lecture("p", 600, transcript, on)
        check("rewrites with the main model when light falls short",
              (used, escalated, calls, result.text) == ("opus", True, ["sonnet", "opus"], GOOD_NOTES),
              f"{used} {escalated} {calls}")
        check("reports the cost of both calls", result.cost_usd == 1.0, str(result.cost_usd))

        calls.clear()
        result, used, escalated = generate.write_lecture("p", 3000, transcript, on)
        check("never checks main model notes", (used, escalated, calls) == ("opus", False, ["opus"]))
    finally:
        engine.call = real


def test_compare_summary():
    print("\ncompare.summarise")
    from notesgen import compare

    def row(words, overall, gate=()):
        return {"band": compare.band_of(words), "gate_problems": list(gate),
                "verdict": {"overall": overall}, "cost_usd": 0.1}

    rows = [row(500, "equal"), row(600, "light"),
            row(1000, "equal"), row(1200, "equal"), row(1300, "strong", ["short"]),
            row(2000, "strong"), row(2100, "equal")]
    report = compare.summarise(rows, light="sonnet", strong="opus")
    check("a loss after a failed gate does not count",
          report["bands"][1]["strong_better"] == 0)
    check("stops at the first band with a loss",
          report["suggested_light_max_words"] == 1499, str(report["suggested_light_max_words"]))
    lost = compare.summarise([row(500, "strong"), row(600, "equal")], light="s", strong="o")
    check("suggests 0 when the shortest band loses", lost["suggested_light_max_words"] == 0)

    cut = '{"accuracy": "equal", "coverage": "A", "cheat_sheet": "A", "recall": "a", ' \
          '"code": "B", "overall": "A", "reason": "A slips on `x` where the "instructor'
    v = compare._verdict(cut)
    check("reads verdicts from a reply cut short", (v["recall"], v["code"]) == ("a", "B"), str(v))



def main():
    print("notesgen quality tests")
    for fn in (test_quality_gate, test_routing, test_compare_summary):
        fn()
    print()
    if FAILURES:
        print(f"{len(FAILURES)} failure(s):")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    print("all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
