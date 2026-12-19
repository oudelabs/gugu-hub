# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
import base64
import json
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

import camera_rules as validate
import g4_check as g4
from g4_check import require

SCHEMA = validate.ROOT / "references/camera.schema.json"

def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def is_trial(identifier):
    return identifier.startswith("74726961-6c00-")


def apply_trial(files, revision):
    """Derive a stable UUID for local installs. Only the output root changes."""
    import uuid
    root = g4.read_json(files["manifest.json"], "manifest.json")
    require(isinstance(root, dict), "Expected a camera manifest")
    g4.check_identity("camera", root.get("id"), root.get("version"), "manifest.json")
    require(not is_trial(root["id"]), "Build trials from the original camera source")
    require(type(revision) is int and 1 <= revision <= 9007199254740991, "Invalid trial revision")
    digest = g4.sha(b"gugu-camera-trial:" + root["id"].encode("ascii"))
    root["id"] = str(uuid.UUID(hex="747269616c00" + digest[:20], version=4))
    root["version"] = revision
    files["manifest.json"] = encode(root)


def indexed_files(files):
    """Exclude the root manifest. Check builds separately and index embedded recipe manifests as supplied."""
    return {path: data for path, data in files.items()
            if path != "manifest.json" and not re.match(r"recipes/[^/]+/nodes/[^/]+/[^/]+/builds/[^/]+/", path)}


def encode_manifest(manifest, files):
    require(isinstance(manifest, dict) and "files" not in manifest, "Index only drafts without a files table")
    table = {path: {"bytes": len(data), "sha256": g4.sha(data)}
             for path, data in indexed_files(files).items()}
    return encode({**manifest, "files": table})


def archive(files, output):
    with ZipFile(output, "x") as package:
        for path, data in sorted(files.items()):
            g4.check_path(path, 640)
            info = ZipInfo(path)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, data, ZIP_DEFLATED if path.endswith((".json", ".txt")) else ZIP_STORED)

def body_files(definition):
    if isinstance(definition, list):
        for item in definition:
            yield from body_files(item)
    if isinstance(definition, dict):
        for key, value in definition.items():
            if key in ("states", "textTranslations"):
                continue
            if key in ("layout", "source", "mask", "rotor") and isinstance(value, str):
                yield value
            elif key in ("sounds", "fonts"):
                yield from value.values()
            else:
                yield from body_files(value)


def visible_rect(layer, clip):
    import math
    x, y, w, h = layer["frame"]
    if clip is not None and (clip[0] >= clip[2] or clip[1] >= clip[3]):
        return 0, 0, 0, 0
    if (clip is None or layer.get("upright") or
            any(key in layer for key in ("region", "onFinder", "mappings", "degreesPerStep"))):
        return 0, 0, w, h
    left, top, right, bottom = clip
    angle = -layer.get("rotation", 0) * math.pi / 180
    c, s = math.cos(angle), math.sin(angle)
    sign = -1 if layer.get("mirrorX") else 1
    points = [(u - (x + w/2), v - (y + h/2)) for u in (left, right) for v in (top, bottom)]
    xs = [sign * (u*c - v*s) + w/2 for u, v in points]
    ys = [u*s + v*c + h/2 for u, v in points]
    return max(0, min(xs)), max(0, min(ys)), min(w, max(xs)), min(h, max(ys))


def standby(page, mode, plan, *, reflows=False):
    """Check initial controls per layout in parent coordinates."""
    count = {"finder": 0, "quick": 0}
    controls = set()
    regions = plan.regions
    plan.mode_limit = 0

    def visit(component, clip):
        has_graphic = False
        anchors = {layer["id"] for layer in component["layers"] if layer.get("type") == "finder"
                   and ("region" not in layer or layer["region"] in regions) and validate.visible_at_rest(layer)}
        for layer in component["layers"]:
            if ("region" in layer and layer["region"] not in regions or
                    "onFinder" in layer and layer["onFinder"] not in anchors):
                continue
            if not validate.visible_at_rest(layer, container=True):
                continue
            left, top, right, bottom = visible_rect(layer, clip)
            reachable = left < right and top < bottom
            kind, action = layer.get("type"), layer.get("action")
            if kind in count:
                count[kind] += 1
            x, y, w, h = layer["frame"]
            if kind == "finder" or action in ("shutter", "photo"):
                require(reachable and x < component["width"] and y < component["height"] and x+w > 0 and y+h > 0,
                        f"{mode}.{layer['id']} viewfinder or shutter outside the canvas")
            graphic = validate.has_marker(layer)
            if "children" in layer and kind != "finder" and "repeat" not in layer:
                child = layer["children"]
                sx, sy = child["width"]/w, child["height"]/h
                child_clip = (left*sx, top*sy, right*sx, bottom*sy)
                if reachable and reflows and any("pin" in item for item in child["layers"]):
                    child_clip = None
                graphic = visit(child, child_clip) or graphic
            if action in ("album", "settings"):
                require(reachable and min(w, h) >= 36 and x >= 0 and y >= 0 and x+w <= component["width"]
                        and y+h <= component["height"], f"{mode}.{layer['id']} invalid control position or size at rest")
                require(graphic, f"{mode}.{layer['id']} missing visible button marker")
            if not reachable:
                continue
            has_graphic = has_graphic or graphic
            if layer.get("repeat") == "modes":
                plan.mode_limit = max(plan.mode_limit, layer.get("limit", 3))
            if layer.get("hold") == "record":
                controls.add("record")
            if action:
                controls.add(action)
        return has_graphic

    visit(page, None if reflows else (0, 0, page["width"], page["height"]))
    for action in ("photo", "shutter", "record"):
        if action not in controls:
            plan.capture.discard(action)
    require(count["finder"] == 1 and count["quick"] <= 1, f"{mode} invalid number of viewfinders or quick bars")
    require({"settings", "album"} <= controls and {"photo", "shutter"} & controls, f"{mode} missing controls at rest")


def check_body(files, camera, strings, exe, *, warnings=None):
    pages = {p: g4.read_json(data, p) for p, data in files.items() if p.endswith(".json")}
    fonts = {p: data for p, data in files.items() if p.endswith((".ttf", ".otf"))}
    require(sum(map(len, fonts.values())) <= 16 << 20, "Fonts exceed 16 MiB")
    payload = {"manifest": camera, "strings": strings, "pages": pages,
               "fontData": {p: base64.b64encode(data).decode("ascii") for p, data in fonts.items()}}
    converted = subprocess.run([exe, SCHEMA], input=encode(payload),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    require(converted.returncode == 0, converted.stderr.decode(errors="replace").strip())
    result = json.loads(converted.stdout)
    body = result["definition"]
    fonts = body.get("fonts", {})
    require(sum(len(files.get(name, b"")) for name in set(fonts.values())) <= 16 << 20, "Fonts exceed 16 MiB")
    used = set(result["components"]) | set(body_files(body))
    require(used == files.keys(), f"Missing or unreferenced body files {sorted(used.symmetric_difference(files))[:4]}")
    pixels = 0
    with TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        for path, data in files.items():
            if path.endswith((".ttf", ".otf")):
                require(path in fonts.values() and len(data) <= 8 << 20, path)
            elif path.endswith(".png"):
                require(data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24, path)
                offset = 8
                while offset + 12 <= len(data):
                    size, name = struct.unpack_from(">I4s", data, offset)
                    require(name != b"acTL", path)
                    offset += 12 + size
                w, h = struct.unpack(">II", data[16:24])
            elif path.endswith((".jpeg", ".jpg")):
                w, h = g4.jpeg_size(data)
            else:
                require(path.endswith((".wav", ".json")), path)
            if path.endswith((".png", ".jpeg", ".jpg")):
                require(0 < w <= 2048 and 0 < h <= 2048, path)
                pixels += w * h
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        require(pixels <= 32_000_000, "Body images exceed 32 million pixels")
        entry = root / "page.body.json"
        entry.write_bytes(encode(body))
        validate.read.cache_clear()
        plans = validate.validate(entry, True, {}, converted=body)
        for mode, plan in plans.items():
            standby(body["page"], mode, plan, reflows="layout" in body)
        validate.camera_controls(camera, plans, "manifest.json")
        if warnings is not None:
            inactive = {name for plan in plans.values() for name in plan.inactive_focus_controls}
            if inactive:
                warnings.append("Controls inside focusMarker receive no input. Move these layers outside the marker: " + ", ".join(sorted(inactive)))
    return body


def check(files, exe, *, official_nodes=None, recipe_reports=None, language=None, warnings=None):
    require(0 < len(files) <= 10000 and sum(map(len, files.values())) <= 512 << 20, "Camera file count or size exceeds the limit")
    for path, value in files.items():
        g4.check_path(path, 640)
        require(value and (not path.endswith(".json") or len(value) <= 2 << 20), path)
    require("manifest.json" in files, "Missing manifest.json")
    m = g4.read_json(files["manifest.json"], "manifest.json")
    if isinstance(m, dict) and type(m.get("cameraLevel")) is int and m["cameraLevel"] > 1:
        raise g4.Invalid(f'manifest.json.cameraLevel {m["cameraLevel"]} requires a newer checker and app')
    schema = json.loads(SCHEMA.read_bytes())
    required = set(schema["required"])
    g4.object_fields(m, required, set(schema["properties"]) - required, "manifest.json")
    require(m["type"] == "ai.oude.camera", "Expected ai.oude.camera in manifest.json.type")
    require(type(m["cameraLevel"]) is int and m["cameraLevel"] == 1, "Expected integer 1 in manifest.json.cameraLevel")
    g4.check_identity("camera", m["id"], m["version"], "manifest.json")
    if "author" in m:
        g4.check_author(m["author"], "manifest.json")
    if "derivedFrom" in m:
        g4.check_derived(m["derivedFrom"], "camera", "manifest.json", m["id"])
    if "tags" in m:
        require(isinstance(m["tags"], list) and 1 <= len(m["tags"]) <= 16 and
                all(isinstance(t, str) and t for t in m["tags"]), "tags")
    validate.capture_options(m, "manifest.json")
    validate.lens_policy(m, "manifest.json")
    g4.check_file_table(m["files"], indexed_files(files), "manifest.json")
    require(m["cover"] == g4.COVER and m["license"].startswith("licenses/") and m["license"] in files, "cover / license")
    g4.check_cover(files, "camera", (1280, 960), [])
    g4.check_localizations(m, files, {m["title"], m["description"]}, "camera")
    strings = g4.read_json(files[m["localizations"][m["defaultLanguage"]]], "localizations")
    require(strings[m["title"]].strip() and strings[m["description"]].strip(), "title / description")
    body = {p: data for p, data in files.items() if p.startswith("body/")}
    require(sum(map(len, body.values())) <= 64 << 20, "Body exceeds 64 MiB")
    definition = check_body(body, m, strings, exe, warnings=warnings)
    if language is not None:
        tag = next((key for key in m["localizations"] if key.lower() == language.lower()), None)
        require(tag, "Choose a language from: " + ", ".join(m["localizations"]))
        if tag != m["defaultLanguage"]:
            translated = g4.read_json(files[m["localizations"][tag]], tag)
            definition = check_body(body, m, {**strings, **translated}, exe)
    allowed = {"manifest.json", g4.COVER, *m["localizations"].values(), *body}
    releases = m["recipes"]
    require(isinstance(releases, list) and len(releases) <= 16 and
            len({r["id"] for r in releases}) == len(releases), "recipes")
    catalog = g4.official_node_catalog(official_nodes) if releases else None
    for ref in releases:
        prefix = "recipes/" + ref["id"] + "/"
        contents = {p[len(prefix):]: v for p, v in files.items() if p.startswith(prefix)}
        require(sum(map(len, contents.values())) <= 256 << 20, prefix)
        for path in contents:
            g4.check_path(path, 512)
            require(not path.startswith("nodes/ai.oude.node."), prefix + path)
            allowed.add(prefix + path)
        report = g4.check_recipe(contents, catalog=catalog)
        require(type(ref["version"]) is int and ref == {k: report[k] for k in ("id", "version", "digest")}, prefix)
        if recipe_reports is not None:
            uses = g4.read_json(contents["manifest.json"], prefix + "manifest.json")["uses"]
            enabled = [mode for mode, use in uses.items() if use["enabled"]]
            report["compatibleCaptureModes"] = [mode for mode in m["captureModes"] if mode in enabled]
            if not report["compatibleCaptureModes"]:
                report["warnings"].append(f"No enabled recipe input {enabled} matches the camera captureModes {m['captureModes']}")
            recipe_reports.append(report)
    require(all(p in allowed or p.startswith("licenses/") for p in files), "Unlisted files")
    return m, definition


def read(path):
    require(path.stat().st_size <= 528 << 20, "Camera package too large")
    g4.LIMITS["camera"] = 512 << 20
    g4.PATH_LIMITS["camera"] = 640
    return g4.read_entries(path.read_bytes(), "camera")
