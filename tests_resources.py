"""Tests for the instructor's files and links.

Run: python3 tests_resources.py
"""

import io
import json
import tempfile
from pathlib import Path

from notesgen import assemble, resources
from notesgen.discover import discover
from notesgen.manifest import Manifest

FAILURES = []


def check(label, condition, detail=""):
    if condition:
        print(f"  ok    {label}")
    else:
        FAILURES.append(label)
        print(f"  FAIL  {label}  {detail}")


def main():
    print("notesgen resources tests")
    root = Path(tempfile.mkdtemp()) / "Course"
    (root / "01-Day 1").mkdir(parents=True)
    header = "Course: Course\nChapter: Day 1\nLecture: {t}\n" + "-" * 40 + "\n\n"
    for name in ("01-Intro", "02-Plain"):
        (root / "01-Day 1" / f"{name}.txt").write_text(header.format(t=name[3:]) + "hello " * 60)
    (root / ".source").write_text("my-course")
    (root / resources.RESOURCES_FILE).write_text(json.dumps({"01-Day 1/01-Intro": {
        "lecture_id": 11, "resources": [
            {"kind": "file", "title": "Slides.pdf", "filename": "Slides.pdf",
             "url": "https://att-c.udemycdn.com/a"},
            {"kind": "file", "title": "Gone.zip", "filename": "Gone.zip", "url": ""},
            {"kind": "link", "title": "Repl", "url": "https://replit.com/@x"},
        ]}}))

    data = resources.load(root)
    sections = discover(root)
    out = Path(tempfile.mkdtemp())
    manifest = Manifest(out / "manifest.json")
    calls = []

    def opener(url, timeout):
        calls.append(url)
        return io.BytesIO(b"%PDF-1")

    stats = resources.download(data, sections, out, manifest, opener=opener)
    check("downloads files with a link", (stats["downloaded"], stats["failed"]) == (1, 1), str(stats))
    resources.download(data, sections, out, manifest, opener=opener)
    check("never downloads twice", len(calls) == 1)

    md_root = out / "md"
    note = md_root / "01-Day 1" / "01-Intro.md"
    note.parent.mkdir(parents=True)
    note.write_text("# 1.1 Intro\n\n### Summary\nnotes\n")
    resources.write_sidecars(data, sections, md_root, out, root, manifest)
    text = assemble.section_parts(md_root, sections[0])[0]
    check("links the local copy", "[Slides.pdf](../resources/01-Day%201/01-Intro/Slides.pdf)" in text, text)
    check("points a missing file to Udemy",
          "https://www.udemy.com/course/my-course/learn/lecture/11" in text, text)
    check("lists external links", "[Repl](https://replit.com/@x)" in text, text)

    manifest.record("__resource__/01-Day 1/01-Intro/Slides.pdf",
                    url="https://drive.google.com/file/d/9/view")
    resources.write_sidecars(data, sections, md_root, out, root, manifest)
    text = assemble.section_parts(md_root, sections[0])[0]
    check("links the Drive copy once uploaded", "drive.google.com/file/d/9/view" in text, text)

    print()
    if FAILURES:
        print(f"{len(FAILURES)} failure(s): {FAILURES}")
        return 1
    print("all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
