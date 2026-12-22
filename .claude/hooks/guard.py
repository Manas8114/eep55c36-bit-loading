"""Hook guardrails for the research invariants.

Phases (argv[1]):
  pre  -- PreToolUse: block edits to the frozen requirements.txt (hard pin).
  post -- PostToolUse: remind to re-run the 489-test suite when numeric code
          changes, and to check seed ranges when src/data.py changes.

The hook receives the tool event as JSON on stdin. A pre-hook blocks by
printing {"decision": "block", "reason": ...}; post-hook stdout is shown to
the model as a reminder. Nothing here is destructive; a failing command is
ignored by the harness.
"""
import json
import os
import sys

def main():
    phase = sys.argv[1] if len(sys.argv) > 1 else "post"
    event = json.load(sys.stdin)
    path = str(event.get("tool_input", {}).get("file_path", "")).replace(os.sep, "/")

    if phase == "pre" and path.endswith("requirements.txt"):
        print(json.dumps({"decision": "block",
                          "reason": "requirements.txt is frozen (numpy/matplotlib/pytest "
                                     "pins). Add a dependency only if the user explicitly "
                                     "asks for one."}))
        return

    if phase == "post":
        targets = ("/src/", "/tests/", "run_improvements.py", "run_experiments.py",
                   "_tie_check.py")
        if any(t in path for t in targets):
            msg = ("reminder: numeric code changed - run `python -m pytest -q` "
                   "(expect 521 passed; the frozen 3-page report quotes the 489 "
                   "shipped count by design); if any reported number moved, "
                   "re-check the doc counts (23 tie flags / 10 figures) in "
                   "README, docs/progress.md and report/report.txt.")
            if path.endswith("src/data.py"):
                msg += (" Also confirm the frozen seed ranges are untouched: "
                        "TEST_SEEDS 1000-1029, FRESH_SEEDS 2000-2029.")
            print(msg)

if __name__ == "__main__":
    main()
