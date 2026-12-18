# SCR_downloads

The official download sorting tool for Scrinium.

## Status

Version 3.0.0 is a full rewrite against the current tool contract. It keeps its
settings in its own file, builds category folders in the active language
(English `Images`, German `Bilder`), plans before moving, keeps a journal and
can undo the last run. The published 2.0.0 release is still the old broken
build (it read a host field that no longer exists); 3.0.0 is the replacement
asset.

## What it does

Scrinium files everything that lands in the downloads folder into category
folders: images, videos, music, documents, archives, programs, code and fonts.
Incomplete downloads (`.crdownload`, `.part`, …), protected files and files
younger than the configured minimum age are skipped. The tool only reads
names, sizes and timestamps and never moves a file outside the downloads
folder.

## Settings and console

The tool declares two settings, stored in `<config dir>/tools/downloadsorter.json`
by `scrinium tool`:

| setting | default | meaning |
| --- | --- | --- |
| `folder` | empty | folder to sort; empty means the user's `Downloads` |
| `min_age` | `30` | seconds a file must be old before it is touched |

```
scrinium tool downloadsorter
scrinium tool downloadsorter folder=C:/Users/me/Downloads min_age=60
scrinium run downloadsorter dry
scrinium run downloadsorter
scrinium run downloadsorter action=20261218-163814
```

There is one tool command, `history`, which lists the latest journal runs:

```
scrinium tool downloadsorter history
```

## Install

Scrinium ships no tools of its own, every tool arrives as a `.tool` package:

1. Download `downloadsorter.tool` from the [latest release](../../releases/latest).
2. Open Scrinium, go to Settings, Tools, add tool, and pick the file.
3. The tool appears in the tool list. Open it to see its settings.

## Layout

```
downloadsorter/            the tool itself, packable as a .tool file
  tool.json                manifest: id, name, version, author, source
  __init__.py              tool contract: NAME, SETTINGS, check(), start(), preview(), run_action()
  logic/rules.py           categories, planning, apply, undo, journal
  language/en.py           English display texts
  language/de.py           German display texts
tests/                     pytest suite for planning, moving, undo and language folders
```

The tool runs **inside Scrinium**. It reads its own settings file and never
imports host settings fields, so it stays valid when the host changes.

## Requirements

* Scrinium, any version that knows the `.tool` package format and per-tool texts
* Python 3.11 or newer

No network access, no external packages.

## Development

Run the tool's own tests from this folder (they need pytest and no Scrinium
checkout):

```
python -m pytest tests -q
```

Pack the tool whenever you want to test it:

```python
from scrinium import package
package.pack("downloadsorter", "downloadsorter.tool", version="3.0.0")
```

Then add the resulting file in Scrinium under Settings, Tools.

## License

GNU Affero General Public License v3.0 (AGPL-3.0), see [LICENSE](LICENSE).
Copyright (c) 2026 Justin Case.
