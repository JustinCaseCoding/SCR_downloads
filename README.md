# SCR_downloads

The official download sorting tool for Scrinium.

Scrinium files everything that lands in the downloads folder into categories:
images, videos, music, documents, archives, programs and the rest of the
built-in table. Every run is planned first, nothing moves without a preview,
and every move can be undone from the journal.

## Layout

```
downloadsorter/            the tool itself, packable as a .tool file
  tool.json                manifest: id, name, version
  __init__.py              tool contract: NAME, check(), starte()
  logik/regeln.py          categories, planning, apply, undo, history
```

The tool runs **inside Scrinium**. It uses the host for settings and paths
(`from scrinium import settings`), so it is not a standalone program.

## Install

Scrinium ships no tools of its own - every tool comes in as a `.tool`
package. Either copy `downloadsorter/` into the `tools/` folder of a
Scrinium checkout, or pack it:

```python
from scrinium import paket
paket.packen("downloadsorter", "downloadsorter.tool", version="1.0.0")
```

and then pick the resulting `downloadsorter.tool` in Scrinium under
Settings -> Tools -> add tool.

## Requirements

* Scrinium, any version that knows the `.tool` package format
* Python 3.11 or newer

No network access, no external packages. The tool only reads names, sizes
and timestamps and moves files inside the downloads folder.

## License

GNU Affero General Public License v3.0 (AGPL-3.0) - see [LICENSE](LICENSE).
Copyright (c) 2026 Justin Case.
