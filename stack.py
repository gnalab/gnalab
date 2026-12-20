"""The stack icons for the README (icons/<name>.svg): python3 stack.py
Each is a logo from simple-icons with its name underneath, switching to cream in dark mode. Run again after changing the lists."""
import os
import re
import urllib.request

NOW = [
    ("code", [("C#", "dotnet"), ("TypeScript", "typescript"), ("Python", "python"), ("QML", "qt")]),
    ("systems", [("NixOS", "nixos"), ("Linux", "linux")]),
    ("tech art", [("UE5", "unrealengine"), ("Blender", "blender"), ("Houdini", "houdini")]),
]
NEXT = [
    ("rendering", [("C++", "cplusplus"), ("Vulkan", "vulkan"), ("OpenGL", "opengl"), ("HLSL · GLSL", None)]),
]
INK, CREAM, ACCENT = "#1C1C22", "#F1EEE8", "#E8B36A"
ZOOM = {"vulkan": 2.3, "opengl": 2.0}   # wordmarks: wide and flat inside their 24×24 box
STYLE = (f"<style>.f{{fill:{INK}}}.s{{stroke:{INK}}}text{{fill:{INK};font:12px ui-monospace,'SF Mono',Menlo,Consolas,monospace}}"
         f"@media (prefers-color-scheme:dark){{.f,text{{fill:{CREAM}}}.s{{stroke:{CREAM}}}}}</style>")
W, H, SIZE = 88, 76, 34    # one tile: the logo on top, its name underneath


def icon(slug):
    req = urllib.request.Request(f"https://cdn.simpleicons.org/{slug}", headers={"User-Agent": "stack-icons"})
    with urllib.request.urlopen(req, timeout=20) as res:
        return re.search(r'<path d="([^"]+)"', res.read().decode()).group(1)


def tile(label, art):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{label}">'
            f'{STYLE}<g transform="translate({W / 2} {SIZE / 2 + 4})">{art}</g>'
            f'<text x="{W / 2}" y="{H - 8}" text-anchor="middle">{label}</text></svg>')


def logo(slug):
    k = SIZE / 24 * ZOOM.get(slug, 1)
    return f'<path class="f" transform="scale({k:.3f}) translate(-12 -12)" d="{icon(slug)}"/>'


# shaders have no logo: the triangle every renderer starts with
r = SIZE / 2 - 2
PTS = ((0, -r), (-r * 1.1, r * 0.85), (r * 1.1, r * 0.85))
TRIANGLE = (f'<path class="s" d="M{PTS[0][0]} {PTS[0][1]}L{PTS[1][0]:.1f} {PTS[1][1]:.1f}L{PTS[2][0]:.1f} {PTS[2][1]:.1f}Z" '
            'fill="none" stroke-width="1.8" stroke-linejoin="round"/>'
            + "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{ACCENT}"/>' for x, y in PTS))

if __name__ == "__main__":
    os.makedirs("icons", exist_ok=True)
    for _, group in NOW + NEXT:
        for label, slug in group:
            name = slug or "shaders"
            open(f"icons/{name}.svg", "w").write(tile(label, logo(slug) if slug else TRIANGLE))
    print(" ".join(sorted(os.listdir("icons"))))
