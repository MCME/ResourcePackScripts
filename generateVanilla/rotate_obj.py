import math
import sys
from pathlib import Path


def rotate(vertex, axis, angle):
    """Rotates a vertex or a normal."""
    x, y, z = vertex
    rad = math.radians(angle)

    if axis == 'x':
        new_y = y * math.cos(rad) - z * math.sin(rad)
        new_z = y * math.sin(rad) + z * math.cos(rad)
        return x, new_y, new_z
    elif axis == 'y':
        new_x = x * math.cos(rad) + z * math.sin(rad)
        new_z = -x * math.sin(rad) + z * math.cos(rad)
        return new_x, y, new_z
    elif axis == 'z':
        new_x = x * math.cos(rad) - y * math.sin(rad)
        new_y = x * math.sin(rad) + y * math.cos(rad)
        return new_x, new_y, z
    else:
        raise ValueError("Invalid axis. Needs to be 'x', 'y' or 'z'.")


def process_obj_line(line, rotations):
    """Applies every (axis, angle) turn, in order, to one `v` or `vn` line.

    A position turns about the block centre; a normal is a direction, so it
    turns about the origin.
    """
    parts = line.split()
    centre = 0.5 if parts[0] == "v" else 0.0
    vertex = tuple(float(value) - centre for value in parts[1:4])
    for axis, angle in rotations:
        vertex = rotate(vertex, axis, angle)
    rotated = " ".join(str(value + centre) for value in vertex)
    return f"{parts[0]} {rotated}\n"


def rotate_obj_file(input_file, output_file, rotations):
    """Turns all vertices and normals of a .obj file by each (axis, angle) in
    `rotations`, in order: Minecraft turns a model about x, then y, then z."""
    with open(input_file, "r") as file:
        lines = file.readlines()

    with open(output_file, "w") as file:
        for line in lines:
            if line.startswith("v ") or line.startswith("vn "):
                file.write(process_obj_line(line, rotations))
            else:
                # don't change other lines
                file.write(line)


if __name__ == "__main__":
    # check arguments
    if len(sys.argv) != 4:
        print("Usage: python3 rotate_obj.py <obj_file> <axis> <angle>")
        sys.exit(1)

    # read arguments from command line
    main_input_file = Path(sys.argv[1])
    main_axis = sys.argv[2].lower()
    main_angle = int(sys.argv[3])

    if not main_input_file.is_absolute():
        main_input_file = Path.cwd() / main_input_file
    # check angle (90, 180 oder 270)
    if main_angle not in [90, 180, 270]:
        print("Invalid angle. Needs to be 90, 180 oder 270.")
        sys.exit(1)

    # do rotation
    rotate_obj_file(main_input_file, main_input_file, [(main_axis, main_angle)])
