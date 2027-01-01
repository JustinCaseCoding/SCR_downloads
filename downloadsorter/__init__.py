"""The download sorter: check, preview, sort, undo, history and the tool UI."""

from __future__ import annotations

import os
import sys
import threading
import time

from .logic import rules as R

NAME = "Download Sorter"
BETA = False
ID = R.ID
DEFAULT_MIN_AGE = R.DEFAULT_MIN_AGE

SETTINGS = {
    "folder": (str, "", "folder to sort; empty means the user's Downloads folder"),
    "preset": (str, "category", "folder rules to use: category, extension or custom"),
    "min_age": (int, DEFAULT_MIN_AGE, "seconds a file must be old before it is sorted"),
}

def say(key: str, **tokens) -> str:
    return R.say(key, **tokens)


def _settings() -> dict:
    saved = R.load_settings()
    folder = str(saved.get("folder", "") or "").strip()
    return {
        "folder": folder,
        "preset": str(saved.get("preset", "category")).lower(),
        "min_age": _min_age(saved.get("min_age", DEFAULT_MIN_AGE)),
        "rules": saved.get("rules") if isinstance(saved.get("rules"), dict) else {},
        "launch_extensions": saved.get("launch_extensions")
        if isinstance(saved.get("launch_extensions"), list) else [],
    }


def _min_age(raw) -> int:
    try:
        return max(0, int(raw))
    except (TypeError, ValueError):
        return DEFAULT_MIN_AGE


def _save(values: dict) -> dict:
    current = R.load_settings()
    current.update(values)
    clean = R.normalize_settings(current)
    R.save_settings(clean)
    return clean


def _folder(settings: dict) -> str:
    return R.resolve_folder(settings.get("folder", ""))


def check() -> tuple:
    settings = _settings()
    return R.check_folder(_folder(settings))


def preview() -> dict:
    """What would happen now: file -> rule -> target folder, plus the skipped."""
    settings = _settings()
    folder = _folder(settings)
    ok, why = R.check_folder(folder)
    if not ok:
        return {"files": [], "checked": 0, "moved": 0, "skipped": 0, "error": why}
    plan = R.plan_folder(folder, settings["min_age"], settings["preset"], settings["rules"])
    items = []
    for item in plan.files:
        items.append({
            "name": os.path.basename(item.src),
            "rule": item.rule,
            "target": item.target,
            "reason": "",
            "size": item.size,
        })
    for name, reason in plan.skipped:
        if name.startswith("("):
            continue
        items.append({"name": name, "rule": "", "target": "", "reason": reason, "size": 0})
    return {"files": items, "checked": len(items),
            "moved": len(plan.files), "skipped": len(plan.skipped)}


def _plan_result(plan: R.Plan, folder: str):
    if not plan.files:
        return {"text": say(f"{ID}.no_files"), "actions": [],
                "data": {"moved": 0, "skipped": len(plan.skipped), "folder": folder}}
    run = R.apply_plan(plan)
    actions = []
    if run.run_id:
        actions.append((say(f"{ID}.undo"), run.run_id))
    data = {"moved": len(run.moved), "skipped": len(plan.skipped),
            "folder": folder, "run_id": run.run_id}
    if run.error:
        return {"text": say(f"{ID}.done_with_errors", count=len(run.moved), reason=run.error),
                "actions": actions, "data": data, "error": True}
    return {"text": say(f"{ID}.done", count=len(run.moved)),
            "actions": actions, "data": data}


def _launch_candidates(folder: str, moved: list) -> list:
    paths = [dst for _src, dst in moved]
    for path in _folder_files(folder):
        if path not in paths:
            paths.append(path)
    return paths


def _finish_launch(result: dict, folder: str, moved: list) -> dict:
    data = result.get("data") or {}
    launched = launch_files(_launch_candidates(folder, moved))
    if launched:
        data["launched"] = launched
        if not result.get("error"):
            result["text"] = result["text"] + " " + say(f"{ID}.launched",
                                                        names=", ".join(launched))
    result["data"] = data
    return result


def start() -> dict:
    settings = _settings()
    folder = _folder(settings)
    ok, why = R.check_folder(folder)
    if not ok:
        return {"text": why, "actions": [], "data": {}, "error": True}
    plan = R.plan_folder(folder, settings["min_age"], settings["preset"], settings["rules"])
    result = _plan_result(plan, folder)
    moved = _moved_of(result.get("data", {}).get("run_id", ""))
    return _finish_launch(result, folder, moved)


def _folder_files(folder: str) -> list:
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    return [os.path.join(folder, name) for name in names
            if os.path.isfile(os.path.join(folder, name))]


def undo(run_id: str) -> dict:
    if not run_id:
        return undo_last()
    count, errors = R.undo_run(str(run_id))
    if errors and count == 0:
        return {"text": errors[0], "actions": [],
                "data": {"restored": 0, "errors": errors}, "error": True}
    text = say(f"{ID}.undo_done", count=count)
    if errors:
        text += " " + say(f"{ID}.undo_notes", count=len(errors))
    return {"text": text, "actions": [],
            "data": {"restored": count, "errors": errors}}


def undo_last() -> dict:
    runs = [run for run in R.list_runs(50) if not run.undone]
    if not runs:
        return {"text": say(f"{ID}.nothing_to_undo"), "actions": [],
                "data": {"restored": 0, "errors": []}, "error": True}
    return undo(runs[0].run_id)


def run_action(key: str, **kwargs) -> dict:
    """The undo button of the last result and the console `action=KEY`."""
    return undo(str(key))


def _history_rows(limit: int = 20) -> list:
    rows = []
    for run in R.list_runs(limit):
        rows.append({"run_id": run.run_id, "when": run.when,
                     "moved": len(run.moved), "undone": run.undone,
                     "error": run.error})
    return rows


def history(limit: int = 20) -> dict:
    rows = _history_rows(limit)
    return {"text": say(f"{ID}.history", count=len(rows)), "actions": [],
            "data": {"runs": rows}}


def rules_list() -> list:
    settings = _settings()
    merged = R.effective_rules(settings["preset"], settings["rules"])
    return [[ext, folder] for ext, folder in sorted(merged.items())]


def rules_text() -> str:
    rows = rules_list()
    if not rows:
        return say(f"{ID}.rules_empty")
    return f"{say(f'{ID}.rules_title')}: " + ", ".join(f"{ext} -> {folder}" for ext, folder in rows)


def preset() -> dict:
    settings = _settings()
    return {"text": say(f"{ID}.preset_current", preset=settings["preset"]), "actions": [],
            "data": {"preset": settings["preset"]}}


def preset_set(name: str) -> dict:
    if isinstance(name, (list, tuple)):
        name = " ".join(str(item) for item in name)
    if not name:
        return preset()
    clean = str(name).strip().lower()
    if clean not in R.PRESETS:
        return {"text": say(f"{ID}.bad_preset", name=name), "actions": [], "data": {}, "error": True}
    _save({"preset": clean})
    return {"text": say(f"{ID}.preset_done", preset=clean), "actions": [],
            "data": {"preset": clean}}


def rule_add(ext: str, folder: str = "other") -> dict:
    if not folder:
        return {"text": say(f"{ID}.usage.rule"), "actions": [], "data": {}, "error": True}
    clean = R.ext_to_rule(str(ext or ""))
    target = R.clean_folder_name(str(folder or ""))
    if clean == "." or not target:
        return {"text": say(f"{ID}.bad_rule", rule=ext, folder=folder), "actions": [],
                "data": {}, "error": True}
    settings = _settings()
    own = dict(settings["rules"])
    own[clean] = target
    _save({"rules": own})
    return {"text": say(f"{ID}.rule_added", rule=clean, folder=target), "actions": [],
            "data": {"rule": clean, "target": target}}


def rule_remove(ext: str) -> dict:
    if not ext:
        return {"text": say(f"{ID}.usage.unrule"), "actions": [], "data": {}, "error": True}
    clean = R.ext_to_rule(str(ext or ""))
    settings = _settings()
    own = dict(settings["rules"])
    if clean not in own:
        return {"text": say(f"{ID}.rule_missing", rule=clean), "actions": [],
                "data": {}, "error": True}
    own.pop(clean)
    _save({"rules": own})
    return {"text": say(f"{ID}.rule_removed", rule=clean), "actions": [],
            "data": {"rule": clean}}


def rules() -> dict:
    return {"text": rules_text(), "actions": [], "data": {"rules": rules_list()}}


def _words(values: dict) -> list:
    text = str(values.get("rule_ext", ""))
    return [part for part in text.replace(",", " ").split() if part]


def _add_rules(values: dict) -> str:
    folder = R.clean_folder_name(str(values.get("rule_folder", "") or ""))
    exts = _words(values)
    if not folder or not exts:
        return say(f"{ID}.ui.rule_needs_both")
    settings = _settings()
    own = dict(settings["rules"])
    for ext in exts:
        clean = R.ext_to_rule(ext)
        if clean != ".":
            own[clean] = folder
    _save({"rules": own})
    return say(f"{ID}.rule_added", rule=", ".join(R.ext_to_rule(ext) for ext in exts),
               folder=folder)


def _remove_rule(values: dict) -> str:
    pick = str(values.get("rule_active", "") or "").strip()
    if not pick:
        return say(f"{ID}.ui.rule_pick")
    settings = _settings()
    own = dict(settings["rules"])
    if pick not in own:
        return say(f"{ID}.rule_missing", rule=pick)
    own.pop(pick)
    _save({"rules": own})
    return say(f"{ID}.rule_removed", rule=pick)


def launch_extensions() -> list:
    return list(_settings()["launch_extensions"])


def available_launch_extensions() -> list:
    platform = _platform()
    endings = R.LAUNCH_ENDINGS.get(platform, ())
    return [R.ext_to_rule(ext) for ext in endings]


def _platform() -> str:
    import sys
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "darwin"
    return "linux"


def can_launch(path: str) -> tuple:
    """Only an enabled ending on the matching system starts after a download."""
    if not path or not os.path.isfile(path):
        return False, ""
    ext = R.ext_to_rule(R.file_extension(os.path.basename(path)))
    if ext not in launch_extensions():
        return False, ""
    if ext not in available_launch_extensions():
        return False, ext
    return True, ext


def _spawn(path: str) -> bool:
    """Start one file detached, without a console window."""
    try:
        if hasattr(os, "startfile"):
            os.startfile(path)  # type: ignore[attr-defined]
            return True
        import subprocess
        flags = 0
        if sys.platform.startswith("win"):
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen([path], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL,
                         close_fds=not sys.platform.startswith("win"),
                         creationflags=flags)
        return True
    except OSError:
        return False


def launch_files(paths: list) -> list:
    """Start the given files whose ending is enabled, without windows."""
    started = []
    for path in paths:
        if not path:
            continue
        ok, _ext = can_launch(path)
        if not ok:
            continue
        if _spawn(path):
            started.append(os.path.basename(path))
    if started:
        print(say(f"{ID}.launched", names=", ".join(started)))
    return started


def _moved_of(run_id: str) -> list:
    if not run_id:
        return []
    run = R.find_run(run_id)
    return list(run.moved) if run else []


def _watcher(folder: str, idle_stop: float = 30.0) -> None:
    """Sort once a new file has finished arriving; only while the tool runs."""
    deadline = time.time() + idle_stop
    seen = set()
    try:
        seen = set(os.listdir(folder))
    except OSError:
        return
    while time.time() < deadline:
        time.sleep(2.0)
        try:
            names = set(os.listdir(folder))
        except OSError:
            return
        fresh = [n for n in names - seen if not R.is_incomplete(n)]
        seen = names
        if not fresh:
            continue
        deadline = time.time() + idle_stop
        settings = _settings()
        if not settings["launch_extensions"]:
            continue
        launch_files([os.path.join(folder, name) for name in fresh
                      if os.path.isfile(os.path.join(folder, name))])
    return None


def start_watching() -> bool:
    """Opt-in start after download: armed only with an explicit ending list."""
    settings = _settings()
    if not settings["launch_extensions"]:
        print(say(f"{ID}.watch_off"))
        return False
    folder = _folder(settings)
    ok, why = R.check_folder(folder)
    if not ok:
        print(why)
        return False
    thread = threading.Thread(target=_watcher, args=(folder,), daemon=True)
    thread.start()
    print(say(f"{ID}.watch_on", folder=folder))
    return True


COMMANDS = {
    "preset": (preset_set, "use a preset: category, extension or custom"),
    "rule": (rule_add, "add an own rule: rule .abc alphabet"),
    "unrule": (rule_remove, "remove an own rule: unrule .abc"),
    "rules": (rules, "list the effective rules"),
    "run": (start, "sort the downloads folder now"),
    "preview": (preview, "show what would be moved, without moving"),
    "undo": (undo_last, "undo the last run"),
    "history": (history, "show the latest runs"),
}


def ui_event(key: str, values: dict | None = None) -> dict:
    """Buttons and controls of ui() call this; text goes to the tool log."""
    values = values or {}
    if key == "preview":
        result = preview()
        if result.get("error"):
            return {"ok": False, "text": result["error"], "reload": True}
        return {"ok": True, "text": say(f"{ID}.preview", count=result.get("moved", 0)),
                "reload": True}
    if key == "run":
        result = start()
        return {"ok": not result.get("error"), "text": result.get("text", ""),
                "reload": True}
    if key == "undo":
        result = undo_last()
        return {"ok": not result.get("error"), "text": result.get("text", ""),
                "reload": True}
    if key == "history":
        result = history()
        return {"ok": True, "text": result.get("text", ""), "reload": True}
    if key == "preset":
        result = preset_set(str(values.get("preset", "")))
        return {"ok": not result.get("error"), "text": result.get("text", ""),
                "reload": True}
    if key == "rule_add":
        return {"ok": True, "text": _add_rules(values), "reload": True}
    if key == "rule_remove":
        return {"ok": True, "text": _remove_rule(values), "reload": True}
    if key == "folder":
        path = str(values.get("folder", "") or "").strip()
        _save({"folder": path})
        return {"ok": True, "text": say(f"{ID}.folder_set", folder=path or say(f"{ID}.folder_default")),
                "reload": True}
    if key == "min_age":
        age = _min_age(values.get("min_age", DEFAULT_MIN_AGE))
        _save({"min_age": age})
        return {"ok": True, "text": say(f"{ID}.age_set", seconds=age), "reload": True}
    if key == "launch_extensions":
        chosen = values.get("launch_extensions") or []
        if isinstance(chosen, str):
            chosen = chosen.split()
        clean = []
        for item in chosen:
            ext = R.ext_to_rule(str(item))
            if ext != "." and ext not in clean:
                clean.append(ext)
        _save({"launch_extensions": clean})
        text = say(f"{ID}.launch_set", count=len(clean)) if clean else say(f"{ID}.watch_off")
        return {"ok": True, "text": text, "reload": True}
    return {"ok": False, "text": say(f"{ID}.unknown_command", name=key), "error": True}


def ui() -> list:
    """The tool page: preset select, rule list, launch endings, folder, age and actions."""
    settings = _settings()
    folder = _folder(settings)
    ok, reason = R.check_folder(folder)
    rows = [[ext, target] for ext, target in sorted(
        R.effective_rules(settings["preset"], settings["rules"]).items())]
    own = settings["rules"]
    own_options = [{"value": ext, "label": ext} for ext in sorted(own)]
    preset_options = [
        {"value": "category", "label": say(f"{ID}.preset.category")},
        {"value": "extension", "label": say(f"{ID}.preset.extension")},
        {"value": "custom", "label": say(f"{ID}.preset.custom")},
    ]
    launch_chosen = [ext for ext in settings["launch_extensions"]
                     if ext in available_launch_extensions()]
    children = [
        {"type": "heading", "text": say(f"{ID}.title"), "level": 2},
        {"type": "text", "text": reason if not ok else say(f"{ID}.ready", folder=folder),
         "size": "sm", "color": "muted" if ok else "danger"},
        {"type": "grid", "children": [
            {"type": "section", "title": say(f"{ID}.ui.preset"), "at": [1, 1, 6, 1],
             "children": [
                 {"type": "select", "id": "preset", "label": say(f"{ID}.ui.preset"),
                  "value": settings["preset"], "options": preset_options, "action": "preset"},
                 {"type": "text", "text": say(f"{ID}.preset_hint"), "size": "sm",
                  "color": "muted"},
             ]},
            {"type": "section", "title": say(f"{ID}.ui.launch"), "at": [7, 1, 6, 1],
             "children": [
                 {"type": "text", "text": say(f"{ID}.launch_hint"), "size": "sm",
                  "color": "muted"},
                 {"type": "select", "id": "launch_extensions",
                  "label": say(f"{ID}.ui.launch_choose"),
                  "value": launch_chosen,
                  "options": [{"value": ext, "label": ext}
                              for ext in available_launch_extensions()],
                  "action": "launch_extensions"},
             ]},
            {"type": "section", "title": say(f"{ID}.ui.rules"), "at": [1, 2, 6, 2],
             "children": [
                 {"type": "table", "id": "rules_table", "columns":
                  [say(f"{ID}.ui.column_rule"), say(f"{ID}.ui.column_folder")],
                  "rows": rows},
                 {"type": "row", "children": [
                     {"type": "input", "id": "rule_ext", "label": say(f"{ID}.ui.rule_ext"),
                      "value": "", "placeholder": ".abc"},
                     {"type": "input", "id": "rule_folder", "label": say(f"{ID}.ui.rule_folder"),
                      "value": "", "placeholder": say(f"{ID}.ui.rule_folder_hint")},
                     {"type": "button", "label": say(f"{ID}.ui.rule_add"), "action": "rule_add"},
                 ]},
                 {"type": "row", "children": [
                     {"type": "select", "id": "rule_active", "label": say(f"{ID}.ui.rule_pick"),
                      "value": "", "options": own_options},
                     {"type": "button", "label": say(f"{ID}.ui.rule_remove"),
                      "action": "rule_remove"},
                 ]},
             ]},
            {"type": "section", "title": say(f"{ID}.ui.folder"), "at": [7, 2, 6, 2],
             "children": [
                 {"type": "path", "id": "folder", "label": say(f"{ID}.ui.folder"),
                  "value": settings["folder"], "action": "folder"},
                 {"type": "text", "text": say(f"{ID}.ui.folder_hint"), "size": "sm",
                  "color": "muted"},
                 {"type": "input", "id": "min_age", "label": say(f"{ID}.ui.min_age"),
                  "value": str(settings["min_age"]), "min": 0, "max": 86400, "step": 1,
                  "action": "min_age"},
             ]},
            {"type": "section", "title": say(f"{ID}.ui.actions"), "at": [1, 3, 12, 1],
             "children": [
                 {"type": "row", "children": [
                     {"type": "button", "label": say(f"{ID}.ui.preview"), "action": "preview",
                      "variant": "secondary", "icon": "info"},
                     {"type": "button", "label": say(f"{ID}.ui.sort"), "action": "run",
                      "variant": "primary", "icon": "play", "disabled": not ok},
                     {"type": "button", "label": say(f"{ID}.ui.undo"), "action": "undo",
                      "variant": "secondary", "icon": "refresh"},
                     {"type": "button", "label": say(f"{ID}.ui.history"), "action": "history",
                      "variant": "ghost"},
                 ]},
             ]},
        ]},
    ]
    return children
