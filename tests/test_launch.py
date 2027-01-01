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
def launch_env(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg = tmp_path / "scrinium" / "tools"
    cfg.mkdir(parents=True)
    (tmp_path / "scrinium" / "config.json").write_text(
        json.dumps({"language": "en"}), encoding="utf-8")
    folder = tmp_path / "Downloads"
    folder.mkdir()
    old = time.time() - 3600
    script = folder / "run.AppImage"
    script.write_text("#!/bin/sh\ntouch " + str(tmp_path / "marker") + "\n",
                      encoding="utf-8")
    os.chmod(script, 0o755)
    os.utime(script, (old, old))
    deb = folder / "setup.deb"
    deb.write_bytes(b"x")
    os.utime(deb, (old, old))
    json.dump({"folder": str(folder), "min_age": 0,
               "launch_extensions": [".appimage"]},
              open(cfg / "downloadsorter.json", "w", encoding="utf-8"))
    return load_tool(), folder, tmp_path


def test_enabled_ending_is_started_without_a_window(launch_env, monkeypatch):
    mod, folder, tmp_path = launch_env
    started = []
    monkeypatch.setattr(mod, "_spawn",
                        lambda path: started.append(path) or True)
    result = mod.start()
    assert result["data"]["launched"] == ["run.AppImage"]
    assert started == [str(folder / "run.AppImage")]
    assert "Started" in result["text"]


def test_a_package_ending_never_launches_unprivileged(launch_env):
    mod, _folder, _tmp = launch_env
    mod.ui_event("launch_extensions", {"launch_extensions": [".deb", ".rpm"]})
    assert mod.can_launch(str(launch_env[1] / "setup.deb")) == (False, ".deb")
    assert mod.available_launch_extensions() == [
        mod.R.ext_to_rule(ext) for ext in mod.R.LAUNCH_ENDINGS[mod._platform()]]
    assert ".deb" not in mod.available_launch_extensions()


def test_no_launch_without_explicit_opt_in(launch_env):
    mod, folder, tmp_path = launch_env
    json.dump({"folder": str(folder), "min_age": 0},
              open(tmp_path / "scrinium" / "tools" / "downloadsorter.json", "w",
                   encoding="utf-8"))
    mod = load_tool()
    assert mod.launch_extensions() == []
    assert mod.can_launch(str(folder / "run.AppImage")) == (False, "")
    result = mod.start()
    assert "launched" not in result["data"]
    assert (folder / "Programs" / "setup.deb").exists()


def test_watching_stays_off_without_endings(launch_env):
    mod, _folder, tmp_path = launch_env
    json.dump({"folder": str(launch_env[1]), "min_age": 0},
              open(tmp_path / "scrinium" / "tools" / "downloadsorter.json", "w",
                   encoding="utf-8"))
    mod = load_tool()
    assert mod.start_watching() is False
