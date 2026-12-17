"""Every pack's pack.mcmeta, written the same way: which game versions the pack
is for, which overlay each newer version loads, and the description's version
and "for MC ..." part.

The packs are built for the server's version (BASE_FORMAT); each newer game
version that compiles shaders differently loads the pack's own copies from an
overlay (OVERLAYS) over assets/. Each overlay runs up to the next one's
first format; the newest stays open, as do the pack's formats, since a minor
release (26.4.1, 26.4.2) usually keeps what the newest overlay needs. An
overlay is only declared when the pack has its folder.

The description reads "<name> <version> for MC <oldest>-<newest>+". The
version is the release's tag when there is one (--tag, which the release
scripts pass), else the one the description has. Minecraft versions come from
pack_formats.json.

    python pack_meta.py <pack> [--tag <tag>]   write it
    python pack_meta.py <pack> --tag <tag> --description-only   only the description (a release's zips)
    python pack_meta.py <pack> --check         say what would change, change nothing (exit 1 if anything)
"""

import argparse
import json
import re
import sys
from pathlib import Path

PACK_MCMETA = "pack.mcmeta"
FORMATS_PATH = Path(__file__).resolve().parent / "pack_formats.json"

# The format the packs are built for: the servers' version
BASE_FORMAT = 88
# Overlay folder -> the first format that loads it, oldest first
OVERLAYS = {"mc26_3": 97, "mc26_4": 104}
# The top of an open range: far past any format Minecraft will reach soon
OPEN_FORMAT = 999

# "<name> <version>[ for MC ...]": a version starts with a digit, or v and a digit
DESCRIPTION = re.compile(r"^(?P<name>.*?)\s+(?P<version>v?\d[\w.\-+]*)(?:\s+for MC\b.*)?$", re.S)
FOR_MC = re.compile(r"\s+for MC\b.*$", re.S)


def load_formats(path=FORMATS_PATH) -> dict[int, str]:
    """pack format -> Minecraft version."""
    with open(path, encoding="utf-8") as f:
        return {int(k): v for k, v in json.load(f).items()}


def overlays_in(pack_root) -> list[dict]:
    """The overlay entries for the overlay folders the pack has, oldest first,
    each up to the next one's first format, the newest open."""
    present = [(name, first) for name, first in sorted(OVERLAYS.items(), key=lambda kv: kv[1])
               if (Path(pack_root) / name).is_dir()]
    entries = []
    for i, (name, first) in enumerate(present):
        last = present[i + 1][1] - 1 if i + 1 < len(present) else OPEN_FORMAT
        entries.append({"min_format": first, "max_format": last, "directory": name})
    return entries


def versions_text(entries, formats) -> str:
    """ "26.2-26.4+": the base's version to the newest overlay's, open."""
    oldest = formats.get(BASE_FORMAT, str(BASE_FORMAT))
    newest_format = entries[-1]["min_format"] if entries else BASE_FORMAT
    newest = formats.get(newest_format, str(newest_format))
    return f"{oldest}+" if newest == oldest else f"{oldest}-{newest}+"


def description(old: str, tag, entries, formats) -> str:
    """The description with the version (the tag, if given) and "for MC ..." part."""
    old = old if isinstance(old, str) else ""
    head = FOR_MC.sub("", old.strip())
    match = DESCRIPTION.match(head)
    name, version = (match.group("name"), match.group("version")) if match else (head, None)
    version = tag or version
    head = " ".join(part for part in (name, version) if part)
    return f"{head} for MC {versions_text(entries, formats)}"


def wanted(data: dict, pack_root, tag=None, formats=None, description_only=False) -> dict:
    """pack.mcmeta's data as it should be. Keys this doesn't manage stay, and
    so do the overlay entries of folders it doesn't know. description_only
    leaves the formats and overlays as they are (a release's zips: their
    formats are the build's, which the release note checks)."""
    formats = load_formats() if formats is None else formats
    data = json.loads(json.dumps(data))
    pack = data.setdefault("pack", {})
    entries = overlays_in(pack_root)
    if description_only:
        pack["description"] = description(pack.get("description", ""), tag, entries, formats)
        return data
    pack["pack_format"] = BASE_FORMAT
    pack["min_format"] = BASE_FORMAT
    pack["max_format"] = OPEN_FORMAT
    pack.pop("supported_formats", None)
    pack["description"] = description(pack.get("description", ""), tag, entries, formats)
    overlays = data.get("overlays", {})
    foreign = [e for e in overlays.get("entries", []) if e.get("directory") not in OVERLAYS]
    if entries or foreign:
        data["overlays"] = {**overlays, "entries": entries + foreign}
    else:
        data.pop("overlays", None)
    return data


def write(pack_root, tag=None, formats=None, description_only=False) -> bool:
    """Write the pack's pack.mcmeta as wanted(); whether it changed."""
    path = Path(pack_root) / PACK_MCMETA
    text = path.read_text(encoding="utf-8-sig")
    data = json.loads(text)
    new = wanted(data, pack_root, tag, formats, description_only)
    if new == data:
        return False
    indent = re.match(r"\{\s*\n([ \t]+)", text)
    path.write_text(json.dumps(new, indent=indent.group(1) if indent else 4, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def changes(pack_root, tag=None, formats=None) -> list[str]:
    """What write() would change, one line per key."""
    data = json.loads((Path(pack_root) / PACK_MCMETA).read_text(encoding="utf-8-sig"))
    new = wanted(data, pack_root, tag, formats)
    lines = []
    for key in ("pack_format", "min_format", "max_format", "supported_formats", "description"):
        before, after = data.get("pack", {}).get(key), new["pack"].get(key)
        if before != after:
            lines.append(f"pack.{key}: {before!r} -> {after!r}")
    if data.get("overlays") != new.get("overlays"):
        lines.append(f"overlays: {json.dumps(data.get('overlays'))} -> {json.dumps(new.get('overlays'))}")
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Write a pack's pack.mcmeta the way every MCME pack has it.")
    parser.add_argument("pack", help="The pack's folder (with pack.mcmeta at its top).")
    parser.add_argument("--tag", help="The release's tag, as the description's version.")
    parser.add_argument("--description-only", action="store_true",
                        help="Change only the description, as a release does to its zips.")
    parser.add_argument("--check", action="store_true", help="Only say what would change.")
    args = parser.parse_args(argv)
    if not (Path(args.pack) / PACK_MCMETA).is_file():
        print(f"pack_meta: no {PACK_MCMETA} in {args.pack}", file=sys.stderr)
        return 2
    if args.check:
        lines = changes(args.pack, args.tag)
        print("\n".join(lines) if lines else f"{args.pack}: {PACK_MCMETA} is as it should be")
        return 1 if lines else 0
    print(f"{args.pack}: {'wrote' if write(args.pack, args.tag, description_only=args.description_only) else 'unchanged'} {PACK_MCMETA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
