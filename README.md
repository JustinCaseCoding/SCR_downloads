# SCR_downloads

The official download sorting tool for Scrinium.

## Status

Version 3.0.0 replaces the broken 2.0.0 release: the old code read a host
field that no longer exists, so it could not start. This build reads and
writes its own settings file, uses the Scrinium tool UI and console commands,
and keeps working when the host changes its settings object.

## What it does

The tool sorts everything in the downloads folder into category folders
(images, videos, music, documents, archives, programs, code, fonts). Folder
rules come from a preset (by category, by extension, or custom), and own rules
like `.abc -> alphabet` override any preset. A folder is only created once a
file for it exists.

Every run is planned first: nothing moves without a preview, and each move can
be undone from the journal while the file is still there. Incomplete downloads
(`.crdownload`, `.part`, ...) and files younger than the minimum age are never
touched. Start after download is opt-in: an extension list that is empty by
default, ends with no pop-up windows, and logs to the console.

The tool reads names, sizes and timestamps only, and it never moves a file
outside the downloads folder.

## Install

Scrinium ships no tools of its own, every tool arrives as a `.tool` package:

1. Download `downloadsorter.tool` from the [latest release](../../releases/latest).
2. Open Scrinium, go to Settings, Tools, add tool, and pick the file.
3. The tool appears in the tool list. Open it to see its settings and controls.

## Layout

```
downloadsorter/            the tool itself, packable as a .tool file
  tool.json                manifest: id, name, version, author, source
  __init__.py              tool contract: check(), start(), preview(), run_action(), ui(), ui_event(), COMMANDS
  logic/rules.py           categories, folder rules, planning, apply, undo, journal
  language/en.py           English display texts
  language/de.py           German display texts
tests/                     pytest suite for rules, moving, undo, UI events and language folders
```

The tool runs **inside Scrinium**. It keeps its own settings in
`<config dir>/tools/downloadsorter.json` and never imports host settings
fields, so it stays valid when the host changes.

## Settings and commands

| setting | default | meaning |
| --- | --- | --- |
| `folder` | empty | folder to sort; empty means the user's `Downloads` |
| `preset` | `category` | folder rules to use: `category`, `extension` or `custom` |
| `min_age` | `30` | seconds a file must be old before it is touched |

Own rules and launch endings live in the same file and are changed through
the tool UI or the console commands:

```
scrinium tool downloadsorter
scrinium tool downloadsorter folder=/home/me/Downloads min_age=60
scrinium tool downloadsorter preset extension
scrinium tool downloadsorter rule .abc alphabet
scrinium tool downloadsorter rules
scrinium tool downloadsorter unrule .abc
scrinium run downloadsorter dry
scrinium run downloadsorter
scrinium tool downloadsorter preview
scrinium tool downloadsorter undo
scrinium tool downloadsorter history
```

The same actions are buttons in the tool UI: preset select, rule list with
add/remove, multi-select for launch endings, folder input with picker button,
minimum age, and the buttons preview, sort now, undo and history. Start after
download is armed only from the launch ending list; an empty list (the default)
keeps it off, and `.deb`/`.rpm` are never offered because they need root rights.

## Requirements

* Scrinium, any version that knows the `.tool` package format and the tool UI
* Python 3.11 or newer

No network access, no external packages. The tool only reads names, sizes and
timestamps and moves files inside the downloads folder.

## Development

Run the tests from this folder (they need pytest and no Scrinium checkout):

```
python -m pytest tests -q
```

Pack the tool whenever you want to test it:

```python
from scrinium import package
package.pack("downloadsorter", "downloadsorter.tool", version="3.0.0")
```

Then add the resulting file in Scrinium under Settings, Tools.

## .tool build note

Packaging only includes `downloadsorter/`; tests, README and LICENSE stay out of
the package. The manifest `tool.json` carries id, name, version, author,
description and source; the packer overrides the version with the `version`
argument. The package is a plain zip with `downloadsorter/tool.json` and
`downloadsorter/__init__.py` at the root of one top folder. The UI tree from
`ui()` is validated by the host normalizer, and every control with an `action`
is handled by `ui_event()`.

## License

GNU Affero General Public License v3.0 (AGPL-3.0), see [LICENSE](LICENSE).
Copyright (c) 2026 Justin Case.
