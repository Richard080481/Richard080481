"""Add one tail segment per eaten contribution to Platane/snk v3 SVGs."""

import argparse
from pathlib import Path
import re
import xml.etree.ElementTree as ET


KEYFRAMES = re.compile(r"@keyframes ([\w-]+)\{((?:[^{}]|\{[^{}]*\})*)\}")
TRANSLATE = re.compile(r"transform:translate\(([-\d.]+)px,([-\d.]+)px\)")


def grow_svg(svg):
    ET.fromstring(svg)
    if 'class="s g' in svg:
        raise ValueError("SVG already has a growing tail")
    animations = dict(KEYFRAMES.findall(svg))
    head = []
    for selectors, x, y in re.findall(
        r"([\d.% ,]+)\{transform:translate\(([-\d.]+)px,([-\d.]+)px\)\}",
        animations.get("s0", ""),
    ):
        head.extend((float(t.rstrip("%")), float(x), float(y))
                    for t in selectors.split(","))
    head.sort()
    parts = re.findall(r'<rect class="s s\d+"[^>]*/>', svg)
    duration = re.search(r"\.s\{[^}]*?([\d.]+)ms", svg)
    if len(head) < 2 or not parts or not duration:
        raise ValueError("Unsupported snake SVG: missing route, body, or duration")

    # Keyframe percentages are rounded upstream. Recover the exact grid-step
    # clock from route distance, so rounding errors do not accumulate in the tail.
    head_rect = ET.fromstring(parts[0])
    cell = float(head_rect.attrib["width"]) + 2 * float(head_rect.attrib["x"])
    steps = sum(round((abs(q[1] - p[1]) + abs(q[2] - p[2])) / cell)
                for p, q in zip(head, head[1:]))
    count = steps + 1
    route = [(round(t * count / 100), x, y) for t, x, y in head]
    if route[-1][0] != steps:
        raise ValueError("Unsupported snake route timing")

    meals = []
    for name, frames in animations.items():
        if re.fullmatch(r"c[0-9a-z]+", name):
            # The block fades to empty across t +/- 0.01 percent.
            match = re.search(r"([\d.]+)%\{fill:var\(--c[1-9]\d*\)\}", frames)
            if not match:
                raise ValueError(f"Unsupported contribution animation: {name}")
            meals.append(round((float(match[1]) + 0.01) * count / 100))
    meals.sort()

    initial = []
    for i in range(min(2, len(parts))):
        match = re.search(rf"\.s\.s{i}\{{([^}}]+)\}}", svg)
        initial.append(tuple(map(float, TRANSLATE.search(match[1]).groups())))
    dx, dy = ((initial[1][0] - initial[0][0], initial[1][1] - initial[0][1])
              if len(initial) > 1 else (cell, 0))

    def percent(frame):
        return f"{frame * 100 / count:.6f}".rstrip("0").rstrip(".") + "%"

    styles, rectangles = [], []
    for number, meal in enumerate(meals, start=len(parts)):
        # A body segment follows the head's earlier positions. New segments
        # become visible at the tail exactly when a contribution is eaten.
        points = [(0, initial[0][0] + dx * number,
                   initial[0][1] + dy * number)]
        points.extend((frame + number, x, y) for frame, x, y in route
                      if frame + number < count)
        # End on the route, rather than letting CSS interpolate back to the
        # initial transform before the animation actually restarts.
        source_frame = count - number
        if source_frame < 0:
            end_x = initial[0][0] - dx * source_frame
            end_y = initial[0][1] - dy * source_frame
        else:
            left, right = next((p, q) for p, q in zip(route, route[1:])
                               if p[0] <= source_frame <= q[0])
            fraction = (source_frame - left[0]) / (right[0] - left[0])
            end_x = left[1] + fraction * (right[1] - left[1])
            end_y = left[2] + fraction * (right[2] - left[2])
        points.append((count, end_x, end_y))
        frames = "".join(f"{percent(t)}{{transform:translate({x:g}px,{y:g}px)}}"
                         for t, x, y in points)
        show = (f"0%{{opacity:0}}{percent(meal)}{{opacity:1}}100%{{opacity:1}}"
                if meal else "0%,100%{opacity:1}")
        styles.append(
            f"@keyframes g{number}{{{frames}}}"
            f"@keyframes v{number}{{{show}}}"
            f".s.g{number}{{animation:g{number} {duration[1]}ms linear infinite,"
            f"v{number} {duration[1]}ms steps(1,end) infinite}}"
        )
        rectangles.append(re.sub(r'class="s s\d+"', f'class="s g{number}"', parts[-1]))

    # Draw the head last so it remains visible when the growing tail crosses it.
    body_start = svg.index(parts[0])
    svg = svg[:body_start] + "".join(reversed(rectangles)) + svg[body_start:]
    return svg.replace("</style>", "".join(styles) + "</style>", 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svgs", nargs="+", type=Path)
    args = parser.parse_args()
    for path in args.svgs:
        result = grow_svg(path.read_text(encoding="utf-8"))
        path.write_text(result, encoding="utf-8")
        print(f"Added growing tail: {path}")
