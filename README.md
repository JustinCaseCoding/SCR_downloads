# SCR_downloads

The official download sorting tool for Scrinium.

## Status

The published 2.0.0 does not start: `logic/rules.py` reads
`Settings.downloads_folder`, which the host settings object does not have. A
rewrite is planned (tool-own settings file, journal and undo, texts through the
tool's own language tables), tracked as issue #35 in the scrinium repository.
The section below describes what the tool is for.

## What it does

Scrinium files everything that lands in the downloads folder into categories:
images, videos, music, documents, archives, programs and the rest of the
built-in table. Every run is planned first, nothing moves without a preview,
and every move can be undone from the journal.

The tool reads names, sizes and timestamps only, and it never moves a file
outside the downloads folder.

## Install

Scrinium ships no tools of its own, every tool arrives as a `.tool` package:

1. Download `downloadsorter.tool` from the [latest release](../../releases/latest).
2. Open Scrinium, go to Settings, Tools, add tool, and pick the file.
3. The tool appears in the tool list. Open it to see its settings.

## Layout

```
downloadsorter/            the tool itself, packable as a .tool file
  tool.json                manifest: id, name, version, author, source
  __init__.py              tool contract: NAME, check(), start()
  logic/rules.py           categories, planning, apply, undo, history
```

The tool runs **inside Scrinium**. It uses the host for settings and paths, so
it is not a standalone program.

## Requirements

* Scrinium, any version that knows the `.tool` package format
* Python 3.11 or newer

No network access, no external packages. The tool only reads names, sizes and
timestamps and moves files inside the downloads folder.

## Development

Work from a Scrinium checkout and pack the tool whenever you want to test it:

```python
from scrinium import package
package.pack("downloadsorter", "downloadsorter.tool", version="2.0.0")
```

Then add the resulting file in Scrinium under Settings, Tools.

## License

GNU Affero General Public License v3.0 (AGPL-3.0), see [LICENSE](LICENSE).
Copyright (c) 2026 Justin Case.
