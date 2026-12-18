import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def write_config(tmp_path, language="en"):
    cfg = tmp_path / "scrinium"
    (cfg / "tools").mkdir(parents=True, exist_ok=True)
    (cfg / "config.json").write_text(json.dumps({"language": language}), encoding="utf-8")


def write_folder(tmp_path, folder):
    cfg = tmp_path / "scrinium"
    (cfg / "tools").mkdir(parents=True, exist_ok=True)
    (cfg / "tools" / "downloadsorter.json").write_text(
        json.dumps({"folder": str(folder), "min_age": 0}), encoding="utf-8")
    target = tmp_path / "Downloads"
    target.mkdir()
    old = time.time() - 3600
    for name in ("photo.jpg", "movie.mp4", "doc.pdf", "notes.xyz", "half.crdownload"):
        path = target / name
        path.write_bytes(b"x")
        os.utime(path, (old, old))
    return target


def setup(tmp_path, monkeypatch, language="en"):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    write_config(tmp_path, language)
    return write_folder(tmp_path, tmp_path / "Downloads")


def test_preview_does_not_move(tmp_path, monkeypatch):
    from downloadsorter import preview

    folder = setup(tmp_path, monkeypatch)
    result = preview()
    assert result["moved"] == 3
    names = {item["name"]: item["target"] for item in result["files"]}
    assert names["photo.jpg"] == "Images"
    assert names["movie.mp4"] == "Videos"
    assert (folder / "photo.jpg").exists()


def test_start_moves_by_category_and_undo(tmp_path, monkeypatch):
    from downloadsorter import start, run_action

    folder = setup(tmp_path, monkeypatch)
    result = start()
    assert not result.get("error")
    assert (folder / "Images" / "photo.jpg").exists()
    assert (folder / "Documents" / "doc.pdf").exists()
    assert (folder / "half.crdownload").exists()
    assert (folder / "notes.xyz").exists()
    run_id = result["data"]["run_id"]
    undone = run_action(run_id)
    assert not undone.get("error")
    assert (folder / "photo.jpg").exists()
    assert not (folder / "Images").exists()


def test_german_folders(tmp_path, monkeypatch):
    from downloadsorter import start

    folder = setup(tmp_path, monkeypatch, "de")
    result = start()
    assert "Dateien sortiert" in result["text"]
    assert (folder / "Bilder" / "photo.jpg").exists()
    assert (folder / "Dokumente" / "doc.pdf").exists()


def test_second_run_is_idempotent(tmp_path, monkeypatch):
    from downloadsorter import start

    folder = setup(tmp_path, monkeypatch)
    start()
    again = start()
    assert not again.get("error")
    assert "No files" in again["text"]
    assert (folder / "Images" / "photo.jpg").exists()
