from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from .logic.rules import (  # noqa: E402
    CATEGORY_ORDER,
    DEFAULT_MIN_AGE,
    ID,
    Plan,
    apply_plan,
    check_folder,
    load_settings,
    plan_folder,
    resolve_folder,
    say,
    undo_run,
    list_runs,
)

NAME = "Download Sorter"
BETA = False

SETTINGS = {
    "folder": (str, "", "folder to sort; empty means the user's Downloads folder"),
    "min_age": (int, DEFAULT_MIN_AGE, "seconds a file must be old before it is sorted"),
}

def _effective(folder=None, min_age=None):
    saved = load_settings()
    if folder:
        chosen = str(folder)
    else:
        chosen = saved.get("folder", "")
    if min_age is None:
        age = saved.get("min_age", DEFAULT_MIN_AGE)
    else:
        age = int(min_age)
    return resolve_folder(chosen), age


def categories() -> list:
    return list(CATEGORY_ORDER)


def check() -> tuple:
    folder, _age = _effective()
    return check_folder(folder)


def _plan_items(plan: Plan) -> list:
    items = []
    for path in plan.files:
        items.append({
            "name": os.path.basename(path.src),
            "target": os.path.basename(os.path.dirname(path.dst)),
            "reason": "",
            "size": path.size,
        })
    for name, why in plan.skipped:
        if name.startswith("("):
            continue
        items.append({"name": name, "target": "", "reason": why, "size": 0})
    return items


def preview(folder=None, min_age=None) -> dict:
    chosen, age = _effective(folder, min_age)
    ok, why = check_folder(chosen)
    if not ok:
        return {"files": [], "checked": 0, "error": why}
    plan = plan_folder(chosen, age)
    items = _plan_items(plan)
    return {
        "files": items,
        "checked": len(items),
        "moved": len(plan.files),
        "skipped": len(plan.skipped),
    }


def start(folder=None, min_age=None) -> dict:
    chosen, age = _effective(folder, min_age)
    ok, why = check_folder(chosen)
    if not ok:
        return {"text": why, "actions": [], "data": {}, "error": True}
    plan = plan_folder(chosen, age)
    if not plan.files:
        return {
            "text": say(f"{ID}.no_files"),
            "actions": [],
            "data": {"moved": 0, "skipped": len(plan.skipped), "folder": chosen},
        }
    run = apply_plan(plan)
    actions = []
    if run.run_id:
        actions.append((say(f"{ID}.undo"), run.run_id))
    data = {
        "moved": len(run.moved),
        "skipped": len(plan.skipped),
        "folder": chosen,
        "run_id": run.run_id,
    }
    if run.error:
        return {
            "text": say(f"{ID}.done_with_errors", count=len(run.moved), reason=run.error),
            "actions": actions,
            "data": data,
            "error": True,
        }
    return {
        "text": say(f"{ID}.done", count=len(run.moved)),
        "actions": actions,
        "data": data,
    }


def run_action(key: str, **kwargs) -> dict:
    count, errors = undo_run(str(key))
    if errors and count == 0:
        return {
            "text": errors[0],
            "actions": [],
            "data": {"restored": 0, "errors": errors},
            "error": True,
        }
    text = say(f"{ID}.undo_done", count=count)
    if errors:
        text += " " + say(f"{ID}.undo_notes", count=len(errors))
    return {
        "text": text,
        "actions": [],
        "data": {"restored": count, "errors": errors},
    }


def history(limit: int = 20) -> dict:
    runs = list_runs(limit)
    rows = []
    for run in runs:
        rows.append({
            "run_id": run.run_id,
            "when": run.when,
            "moved": len(run.moved),
            "undone": run.undone,
            "error": run.error,
        })
    return {
        "text": say(f"{ID}.history", count=len(rows)),
        "actions": [],
        "data": {"runs": rows},
    }


COMMANDS = {"history": (history, "show the latest runs")}
