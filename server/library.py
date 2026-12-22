import json
from datetime import datetime
from uuid import uuid4


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(path)


def load(path):
    if path.exists():
        data = json.loads(path.read_text())
        data.pop("questions", None)
        return data
    original = path.parent / "original-100.json"
    runs = []
    if original.exists():
        scores = json.loads(original.read_text())
        runs.append(
            {
                "id": "original",
                "name": "General knowledge · 100",
                "folder": "Benchmarks",
                "date": datetime.fromtimestamp(original.stat().st_mtime)
                .astimezone()
                .isoformat(),
                "scores": scores,
            }
        )
    library = {"runs": runs}
    write(path, library)
    return library


def record(library, results):
    first = next(iter(results.values()))
    entry = {
        "id": uuid4().hex,
        "name": f"{first['suite']} · {first['total']}",
        "folder": "Benchmarks",
        "date": datetime.now().astimezone().isoformat(),
        "scores": results,
    }
    return {**library, "runs": [entry, *library["runs"]]}


def field(data, key, limit):
    value = data[key]
    if (
        not isinstance(value, str)
        or not 0 < len(value.strip()) <= limit
        or any(ord(c) < 32 and c != "\n" for c in value)
    ):
        raise ValueError
    return value.strip()


def edit(library, action, data):
    items = list(library["runs"])
    if action == "/delete-folder":
        folder = field(data, "folder", 40)
        remaining = [r for r in items if r["folder"] != folder]
        if len(remaining) == len(items):
            raise ValueError
        return {**library, "runs": remaining}
    index = next((i for i, item in enumerate(items) if item["id"] == data["id"]), None)
    if index is None:
        raise ValueError
    if action == "/organize":
        items[index] = dict(
            items[index], name=field(data, "name", 80), folder=field(data, "folder", 40)
        )
    elif action == "/remove":
        items.pop(index)
    else:
        raise ValueError
    return {**library, "runs": items}


def answer_path(archive, entry):
    return archive.with_name("answers-" + entry["id"] + ".json")
