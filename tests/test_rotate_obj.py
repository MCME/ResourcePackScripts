"""rotate_obj: baking a blockstate's turns into an .obj before objmc reads it."""

from pathlib import Path

import pytest
import rotate_obj


def _turn(tmp_path, lines, rotations):
    source = tmp_path / "in.obj"
    target = tmp_path / "out.obj"
    source.write_text("".join(line + "\n" for line in lines))
    rotate_obj.rotate_obj_file(source, target, rotations)
    return [line.split() for line in target.read_text().splitlines()]


def _coords(parts):
    return [float(value) for value in parts[1:4]]


def test_a_position_turns_about_the_block_centre(tmp_path):
    (line,) = _turn(tmp_path, ["v 1.5 0.5 0.5"], [("z", 90)])
    assert line[0] == "v"
    assert _coords(line) == pytest.approx([0.5, 1.5, 0.5])


def test_turns_are_applied_in_the_order_given(tmp_path):
    """Minecraft turns about x, then y, then z. A point above the centre goes
    north-south under x=90, and y=90 then carries it east-west; the other way
    round, y leaves it where it is and x alone moves it."""
    (x_then_y,) = _turn(tmp_path, ["v 0.5 1.5 0.5"], [("x", 90), ("y", 90)])
    assert _coords(x_then_y) == pytest.approx([1.5, 0.5, 0.5])

    (y_then_x,) = _turn(tmp_path, ["v 0.5 1.5 0.5"], [("y", 90), ("x", 90)])
    assert _coords(y_then_x) == pytest.approx([0.5, 0.5, 1.5])


def test_a_normal_turns_without_the_centre_shift(tmp_path):
    (line,) = _turn(tmp_path, ["vn 0 1 0"], [("x", 90)])
    assert line[0] == "vn"
    assert _coords(line) == pytest.approx([0.0, 0.0, 1.0])


def test_other_lines_are_kept(tmp_path):
    lines = ["# comment", "vt 0.25 0.75", "f 1/1 2/2 3/3", "usemtl stone"]
    assert _turn(tmp_path, lines, [("y", 180)]) == [line.split() for line in lines]


def _game_rotations():
    fixture = Path(__file__).parent / "fixtures" / "minecraft_rotations.txt"
    angles = {"R0": 0, "R90": 90, "R180": 180, "R270": 270}
    for line in fixture.read_text().splitlines():
        if line and not line.startswith("#"):
            parts = line.split()
            yield [angles[p] for p in parts[:3]], [float(v) for v in parts[3:]]


@pytest.mark.parametrize("angles,expected", list(_game_rotations()))
def test_every_blockstate_rotation_matches_the_game(angles, expected):
    """The conversion negates each turn and applies them x, then y, then z;
    the result must be what Minecraft itself does with that blockstate's x, y
    and z (recorded from the 26.2 client in the fixture)."""
    turns = [(axis, -angle) for axis, angle in zip("xyz", angles) if angle]
    result = []
    for vector in [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0.3, 0.7, -0.2)]:
        for axis, angle in turns:
            vector = rotate_obj.rotate(vector, axis, angle)
        result += vector
    assert result == pytest.approx(expected, abs=1e-4)
