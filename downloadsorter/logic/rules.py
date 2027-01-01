"""Categories, folder rules, planning, moving, journal and undo."""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field

ID = "downloadsorter"
_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOL_DIR = os.path.dirname(_HERE)

DEFAULT_MIN_AGE = 30

CATEGORY_ORDER = (
    "images",
    "videos",
    "music",
    "documents",
    "archives",
    "programs",
    "code",
    "fonts",
)

EXTENSIONS = {
    "images": ("jpg", "jpeg", "png", "gif", "bmp", "webp", "svg", "tif", "tiff",
               "heic", "avif", "ico", "raw", "cr2", "nef", "arw", "dng"),
    "videos": ("mp4", "mkv", "avi", "mov", "wmv", "flv", "webm", "mpeg", "mpg",
               "m4v", "3gp", "vob", "mts", "m2ts"),
    "music": ("mp3", "wav", "flac", "aac", "ogg", "m4a", "opus", "wma", "alac"),
    "documents": ("pdf", "doc", "docx", "odt", "rtf", "txt", "md", "xls", "xlsx",
                  "ppt", "pptx", "csv", "pages"),
    "archives": ("zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso", "cab"),
    "programs": ("exe", "msi", "bat", "cmd", "ps1", "apk", "deb", "rpm", "jar"),
    "code": ("py", "js", "ts", "html", "css", "json", "yaml", "yml", "toml",
             "c", "cpp", "h", "java", "go", "rs", "php", "rb", "sh"),
    "fonts": ("ttf", "otf", "woff", "woff2", "eot"),
}

EXT_TO_CATEGORY: dict = {}
for _key in CATEGORY_ORDER:
    for _ext in EXTENSIONS[_key]:
        EXT_TO_CATEGORY.setdefault(_ext, _key)

PRESETS = ("category", "extension", "custom")

INCOMPLETE = (".crdownload", ".part", ".partial", ".tmp", ".download", ".opdownload")
PROTECTED = ("desktop.ini", "thumbs.db", ".ds_store")

# Endings that start a fresh download or installer on linux, plus the windows
# program types. .deb and .rpm stay out on purpose: they need root rights.
LAUNCH_ENDINGS = {
    "windows": ("exe", "msi", "bat", "cmd"),
    "linux": ("appimage", "sh", "run", "bin", "desktop"),
    "darwin": ("dmg", "pkg", "command"),
}

_FALLBACK: dict = {}


def say(key: str, **tokens) -> str:
    global _FALLBACK
    value = None
    try:
        from scrinium import texts as host_texts
        value = host_texts.say(key, **tokens)
        if value == key or value == f"<{key}>":
            value = None
    except Exception:
        value = None
    if value is None:
        code = "en"
        try:
            with open(os.path.join(config_root(), "config.json"), encoding="utf-8") as fh:
                saved = json.load(fh)
            lang = str(saved.get("language", "en")).lower()
            if lang.startswith("de") or lang == "german":
                code = "de"
        except (OSError, ValueError):
            pass
        table = _FALLBACK.get(code)
        if table is None:
            import runpy
            path = os.path.join(_TOOL_DIR, "language", code + ".py")
            try:
                table = runpy.run_path(path).get("TEXTS", {})
            except Exception:
                table = {}
            if code != "en" and not table:
                path = os.path.join(_TOOL_DIR, "language", "en.py")
                try:
                    table = runpy.run_path(path).get("TEXTS", {})
                except Exception:
                    table = {}
            _FALLBACK[code] = table
        value = table.get(key)
        if isinstance(value, str):
            try:
                value = value.format(**tokens)
            except Exception:
                pass
    if value is None:
        return key
    return str(value)


def config_root() -> str:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return os.path.join(xdg, "scrinium")
    if os.environ.get("APPDATA"):
        return os.path.join(os.environ["APPDATA"], "Scrinium")
    if os.name == "nt":
        return os.path.join(os.path.expanduser("~"), "Scrinium")
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Scrinium")
    return os.path.join(os.path.expanduser("~"), ".config", "scrinium")


def settings_file() -> str:
    return os.path.join(config_root(), "tools", f"{ID}.json")


def runs_file() -> str:
    return os.path.join(config_root(), "tools", f"{ID}_runs.json")


def load_settings() -> dict:
    values = {"folder": "", "preset": "category", "min_age": DEFAULT_MIN_AGE,
              "rules": {}, "launch_extensions": []}
    try:
        with open(settings_file(), encoding="utf-8") as fh:
            saved = json.load(fh)
        if isinstance(saved, dict):
            values.update(saved)
    except (OSError, ValueError):
        pass
    return values


def save_settings(values: dict) -> None:
    path = settings_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(values, fh, indent=2, ensure_ascii=False)
    except OSError:
        pass


def normalize_settings(values: dict) -> dict:
    preset = str(values.get("preset", "category")).lower()
    if preset not in PRESETS:
        preset = "category"
    try:
        min_age = int(values.get("min_age", DEFAULT_MIN_AGE))
    except (TypeError, ValueError):
        min_age = DEFAULT_MIN_AGE
    if min_age < 0:
        min_age = 0
    rules = {}
    raw_rules = values.get("rules")
    if isinstance(raw_rules, dict):
        for ext, target in raw_rules.items():
            clean = ext_to_rule(str(ext))
            folder = clean_folder_name(str(target or ""))
            if clean and folder:
                rules[clean] = folder
    launch = []
    raw_launch = values.get("launch_extensions")
    if isinstance(raw_launch, (list, tuple)):
        for item in raw_launch:
            clean = ext_to_rule(str(item))
            if clean and clean not in launch:
                launch.append(clean)
    folder = str(values.get("folder", "") or "").strip()
    return {"folder": folder, "preset": preset, "min_age": min_age,
            "rules": rules, "launch_extensions": launch}


def resolve_folder(value: str) -> str:
    if value:
        return os.path.expanduser(value)
    return os.path.join(os.path.expanduser("~"), "Downloads")


def folder_name(key: str) -> str:
    return say(f"{ID}.category.{key}.folder")


def ext_to_rule(ext: str) -> str:
    return "." + ext.strip().lstrip(".").lower()


def clean_folder_name(name: str) -> str:
    name = name.strip().strip("/\\")
    if not name or name in (".", ".."):
        return ""
    if "/" in name or "\\" in name:
        return ""
    return name


@dataclass
class FilePlan:
    src: str
    dst: str
    rule: str = ""
    target: str = ""
    category: str = ""
    size: int = 0
    renamed: bool = False


@dataclass
class Plan:
    folder: str
    files: list = field(default_factory=list)
    skipped: list = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.files)

    @property
    def bytes(self) -> int:
        return sum(item.size for item in self.files)


def file_extension(filename: str) -> str:
    low = filename.lower()
    if "." not in low:
        return ""
    return low.rsplit(".", 1)[-1]


def preset_rules(preset: str) -> dict:
    """Extension -> folder for the chosen preset."""
    rules = {}
    if preset == "custom":
        return rules
    if preset == "extension":
        for key in CATEGORY_ORDER:
            for ext in EXTENSIONS[key]:
                rules[ext_to_rule(ext)] = ext.upper()
        return rules
    for key in CATEGORY_ORDER:
        folder = folder_name(key)
        for ext in EXTENSIONS[key]:
            rules[ext_to_rule(ext)] = folder
    return rules


def effective_rules(preset: str, own: dict) -> dict:
    """Preset rules first, own rules override them."""
    rules = preset_rules(preset)
    for ext, folder in (own or {}).items():
        clean = ext_to_rule(str(ext))
        name = clean_folder_name(str(folder or ""))
        if clean and name:
            rules[clean] = name
    return rules


def rule_for(filename: str, preset: str, own: dict):
    low = filename.lower()
    if low in PROTECTED:
        return None
    ext = file_extension(filename)
    rules = effective_rules(preset, own)
    if not ext:
        if "screenshot" in low or "bildschirmfoto" in low:
            target = rules.get(".png") or folder_name("images")
            return (".png", target)
        return None
    target = rules.get(ext_to_rule(ext))
    if not target:
        return None
    return (ext_to_rule(ext), target)


def category_for(filename: str):
    found = rule_for(filename, "category", {})
    if not found:
        return None
    for key in CATEGORY_ORDER:
        if folder_name(key) == found[1]:
            return key
    return None


def is_incomplete(filename: str) -> bool:
    low = filename.lower()
    return any(low.endswith(suffix) for suffix in INCOMPLETE)


def is_too_new(path: str, min_age: int) -> tuple:
    try:
        age = time.time() - os.path.getmtime(path)
    except OSError:
        return False, say(f"{ID}.reason.unreadable")
    if age < min_age:
        return False, say(f"{ID}.reason.too_new", seconds=int(age))
    return True, ""


def check_folder(folder: str) -> tuple:
    if not folder:
        return False, say(f"{ID}.folder_missing", folder="")
    if not os.path.isdir(folder):
        return False, say(f"{ID}.folder_missing", folder=folder)
    if not os.access(folder, os.W_OK):
        return False, say(f"{ID}.no_access", folder=folder)
    return True, ""


def plan_folder(folder: str, min_age: int = DEFAULT_MIN_AGE,
                preset: str = "category", own_rules: dict | None = None) -> Plan:
    own = own_rules or {}
    plan = Plan(folder=folder)
    if not folder or not os.path.isdir(folder):
        return plan
    try:
        names = sorted(os.listdir(folder))
    except OSError as exc:
        plan.skipped.append(("(folder)", say(f"{ID}.folder_read_error", error=exc)))
        return plan
    taken: set = set()
    for name in names:
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            continue
        if name.lower() in PROTECTED:
            plan.skipped.append((name, say(f"{ID}.reason.protected")))
            continue
        if is_incomplete(name):
            plan.skipped.append((name, say(f"{ID}.reason.incomplete")))
            continue
        ok, why = is_too_new(path, min_age)
        if not ok:
            plan.skipped.append((name, why))
            continue
        found = rule_for(name, preset, own)
        if found is None:
            plan.skipped.append((name, say(f"{ID}.reason.no_rule")))
            continue
        rule, target = found
        dst = os.path.join(folder, target, name)
        renamed = False
        if os.path.exists(dst):
            dst, renamed = _free_name(dst)
        key = os.path.normcase(os.path.abspath(dst))
        if key in taken:
            dst, renamed = _free_name(dst, start=2)
            key = os.path.normcase(os.path.abspath(dst))
        taken.add(key)
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        plan.files.append(FilePlan(
            src=os.path.abspath(path),
            dst=os.path.abspath(dst),
            rule=rule,
            target=target,
            category=target,
            size=size,
            renamed=renamed,
        ))
    return plan


def _free_name(path: str, start: int = 1) -> tuple:
    stem, ext = os.path.splitext(path)
    number = start
    while os.path.exists(f"{stem}_{number:02d}{ext}"):
        number += 1
    return f"{stem}_{number:02d}{ext}", True


@dataclass
class Run:
    run_id: str
    when: float
    moved: list = field(default_factory=list)
    error: str = ""
    undone: bool = False


def _run_id() -> str:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    existing = {item.get("run_id") for item in _read_runs()}
    if stamp not in existing:
        return stamp
    number = 2
    while f"{stamp}-{number}" in existing:
        number += 1
    return f"{stamp}-{number}"


def _read_runs() -> list:
    try:
        with open(runs_file(), encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return data
    except (OSError, ValueError):
        pass
    return []


def _write_runs(runs: list) -> None:
    path = runs_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(runs[-500:], fh, indent=1, ensure_ascii=False)
    except OSError:
        pass


def apply_plan(plan: Plan) -> Run:
    run = Run(run_id=_run_id(), when=time.time())
    if plan is None or not plan.files:
        return run
    for item in plan.files:
        try:
            os.makedirs(os.path.dirname(item.dst), exist_ok=True)
            os.replace(item.src, item.dst)
            run.moved.append((item.src, item.dst))
        except OSError as exc:
            run.error = str(exc)
    stored = _read_runs()
    stored.append({
        "run_id": run.run_id,
        "when": run.when,
        "moved": [[src, dst] for src, dst in run.moved],
        "error": run.error,
        "undone": False,
    })
    _write_runs(stored)
    return run


def list_runs(limit: int = 20) -> list:
    runs = _read_runs()
    rows = []
    for rec in reversed(runs[-limit:]):
        rows.append(Run(
            run_id=str(rec.get("run_id", "")),
            when=float(rec.get("when", 0) or 0),
            moved=[tuple(item) for item in rec.get("moved", [])],
            error=str(rec.get("error", "") or ""),
            undone=bool(rec.get("undone", False)),
        ))
    return rows


def find_run(run_id: str):
    for run in list_runs(1000):
        if run.run_id == run_id:
            return run
    return None


def undo_run(run_id: str) -> tuple:
    runs = _read_runs()
    for rec in reversed(runs):
        if rec.get("run_id") != run_id:
            continue
        if rec.get("undone"):
            return 0, [say(f"{ID}.undo_failed")]
        count = 0
        errors = []
        empty_dirs = set()
        for src, dst in reversed(rec.get("moved", [])):
            name = os.path.basename(dst)
            if not os.path.exists(dst):
                errors.append(say(f"{ID}.undo_missing", name=name))
                continue
            try:
                os.makedirs(os.path.dirname(src), exist_ok=True)
                target = src
                if os.path.exists(target):
                    stem, ext = os.path.splitext(src)
                    number = 1
                    while os.path.exists(target):
                        target = f"{stem}_restored{number:02d}{ext}"
                        number += 1
                os.replace(dst, target)
                empty_dirs.add(os.path.dirname(dst))
                count += 1
            except OSError as exc:
                errors.append(say(f"{ID}.undo_error", name=name, reason=exc))
        for folder in empty_dirs:
            try:
                if os.path.isdir(folder) and not os.listdir(folder):
                    os.rmdir(folder)
            except OSError:
                pass
        rec["undone"] = True
        _write_runs(runs)
        return count, errors
    return 0, [say(f"{ID}.undo_failed")]
