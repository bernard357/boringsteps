#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "torch==2.15.0",
#   "transformers==5.24.1",
#   "huggingface_hub==2.5.0",
#   "pydantic==2.14.4",
# ]
# ///
"""Score Boring Steps posts with local AI-text detectors, crash-safe.

The engines are classifiers taken from sloptotal (MIT) at a pinned commit.
Each post gets a position between two baselines: the author's manually
written texts (0 = human) and unedited AI drafts (1 = AI). The position is a
relative reading, never a pass/fail threshold.

Crash-safety rules, from two earlier crashes of Python on Apple silicon:
  - download phase first, everything complete before anything is loaded;
  - scoring runs offline (HF_HUB_OFFLINE, TRANSFORMERS_OFFLINE);
  - CPU only: CUDA hidden, MPS never used, and the device is asserted;
  - one engine at a time, each in its own subprocess, with a timeout;
  - after each engine, a new Python-*.ips crash report rejects it and stops
    the run, without retry.

Usage:
    uv run scripts/ai_score.py             # download, then score
    uv run scripts/ai_score.py download    # download phase only
    uv run scripts/ai_score.py score       # offline scoring only
"""

from __future__ import annotations

import json
import os
import re
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / ".ai-score"
HF_HOME = WORK / "hf"
SLOPTOTAL = WORK / "sloptotal"
SLOPTOTAL_URL = "https://github.com/pablocaeg/sloptotal.git"
SLOPTOTAL_SHA = "eaff965825ab24a0c1c75e5f2dfa6009977bfdeb"
ENGINES = {
    "desklib": {
        "label": "Desklib DeBERTa-v3-large (MIT)",
        "module": "app.engines.classifier_desklib",
        "cls": "ClassifierDesklibEngine",
        "repo": "desklib/ai-text-detector-v1.01",
    },
    "fakespot": {
        "label": "Fakespot RoBERTa-base (Apache-2.0)",
        "module": "app.engines.classifier_fakespot",
        "cls": "ClassifierFakespotEngine",
        "repo": "fakespot-ai/roberta-base-ai-text-detection-v1",
    },
}
DOCS = ROOT / "documentation"
HUMAN = ROOT / "fixtures" / "ai-score" / "human"
AI = ROOT / "fixtures" / "ai-score" / "ai"
REPORT = WORK / "report.md"
CRASH_DIR = Path.home() / "Library" / "Logs" / "DiagnosticReports"
TIMEOUT = int(os.environ.get("AI_SCORE_TIMEOUT", "1800"))
NOT_POSTS = {
    "index.md",
    "about.md",
    "blog-structure.md",
    "identity.md",
    "history.md",
    "rendering-test.md",
}
MIN_SENTENCE_WORDS = 12


def download() -> None:
    """Fetch the engine code and every model, completely, before scoring."""
    WORK.mkdir(exist_ok=True)
    if not SLOPTOTAL.exists():
        subprocess.run(
            ["git", "clone", "-q", SLOPTOTAL_URL, str(SLOPTOTAL)], check=True
        )
    subprocess.run(
        ["git", "-C", str(SLOPTOTAL), "checkout", "-q", SLOPTOTAL_SHA],
        check=True,
    )
    os.environ["HF_HOME"] = str(HF_HOME)
    from huggingface_hub import snapshot_download

    for engine in ENGINES.values():
        snapshot_download(
            engine["repo"],
            allow_patterns=["*.json", "*.txt", "*.model", "model.safetensors"],
        )
    print(f"downloaded sloptotal {SLOPTOTAL_SHA[:7]} and the models")


def body(path: Path) -> str:
    """Return the prose of a page: no header lines, frontmatter or code."""
    text = path.read_text()
    if path.is_relative_to(ROOT / "fixtures"):
        text = text.split("\n\n", 1)[1]  # header lines end at the first blank
    elif text.startswith("---\n"):
        text = text.split("\n---\n", 1)[1]
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^[#>\-*|\s]+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[`*_]", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def posts() -> list[Path]:
    found = []
    for path in sorted(DOCS.glob("*.md")):
        if path.name in NOT_POSTS:
            continue
        head = path.read_text().split("\n---\n", 1)[0]
        if re.search(r"^date:", head, flags=re.MULTILINE):
            found.append(path)
    return found


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p for p in parts if len(p.split()) >= MIN_SENTENCE_WORDS]


def worker(key: str) -> None:
    """Engine subprocess: read texts on stdin, write the engine's scores."""
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        CUDA_VISIBLE_DEVICES="",
        HF_HOME=str(HF_HOME),
    )
    sys.path.insert(0, str(SLOPTOTAL))
    import importlib

    import torch

    assert not torch.cuda.is_available(), "CUDA must be hidden"
    torch.set_num_threads(int(os.environ.get("AI_SCORE_THREADS", "1")))
    from app.autoconfig import get_device

    device = get_device()
    assert device == "cpu", f"engine selected {device}, refusing to run"
    spec = ENGINES[key]
    module = importlib.import_module(spec["module"])
    engine = getattr(module, spec["cls"])()

    def probability(text: str) -> float:
        result = engine.analyze(text)
        if "failed" in result.details.lower():
            # the engine would otherwise report a plausible-looking 0.0
            raise RuntimeError(result.details)
        return float(result.score)

    request = json.load(sys.stdin)
    out = {}
    for name, text in request["texts"].items():
        item = {"score": probability(text), "sentences": []}
        if name in request["detail"]:
            item["sentences"] = [
                [probability(s), s] for s in sentences(text)
            ]
        out[name] = item
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    unit = 1e9 if sys.platform == "darwin" else 1e6  # bytes vs kilobytes
    print(json.dumps({"results": out, "peak_gb": peak / unit}))


def crash_reports() -> set[str]:
    if not CRASH_DIR.exists():
        return set()
    return {p.name for p in CRASH_DIR.glob("Python-*.ips")}


def run_engine(key: str, request: dict) -> dict:
    """Run one engine alone; exit on timeout, failure or new crash report."""
    before = crash_reports()
    started = time.time()
    try:
        done = subprocess.run(
            [sys.executable, __file__, "--worker", key],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        sys.exit(f"{key} rejected: no result within {TIMEOUT}s")
    new = sorted(crash_reports() - before)
    if new:
        sys.exit(f"{key} rejected, new crash reports: {', '.join(new)}")
    if done.returncode != 0:
        sys.exit(f"{key} rejected: exit {done.returncode}\n{done.stderr[-2000:]}")
    out = json.loads(done.stdout.strip().splitlines()[-1])
    out["seconds"] = time.time() - started
    return out


def score() -> None:
    if not (HF_HOME.exists() and SLOPTOTAL.exists()):
        sys.exit("nothing downloaded yet: run the download phase first")
    calibration = {f"human/{p.name}": p for p in sorted(HUMAN.glob("*.md"))}
    calibration |= {f"ai/{p.name}": p for p in sorted(AI.glob("*.md"))}
    targets = {f"post/{p.name}": p for p in posts()}
    texts = {k: body(p) for k, p in (calibration | targets).items()}
    request = {"texts": texts, "detail": list(targets)}
    runs = {}
    for key in ENGINES:
        runs[key] = run_engine(key, request)
        print(f"{key}: {runs[key]['seconds']:.0f}s, peak {runs[key]['peak_gb']:.1f} GB")
    useful = write_report(runs, list(calibration), list(targets))
    print(f"report: {REPORT}; no new crash report during the run")
    if not useful:
        sys.exit("no engine separates the two baselines: see the report")


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def write_report(runs: dict, calibration: list[str], targets: list[str]) -> bool:
    lines = [
        "# AI score report",
        "",
        f"Engines come from sloptotal `{SLOPTOTAL_SHA[:7]}`, run on CPU, "
        "offline, one at a time, with no new Python crash report. Each "
        "engine returns an AI probability from 0 to 1. Position: 0 = mean "
        "of the human baseline, 1 = mean of the AI baseline. It is a "
        "relative reading, not a pass/fail threshold: detectors show false "
        "positives on human text and miss edited AI text.",
    ]
    any_useful = False
    for key, run in runs.items():
        res = run["results"]
        human = [res[k]["score"] for k in calibration if k.startswith("human/")]
        ai = [res[k]["score"] for k in calibration if k.startswith("ai/")]
        low, high = mean(human), mean(ai)
        gap = high - low
        # the baselines must not overlap: every AI text above every human one
        separates = min(ai) > max(human)
        any_useful |= separates
        lines += [
            "",
            f"## {ENGINES[key]['label']}",
            "",
            f"Run {run['seconds']:.0f}s, peak memory {run['peak_gb']:.1f} GB. "
            f"Human mean {low:.3f} (n={len(human)}), AI mean {high:.3f} "
            f"(n={len(ai)}). "
            + (
                "The baselines separate."
                if separates
                else "WARNING: the baselines overlap, so positions from this "
                "engine are not reliable."
            ),
            "",
            "| Text | Score | Position |",
            "| --- | ---: | ---: |",
        ]

        def position(v: float, low=low, gap=gap) -> str:
            return f"{(v - low) / gap:.2f}" if gap > 0 else "n/a"

        for k in calibration:
            lines.append(f"| {k} | {res[k]['score']:.3f} | {position(res[k]['score'])} |")
        lines += ["", "| Post | Score | Position |", "| --- | ---: | ---: |"]
        ranked = sorted(targets, key=lambda k: -res[k]["score"])
        for k in ranked:
            lines.append(f"| {k} | {res[k]['score']:.3f} | {position(res[k]['score'])} |")
        lines += ["", "Most AI-like sentences per post:", ""]
        for k in ranked:
            top = sorted(res[k]["sentences"], reverse=True)[:3]
            if top:
                lines.append(f"- {k}")
                lines += [f"  - {v:.2f}: {s[:200]}" for v, s in top]
    REPORT.write_text("\n".join(lines) + "\n")
    return any_useful


def main() -> None:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--worker":
        worker(args[1])
    elif args in ([], ["download"]):
        download()
        if not args:
            score()
    elif args == ["score"]:
        score()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
