# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""Render a local, script-free inspection sheet for a checked G4C design."""
import base64
from html import escape
import re

from camera_rules import configuration_ready


def render(body, files):
    theme = body["theme"]
    page = body["page"]
    width, height = page["width"], page["height"]
    artwork, controls, index = [], [], []
    images = {}

    def color(name):
        value = theme.get(name, name)
        return "#" + value if re.fullmatch("[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?", value) else "none"

    def image(name):
        if name not in images:
            mime = "png" if name.endswith(".png") else "jpeg"
            data = base64.b64encode(files[name]).decode()
            key = "asset" + str(len(images))
            images[name] = (key, f'<image id="{key}" width="1" height="1" preserveAspectRatio="none" '
                                 f'href="data:image/{mime};base64,{data}"/>')
        return images[name][0]

    def paint(component, ox, oy, sx, sy):
        for layer in component["layers"]:
            x, y, w, h = layer["frame"]
            x, y, w, h = ox + sx*x, oy + sy*y, w*sx, h*sy
            name = escape(layer["id"])
            action = layer.get("action") or layer.get("repeat") or layer.get("drag")
            kind = layer.get("type")
            box = f'x="{x}" y="{y}" width="{w}" height="{h}"'
            label = escape(str(action or kind or "group"))
            index.append(f"<li><b>{name}</b> · {label}</li>")
            if action:
                controls.append(f'<rect {box}><title>{name} · {label}</title></rect>')
            if (not layer.get("initiallyVisible", True) or not configuration_ready(layer)
                    or "stages" in layer or "dismissTarget" in layer
                    or "idle" not in layer.get("phases", ["idle"]) or layer.get("condition") in
                    ("stoppable", "shutterPulse", "focusLocked", "recording", "manualExpanded", "pressed")):
                continue
            title = f"<title>{name}</title>"
            artwork.append(f'<g opacity="{layer.get("opacity", 1)}" transform="rotate({layer.get("rotation", 0)} '
                           f'{x+w/2} {y+h/2})">{title}')
            if kind == "finder" or kind == "image" and layer.get("preview") == "album":
                # Camera covers are 4:3. Keep the whole viewport filled without stretching the artwork.
                artwork.append(f'<svg {box} viewBox="0 0 4 3" preserveAspectRatio="xMidYMid slice" overflow="hidden">'
                               f'<use href="#{image("media/cover.jpg")}" transform="scale(4 3)"/></svg>')
            elif kind == "image" and layer.get("source") in files:
                artwork.append(f'<use href="#{image(layer["source"])}" transform="translate({x} {y}) scale({w} {h})"/>')
            elif kind == "shape":
                radius = min(w,h)/2 if layer.get("shape") == "circle" else layer.get("radius", 0)
                artwork.append(f'<rect {box} rx="{radius}" fill="{color(layer.get("color",""))}" '
                               f'stroke="{color(layer.get("stroke",""))}" stroke-width="{layer.get("strokeWidth",1)}"/>')
            elif kind == "text" or layer.get("repeat"):
                text = layer.get("text") or layer.get("read") or layer.get("icon") or layer.get("repeat") or name
                artwork.append(f'<text x="{x+w/2}" y="{y+h/2}" font-size="{layer.get("size",12)}" '
                               f'fill="{color(layer.get("color","primary"))}">{escape(str(text))}</text>')
            elif "children" in layer:
                child = layer["children"]
                paint(child, x, y, w/child["width"], h/child["height"])
            artwork.append("</g>")

    paint(page, 0, 0, 1, 1)
    defs = "".join(item[1] for item in images.values())
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>G4C · Layout</title>
<style>
body{{background:#17191f;color:#f5f5f6;max-width:920px;margin:4vh auto;font:15px system-ui;padding:0 20px}}
main{{display:flex;gap:40px;flex-wrap:wrap}}section{{flex:1;min-width:230px}}p,li{{line-height:1.55;color:#adb2c3}}
b{{color:white}}svg#sheet{{background:{color("background")};width:min(100%,410px);height:auto;align-self:start}}
text{{text-anchor:middle;dominant-baseline:central}}#hits{{display:none;fill:#00d8ff33;stroke:#21cfff}}
input:checked~main #hits{{display:block}}ol{{max-height:55vh;overflow:auto}}label{{display:inline-block;margin:0 0 18px 6px}}
</style><input type="checkbox" id="toggle"><label for="toggle">触区 · Controls</label>
<main><svg xmlns="http://www.w3.org/2000/svg" id="sheet" viewBox="0 0 {width} {height}">
<defs>{defs}</defs>{''.join(artwork)}<g id="hits">{''.join(controls)}</g></svg>
<section><h1>G4C · {width} × {height}</h1><p>设计坐标示意。取景使用等比居中裁切的封面，部分状态、图标、重复项和触区仅作标记。布局适配、手势、收片与成像请在 App 中验证。</p>
<p>Design coordinates with a center-cropped cover as a stand-in. States, symbols, repeated controls and hit areas are approximate. Verify layout, gestures, motion and output in the app.</p>
<ol>{''.join(index)}</ol></section></main></html>"""
