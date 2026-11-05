"""Offline Mermaid rendering when installed, otherwise explicit structural syntax checks."""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def check_mermaid(block):
    cleaned = re.sub(r'"[^"\n]*"', '"label"', block)
    if not cleaned.startswith(("flowchart ", "sequenceDiagram")):
        raise ValueError("Unsupported Mermaid diagram header")
    for left, right in [("(", ")"), ("[", "]"), ("{", "}")]:
        if cleaned.count(left) != cleaned.count(right):
            raise ValueError("Unbalanced Mermaid delimiters")
    if block.count("subgraph ") + len(
        re.findall(r"^\s*(?:loop|alt|opt)\b", block, re.M)
    ) != len(re.findall(r"^\s*end\s*$", block, re.M)):
        raise ValueError("Unbalanced Mermaid blocks")
    cli = shutil.which("mmdc")
    cached = list(
        (Path.home() / ".npm/_npx").glob(
            "*/node_modules/@mermaid-js/mermaid-cli/src/cli.js"
        )
    )
    command = (
        [cli]
        if cli
        else [shutil.which("node"), str(cached[0])]
        if cached and shutil.which("node")
        else None
    )
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if command and chrome.exists():
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "diagram.mmd").write_text(block)
            (path / "browser.json").write_text(
                json.dumps(
                    dict(
                        executablePath=str(chrome),
                        pipe=True,
                        args=[
                            "--no-sandbox",
                            "--disable-background-networking",
                            "--host-resolver-rules=MAP * ~NOTFOUND",
                        ],
                    )
                )
            )
            result = subprocess.run(
                [
                    *command,
                    "-q",
                    "-p",
                    str(path / "browser.json"),
                    "-i",
                    str(path / "diagram.mmd"),
                    "-o",
                    str(path / "diagram.svg"),
                ],
                capture_output=True,
                text=True,
                timeout=45,
            )
            if result.returncode:
                raise ValueError(result.stderr)
        return "mermaid-cli parse and render"
    return "structural syntax fallback (native renderer unavailable)"


def prose_metrics(text):
    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    prose = "\n".join(
        line
        for line in prose.splitlines()
        if not line.lstrip().startswith(("|", "#", "<!--", "!["))
    )
    prose = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", prose)
    sentences = [
        s.strip() for s in re.split(r"(?<=[.!?])\s+|\n\s*\n", prose) if s.strip()
    ]
    counts = [len(re.findall(r"\b[\w’'-]+\b", s)) for s in sentences]
    return dict(
        prose_words=len(re.findall(r"\b[\w’'-]+\b", prose)),
        sentences=len(counts),
        long_sentences=sum(n > 30 for n in counts),
        longest_sentence=max(counts, default=0),
        long_fraction=sum(n > 30 for n in counts) / max(1, len(counts)),
    )
