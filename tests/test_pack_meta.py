"""generateVanilla/pack_meta.py: every pack's pack.mcmeta written the same way."""

import json

import pack_meta
import pytest

FORMATS = {88: "26.2", 97: "26.3", 104: "26.4"}
OPEN = pack_meta.OPEN_FORMAT


@pytest.fixture
def pack(tmp_path):
    return tmp_path


def _mcmeta(pack, data):
    (pack / "pack.mcmeta").write_text(json.dumps(data, indent=2), encoding="utf-8")


def _read(pack):
    return json.loads((pack / "pack.mcmeta").read_text(encoding="utf-8"))


def test_each_overlay_runs_to_the_next_and_the_newest_stays_open(pack):
    (pack / "mc26_3").mkdir()
    (pack / "mc26_4").mkdir()
    assert pack_meta.overlays_in(pack) == [
        {"min_format": 97, "max_format": 103, "directory": "mc26_3"},
        {"min_format": 104, "max_format": OPEN, "directory": "mc26_4"},
    ]


def test_only_the_overlays_the_pack_has_are_declared(pack):
    (pack / "mc26_3").mkdir()
    assert pack_meta.overlays_in(pack) == [{"min_format": 97, "max_format": OPEN, "directory": "mc26_3"}]


def test_writes_formats_overlays_and_description(pack):
    (pack / "mc26_3").mkdir()
    (pack / "mc26_4").mkdir()
    _mcmeta(pack, {
        "pack": {"pack_format": 88, "min_format": 88, "max_format": 97, "description": "MCME Human v4.1.8 for MC 26.3 (and 26.2)"},
        "sodium": {"ignored_shaders": ["fog.glsl"]},
        "overlays": {"entries": [{"min_format": 97, "max_format": 97, "directory": "mc26_3"}]},
    })
    assert pack_meta.write(pack, formats=FORMATS)
    data = _read(pack)
    assert data["pack"] == {"pack_format": 88, "min_format": 88, "max_format": OPEN,
                            "description": "MCME Human v4.1.8 for MC 26.2-26.4+"}
    assert data["sodium"] == {"ignored_shaders": ["fog.glsl"]}
    assert [e["directory"] for e in data["overlays"]["entries"]] == ["mc26_3", "mc26_4"]
    assert not pack_meta.write(pack, formats=FORMATS)


def test_the_tag_becomes_the_version(pack):
    _mcmeta(pack, {"pack": {"pack_format": 88, "description": "MCME Erebor 0.1.12"}})
    pack_meta.write(pack, tag="v2.8.5", formats=FORMATS)
    assert _read(pack)["pack"]["description"] == "MCME Erebor v2.8.5 for MC 26.2+"


def test_a_description_without_a_version_gets_the_tag(pack):
    _mcmeta(pack, {"pack": {"pack_format": 88, "description": "MCME Rohan for MC 26.2"}})
    pack_meta.write(pack, tag="v1.0.0", formats=FORMATS)
    assert _read(pack)["pack"]["description"] == "MCME Rohan v1.0.0 for MC 26.2+"


def test_older_format_keys_give_way(pack):
    # Lothlorien's: formats older than the shader base can run
    _mcmeta(pack, {"pack": {"pack_format": 88, "supported_formats": [15, 255], "min_format": 15,
                            "max_format": 255, "description": "MCME Lothlorien v1.3.15"}, "meta": {"x": 1}})
    pack_meta.write(pack, formats=FORMATS)
    data = _read(pack)
    assert "supported_formats" not in data["pack"]
    assert (data["pack"]["min_format"], data["pack"]["max_format"]) == (88, OPEN)
    assert data["meta"] == {"x": 1}


def test_overlays_it_doesnt_know_stay(pack):
    (pack / "mc26_3").mkdir()
    foreign = {"min_format": 20, "max_format": 30, "directory": "1_21_1"}
    _mcmeta(pack, {"pack": {"pack_format": 88, "description": "x 1.0"}, "overlays": {"entries": [foreign]}})
    pack_meta.write(pack, formats=FORMATS)
    assert _read(pack)["overlays"]["entries"] == [{"min_format": 97, "max_format": OPEN, "directory": "mc26_3"}, foreign]


def test_keeps_the_files_indent(pack):
    (pack / "pack.mcmeta").write_text('{\n\t"pack": {"pack_format": 88, "description": "x 1.0"}\n}\n', encoding="utf-8")
    pack_meta.write(pack, formats=FORMATS)
    assert (pack / "pack.mcmeta").read_text(encoding="utf-8").startswith('{\n\t"pack"')


def test_check_changes_nothing(pack):
    _mcmeta(pack, {"pack": {"pack_format": 88, "description": "x 1.0"}})
    before = (pack / "pack.mcmeta").read_text(encoding="utf-8")
    assert pack_meta.main([str(pack), "--check"]) == 1
    assert (pack / "pack.mcmeta").read_text(encoding="utf-8") == before


def test_every_known_overlay_has_a_minecraft_version():
    formats = pack_meta.load_formats()
    assert pack_meta.BASE_FORMAT in formats
    for first in pack_meta.OVERLAYS.values():
        assert first in formats


def test_description_only_leaves_the_formats(pack):
    # a release's zip: its formats are the build's, which the release note checks
    data = {"pack": {"min_format": 97, "max_format": 97, "description": "MCME Human v4.1.8"}}
    _mcmeta(pack, data)
    pack_meta.write(pack, tag="v4.2.0", formats=FORMATS, description_only=True)
    assert _read(pack) == {"pack": {"min_format": 97, "max_format": 97, "description": "MCME Human v4.2.0 for MC 26.2+"}}
