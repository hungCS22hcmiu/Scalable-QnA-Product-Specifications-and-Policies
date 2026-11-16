"""Parse one check sheet into products (fields) and tasks, in sheet order. Formatting only."""

import re
from pathlib import Path


def parse(path: Path):
    lines = Path(path).read_text().splitlines()
    products: dict[str, dict] = {}
    tasks: list[dict] = []
    cur = None
    task = None
    for line in lines:
        m = re.match(r"^## `([^`]+)` · (.*)$", line)
        if m:
            cur = m.group(1)
            nm = re.search(r"short name \*\*(.+)\*\*$", m.group(2))
            products[cur] = {"name": nm.group(1) if nm else "", "fields": []}
            task = None
            continue
        m = re.match(r"^- \*\*([^*]+)\*\*: (.*)$", line)
        if m and cur and task is None:
            products[cur]["fields"].append((m.group(1), " ".join(m.group(2).split())))
            continue
        m = re.match(r"^### `([a-z]+:[^`]+)`", line)
        if m:
            key = m.group(1)
            task = {"key": key, "type": key.split(":", 1)[0], "product": cur, "query": "", "other": None}
            tasks.append(task)
            continue
        if task is not None and line.startswith("Query: "):
            task["query"] = line[7:]
        elif task is not None and line.startswith("The other product's answer to its own version: "):
            task["other"] = line[len("The other product's answer to its own version: "):]
    return products, tasks
