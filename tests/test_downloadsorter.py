import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_tool():
    """Import the tool package the way the host does: by package path."""
    name = "scrinium_tool_downloadsorter"
    for key in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
        sys.modules.pop(key, None)
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "downloadsorter" / "__init__.py",
        submodule_search_locations=[str(ROOT / "downloadsorter")])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def tool(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg = tmp_path / "scrinium" / "tools"
    cfg.mkdir(parents=True)
    (tmp_path / "scrinium" / "config.json").write_text(
        json.dumps({"language": "en"}), encoding="utf-8")
    folder = tmp_path / "Downloads"
    folder.mkdir()
    old = time.time() - 3600
    for name in ("photo.jpg", "movie.mp4", "doc.pdf", "notes.xyz",
                 "half.crdownload", "setup.deb", "run.AppImage"):
        path = folder / name
        path.write_bytes(b"x")
        os.utime(path, (old, old))
    write_settings(tmp_path, {"folder": str(folder), "min_age": 0})
    return load_tool(), folder, tmp_path


def write_settings(tmp_path, values):
    path = tmp_path / "scrinium" / "tools" / "downloadsorter.json"
    path.write_text(json.dumps(values), encoding="utf-8")


def read_settings(tmp_path):
    path = tmp_path / "scrinium" / "tools" / "downloadsorter.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_preview_shows_rule_and_target(tool):
    mod, folder, _tmp = tool
    result = mod.preview()
    assert result["moved"] == 4
    rows = {item["name"]: item for item in result["files"]}
    assert rows["photo.jpg"]["rule"] == ".jpg"
    assert rows["photo.jpg"]["target"] == "Images"
    assert rows["doc.pdf"]["target"] == "Documents"
    assert rows["half.crdownload"]["reason"] == "download still running"
    assert rows["notes.xyz"]["reason"] == "no rule"
    assert (folder / "photo.jpg").exists()


def test_a_folder_is_only_created_once_a_file_for_it_exists(tool):
    mod, folder, _tmp = tool
    assert not (folder / "Images").exists()
    mod.start()
    assert (folder / "Images").exists()
    assert (folder / "Images" / "photo.jpg").exists()


def test_start_moves_and_undo_restores(tool):
    mod, folder, _tmp = tool
    result = mod.start()
    assert result.get("error") is not True
    assert result["data"]["moved"] == 4
    assert (folder / "Images" / "photo.jpg").exists()
    assert (folder / "Documents" / "doc.pdf").exists()
    assert (folder / "half.crdownload").exists()
    assert (folder / "notes.xyz").exists()
    run_id = result["data"]["run_id"]
    undone = mod.run_action(run_id)
    assert undone.get("error") is not True
    assert (folder / "photo.jpg").exists()
    assert not (folder / "Images").exists()


def test_undo_moves_back_only_while_the_file_exists(tool):
    mod, folder, _tmp = tool
    result = mod.start()
    (folder / "Images" / "photo.jpg").unlink()
    undone = mod.run_action(result["data"]["run_id"])
    assert undone["data"]["restored"] == 3
    assert undone["data"]["errors"]
    assert (folder / "movie.mp4").exists()


def test_german_folders_and_texts(tool):
    mod, folder, tmp_path = tool
    (tmp_path / "scrinium" / "config.json").write_text(
        json.dumps({"language": "de"}), encoding="utf-8")
    mod, folder, tmp_path = load_tool(), folder, tmp_path
    result = mod.start()
    assert "Dateien sortiert" in result["text"]
    assert (folder / "Bilder" / "photo.jpg").exists()
    assert (folder / "Dokumente" / "doc.pdf").exists()


def test_second_run_is_idempotent(tool):
    mod, folder, _tmp = tool
    mod.start()
    again = mod.start()
    assert again.get("error") is not True
    assert "No files" in again["text"]
    assert (folder / "Images" / "photo.jpg").exists()


def test_own_rules_override_presets(tool):
    mod, folder, tmp_path = tool
    added = mod.rule_add(".abc", "alphabet")
    assert added.get("error") is not True
    assert added["data"] == {"rule": ".abc", "target": "alphabet"}
    assert ".abc" in read_settings(tmp_path)["rules"]
    own = mod.rule_add(".jpg", "photos")
    assert own.get("error") is not True
    result = mod.preview()
    rows = {item["name"]: item for item in result["files"]}
    assert rows["photo.jpg"]["target"] == "photos"


def test_removing_an_own_rule_falls_back_to_the_preset(tool):
    mod, folder, tmp_path = tool
    mod.rule_add(".abc", "alphabet")
    removed = mod.rule_remove(".abc")
    assert removed.get("error") is not True
    assert ".abc" not in read_settings(tmp_path)["rules"]
    missing = mod.rule_remove(".abc")
    assert missing["error"] is True


def test_presets_choose_the_rule_set(tool):
    mod, folder, _tmp = tool
    assert mod.preset_set("extension").get("error") is not True
    rows = {item["name"]: item["target"] for item in mod.preview()["files"]}
    assert rows["photo.jpg"] == "JPG"
    assert rows["doc.pdf"] == "PDF"
    assert mod.preset_set("custom").get("error") is not True
    assert mod.preview()["moved"] == 0
    mod.rule_add(".jpg", "pictures")
    rows = {item["name"]: item["target"] for item in mod.preview()["files"]}
    assert rows["photo.jpg"] == "pictures"
    assert rows["movie.mp4"] == ""
    assert mod.preset_set("weird")["error"] is True


def test_rule_rejects_a_folder_that_escapes(tool):
    mod, _folder, tmp_path = tool
    bad = mod.rule_add(".abc", "../outside")
    assert bad["error"] is True
    assert read_settings(tmp_path).get("rules", {}) == {}


def test_history_lists_runs_after_sorting(tool):
    mod, _folder, _tmp = tool
    mod.start()
    result = mod.history()
    assert len(result["data"]["runs"]) == 1
    assert result["data"]["runs"][0]["moved"] == 4
    assert result["data"]["runs"][0]["undone"] is False


def test_no_undo_without_a_run(tool):
    mod, _folder, _tmp = tool
    result = mod.undo_last()
    assert result["error"] is True
    assert "nothing" in result["text"].lower()


def test_min_age_keeps_new_files(tool, tmp_path):
    mod, folder, _tmp = tool
    fresh = folder / "fresh.pdf"
    fresh.write_bytes(b"x")
    write_settings(tmp_path, {"folder": str(folder), "min_age": 600})
    rows = {item["name"]: item["reason"] for item in mod.preview()["files"]}
    assert "too new" in rows["fresh.pdf"]
    assert mod.start()["data"]["moved"] == 4
    assert fresh.exists()


def test_launch_is_off_by_default(tool):
    mod, _folder, _tmp = tool
    assert mod.launch_extensions() == []
    assert mod.can_launch(str(tool[1] / "run.AppImage")) == (False, "")


def test_launch_covers_matching_endings_only(tool):
    mod, folder, _tmp = tool
    chosen = " ".join(mod.available_launch_extensions())
    assert ".appimage" in chosen or ".exe" in chosen
    assert ".deb" not in chosen and ".rpm" not in chosen


def test_ui_tree_validates_and_has_the_controls(tool):
    mod, _folder, _tmp = tool
    tree = mod.ui()
    types = []
    ids = []
    actions = []

    def walk(node):
        if isinstance(node, list):
            for child in node:
                walk(child)
            return
        types.append(node.get("type"))
        if node.get("id"):
            ids.append(node["id"])
        if node.get("action"):
            actions.append(node["action"])
        for child in node.get("children", []) or []:
            walk(child)

    walk(tree)
    for expected in ("select", "table", "path", "input", "button", "section", "grid"):
        assert expected in types
    for wanted in ("preset", "rule_ext", "rule_folder", "rule_active",
                   "launch_extensions", "folder", "min_age"):
        assert wanted in ids
    for action in ("preview", "run", "undo", "history", "rule_add", "rule_remove", "preset"):
        assert action in actions


def test_ui_event_preview_does_not_move(tool):
    mod, folder, _tmp = tool
    result = mod.ui_event("preview", {})
    assert result["ok"] is True
    assert result["reload"] is True
    assert "4" in result["text"]
    assert (folder / "photo.jpg").exists()


def test_ui_event_run_and_undo(tool):
    mod, folder, _tmp = tool
    result = mod.ui_event("run", {})
    assert result["ok"] is True
    assert (folder / "Images" / "photo.jpg").exists()
    undone = mod.ui_event("undo", {})
    assert undone["ok"] is True
    assert (folder / "photo.jpg").exists()


def test_ui_event_rule_add_and_remove(tool):
    mod, _folder, tmp_path = tool
    added = mod.ui_event("rule_add", {"rule_ext": ".abc", "rule_folder": "alphabet"})
    assert added["ok"] is True
    assert read_settings(tmp_path)["rules"][".abc"] == "alphabet"
    removed = mod.ui_event("rule_remove", {"rule_active": ".abc"})
    assert removed["ok"] is True
    assert ".abc" not in read_settings(tmp_path)["rules"]
    missing = mod.ui_event("rule_remove", {"rule_active": ""})
    assert "pick" in missing["text"].lower() or "Needs" in missing["text"] or missing["text"]


def test_ui_event_folder_and_min_age_are_saved(tool):
    mod, folder, tmp_path = tool
    called = mod.ui_event("folder", {"folder": str(folder)})
    assert called["ok"] is True
    assert read_settings(tmp_path)["folder"] == str(folder)
    aged = mod.ui_event("min_age", {"min_age": "45"})
    assert aged["ok"] is True
    assert read_settings(tmp_path)["min_age"] == 45


def test_ui_event_launch_extensions_are_saved(tool):
    mod, _folder, tmp_path = tool
    result = mod.ui_event("launch_extensions",
                          {"launch_extensions": [".AppImage", ".sh"]})
    assert result["ok"] is True
    assert read_settings(tmp_path)["launch_extensions"] == [".appimage", ".sh"]
    assert mod.launch_extensions() == [".appimage", ".sh"]


def test_ui_event_unknown_key(tool):
    mod, _folder, _tmp = tool
    result = mod.ui_event("nope", {})
    assert result["ok"] is False
    assert result["error"] is True


def test_check_reports_a_missing_folder(tool, tmp_path):
    mod, _folder, _tmp = tool
    write_settings(tmp_path, {"folder": str(tmp_path / "gone"), "min_age": 0})
    ok, reason = mod.check()
    assert ok is False
    assert "gone" in reason
