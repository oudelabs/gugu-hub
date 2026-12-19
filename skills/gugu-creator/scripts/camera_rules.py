# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
import json
import math
import re
import sys
import wave
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "references/camera-body-rules.json").read_text(encoding="utf-8"))
DEFS = SCHEMA["$defs"]
ENTRIES = {"finder": "viewfinder", "focus": "tap to focus", "shutter": "shutter", "album": "album", "settings": "settings"}
ITEM_STATES = {"selected", "unselected", "pending", "highlighted", "unhighlighted", "hasSymbol", "noSymbol", "optical"}
PARAM_STATES = {"adjusting", "supported", "unsupported", "adjustable", "unavailable"}
ACTION_STATES = {"pressed", "released", "enabled", "disabled"}
VISIBLE_TAPS = {"album", "settings"}


def require(valid, at, reason):
    if not valid:
        raise ValueError(f"{at}  {reason}")


def fields(value, rule, at, *, converted=False):
    """Check schema fields and ranges here. The rules below check combinations."""
    if "$ref" in rule:
        rule = DEFS[rule["$ref"].split("/")[-1]]
    if "enum" in rule:
        if converted and rule is DEFS["action"] and value in ("stateTap", "stateHold", "stateDouble"):
            return
        require(value in rule["enum"], at, "Expected one of " + ", ".join(rule["enum"]))
        return
    kind = rule["type"]
    types = {"object": (dict,), "array": (list,), "number": (int, float), "integer": (int,),
             "boolean": (bool,), "string": (str,)}
    require(type(value) in types[kind], at, f"Expected {kind}")
    if kind == "object":
        for key in rule.get("required", []):
            require(key in value, f"{at}.{key}", "Missing required field")
        for key, child in value.items():
            if converted:
                if rule is SCHEMA and key in ("states", "fonts", "needsHorizon"):
                    continue
                if rule is DEFS["layer"]:
                    if key in ("expression", "initiallyVisible", "mappings", "stateTap", "stateHold", "stateDouble",
                               "tint", "align", "dateFormat", "timeFormat", "font"):
                        continue
                    if key == "read" and child in ("date", "time", "exposureOffset", "focalLength"):
                        continue
                if rule is DEFS["layer"]["properties"]["slide"] and key == "state":
                    continue
            require(key in rule["properties"], f"{at}.{key}", "Unknown field")
            fields(child, rule["properties"][key], f"{at}.{key}", converted=converted)
    elif kind == "array":
        require(len(value) >= rule.get("minItems", 0) and len(value) <= rule.get("maxItems", math.inf),
                at, "Expected frame [x,y,width,height]" if "prefixItems" in rule else "Empty array")
        for index, item in enumerate(value):
            child = rule["prefixItems"][index] if "prefixItems" in rule else rule["items"]
            fields(item, child, f"{at}[{index}]", converted=converted)
    elif kind == "string":
        require(len(value) >= rule.get("minLength", 0), at, "Empty value")
        if "pattern" in rule:
            require(re.fullmatch(rule["pattern"], value), at, f"Expected pattern {rule['pattern']}")
    elif kind in ("number", "integer"):
        require(math.isfinite(value), at, "Expected a finite number")
        if kind == "integer":
            require(value <= 2**63 - 1, at, "Integer out of range")
        for limit, symbol, valid in [
            ("minimum", "≥", value >= rule.get("minimum", -math.inf)),
            ("maximum", "≤", value <= rule.get("maximum", math.inf)),
            ("exclusiveMinimum", ">", value > rule.get("exclusiveMinimum", -math.inf)),
            ("exclusiveMaximum", "<", value < rule.get("exclusiveMaximum", math.inf))
        ]:
            if not valid:
                raise ValueError(f"{at} must be {symbol} {rule[limit]}")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, key, "Duplicate JSON key")
        result[key] = value
    return result


@lru_cache(maxsize=None)
def read(path, kind):
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        fields(data, SCHEMA if kind == "body" else DEFS[kind], "$")
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        raise ValueError(f"{path}  {exc}") from exc
    return data


def resource(root, name, at):
    require("\\" not in name and "\x00" not in name and all(p not in ("", ".", "..") for p in name.split("/")),
            at, f"Invalid relative asset path {name}")
    file = (root / name).resolve()
    require(file.is_relative_to(root), at, "Asset path leaves the package")
    require(file.is_file() and file.stat().st_size > 0, at, f"Missing or empty file {name}")
    return file


def layout(root, body, at):
    if "layout" not in body:
        return {"standard": set()}
    file = resource(root, body["layout"], at + ".layout")
    plans = {}
    for mode, plan in read(file, "layout").items():
        where = f"{file}  $.{mode}"
        require("pane" not in plan or "rail" not in plan, where, "Choose either pane or rail")
        require(sum(row.get("flexible", False) for row in plan["rows"]) <= 1, where, "At most one row may stretch")
        names = set()
        bands = plan["rows"] + [plan[k] for k in ("pane", "rail") if k in plan]
        for band in bands:
            for name in [band["id"]] + band.get("includes", []):
                require(name not in names, where, f"Duplicate region {name}")
                names.add(name)
        plans[mode] = names
    return plans


def gestures(layer, at):
    tap, drag = layer.get("action"), layer.get("drag")
    long, double = layer.get("longPress"), layer.get("doubleTap")
    if "slide" in layer:
        slide = layer["slide"]
        extent = layer["frame"][2 if slide["axis"] == "horizontal" else 3]
        require(not layer.keys() & {"type", "repeat", "drag", "bind", "action", "longPress", "doubleTap"},
                at + ".slide", "Slides require a plain group with actions on child layers")
        require(abs(slide["from"]) < extent and abs(slide["to"]) <= extent and slide["from"] != slide["to"],
                at + ".slide", "Use distinct endpoints with start inside the window and end within its length")
    if drag:
        require("bind" in layer and "step" in layer, at + ".drag", "Specify bind and a positive step")
        require(not tap or (drag == "vertical" and not long and not double),
                at + ".drag", "Tap allows only vertical drag without long press or double tap")
    require("holdMs" not in layer or long or layer.get("hold"), at + ".holdMs", "Specify a hold action")
    require("dragThreshold" not in layer or drag, at + ".dragThreshold", "Specify a drag action")
    if "tickLimit" in layer:
        require(drag == "angular", at + ".tickLimit", "Angular drag only")
    if "dragTravel" in layer:
        require(tap and drag == "vertical", at + ".dragTravel", "Damping requires both tap and vertical drag")
    if "hold" in layer:
        require(tap == "photo" and layer.get("type") not in ("finder", "quick")
                and "repeat" not in layer and not long and not double,
                at + ".hold", "Hold to record requires tap to shoot on a plain layer without long press or double tap")
        require(not drag or layer.get("bind") == "zoom", at + ".hold", "Hold to record allows only vertical zoom drag")
    if double:
        require(drag, at + ".doubleTap", "Double tap requires an adjustment area")
    if long:
        require(long not in ("photo", "shutter", "timer", "aspect") and
                (drag or (tap and tap not in ("shutter", "photo", "timer", "aspect"))),
                at + ".longPress", "Long press requires a compatible tap or adjustment")
    for key, action in (("action", tap), ("longPress", long), ("doubleTap", double)):
        if action in ("timer", "aspect"):
            require(key == "action" and not drag and "repeat" not in layer, at + "." + key, "Menus require a plain tap")
        if action == "toggle":
            require("flag" in layer, at + ".flag", "Specify a flag for toggle")
        if action in ("reset", "increment", "decrement"):
            require("bind" in layer, at + ".bind", f"{action} needs a parameter")
    require("collapseOnCapture" not in layer or tap == "toggle", at + ".collapseOnCapture", "Set action to toggle")


def repetition(layer, child, at):
    data, select = layer.get("repeat"), layer.get("select")
    if data in (None, "steps"):
        require(not layer.keys() & {"select", "arc", "columns", "limit", "footer"},
                at, "Selection requires a list of options")
    if not data:
        return
    require(not layer.keys() & {"longPress", "doubleTap", "drag"}, at, "Repeats cannot add drag, long press or double tap")
    if data == "steps":
        require("bind" in layer and ("step" in layer) != ("degreesPerStep" in layer)
                and layer.get("degreesPerStep", 1) != 0 and "action" not in layer,
                at, "Step templates require bind and either step or degreesPerStep without actions")
        return
    require(select, at + ".select", "Specify select for repeated choices")
    require("action" not in layer or select == "snap", at + ".action", "Only snap allows a center action")
    spacing = layer.get("spacing", 0)
    if select != "tap":
        require("columns" not in layer and "footer" not in layer and (select == "snap" or not spacing),
                at, "Columns and footer require tap. Spacing requires tap or snap")
    if "arc" in layer:
        arc = layer["arc"]
        require(select == "release", at + ".arc", "Arcs require release")
        require(0 < arc["end"] - arc["start"] < 360,
                at + ".arc", "Clockwise span from start to end must be strictly between 0 and 360 degrees")
        require(arc["innerRadius"] < arc["radius"] < min(layer["frame"][2:]) / 2,
                at + ".arc", "Inner radius must be smaller than the layout radius, which must be less than half the shorter side")
    if "columns" in layer:
        count = layer["columns"]
        require(count * child["width"] + (count - 1) * spacing <= layer["frame"][2],
                at + ".columns", "Columns and gaps exceed the container width")
    if "footer" in layer:
        require(all(layer["footer"][key] == child[key] for key in ("width", "height")),
                at + ".footer", "Footer and options must match in size")
    if select == "snap":
        require(layer.get("edgeFade", 0) <= layer["frame"][2] / 2, at + ".edgeFade", "Fade distance exceeds half the width")


def layer_rules(layer, at, item):
    kind, data = layer.get("type"), layer.get("repeat")
    if item:
        require(kind in (None, "shape", "text", "image") and not data and
                not layer.keys() & {"action", "drag", "longPress", "doubleTap", "slide"},
                at, "Item templates allow only shapes, text and images. Attach gestures to the parent")
    else:
        require(not layer.keys() & {"itemKey", "every"} and layer.get("condition") not in ITEM_STATES
                and layer.get("read") not in ("itemTitle", "itemNumber", "itemSymbol"),
                at, "Item data requires a repeat")
    if "every" in layer:
        require(item == "steps", at + ".every", "Parameter steps only")
    if "itemKey" in layer:
        keys = {"steps": ("negative", "zero", "positive", "higher", "lower"),
                "modes": ("photo", "video", "live")}
        require(layer["itemKey"] in keys.get(item, ()), at + ".itemKey", f"Invalid {item} key")
    if layer.get("condition") in PARAM_STATES:
        require("bind" in layer, at + ".bind", "Parameter conditions require bind")
    for key in ("stages", "configurations", "configurationTargets", "phases"):
        if key in layer:
            require(len(set(layer[key])) == len(layer[key]), at + "." + key, "Duplicate values")
    if "stageProgress" in layer:
        require(layer["stageProgress"] and layer.get("progress") and layer.get("condition") != "liveMode",
                at + ".stageProgress", "Only for display progress")
    if "motion" in layer:
        motion = layer["motion"]
        effect = motion["kind"]
        duration = motion.get("durationMs", 0)
        if effect == "pulse":
            valid = (len(motion) == 4 and 500 <= duration <= 4000 and kind not in ("finder", "quick")
                     and not layer.keys() & {"action", "drag", "slide", "repeat", "travelX", "travelY",
                                             "dismissTarget", "progress", "longPress", "doubleTap"})
        elif effect == "curl":
            valid = (len(motion) == 1 and layer.get("preview") == "capture"
                     and layer.get("stageProgress") and layer.get("travelY", 0) > 0)
        else:
            valid = len(motion) == 2 and 1 <= duration <= 1000
            if effect == "rotate":
                valid = valid and layer.get("select") == "release" and "rotor" in layer.get("arc", {})
            else:
                valid = valid and layer.get("condition") == "liveMode" and bool(layer.keys() & {"travelX", "travelY"})
        require(valid, at + ".motion", "Invalid motion settings or target layer")
    if "sweep" in layer:
        require(layer.get("progress") and layer["sweep"] != 0, at + ".sweep", "Use a nonzero sweep with progress enabled")
    axes = layer.keys() & {"travelX", "travelY"}
    require("travelEnd" not in layer or axes, at + ".travelEnd", "Specify travelX or travelY")
    if axes:
        require(len(axes) == 1, at, "Progress may travel along one axis only")
        axis = next(iter(axes))
        require(layer.get("progress") or layer.get("motion", {}).get("kind") == "slide",
                f"{at}.{axis}", "Enable progress or specify slide motion")
        require(layer[axis] != 0 and kind in (None, "shape", "image")
                and not layer.keys() & {"action", "drag", "longPress", "doubleTap", "slide", "repeat"},
                f"{at}.{axis}", "Progress travel must be nonzero on a passive image, shape or group")
    for key, target in (("shape", "shape"), ("preview", "image"), ("tile", "image"),
                        ("allowLock", "finder"), ("text", "text"), ("read", "text"), ("icon", "text")):
        require(key not in layer or kind == target, f"{at}.{key}", f"Only for {target} layers")
    if "albumFrame" in layer:
        frame = layer["albumFrame"]
        require(layer.get("preview") == "album", at + ".albumFrame", "Album thumbnails only")
        require(frame["imageSide"] + 2 * frame["strokeWidth"] <= frame["side"] <= min(layer["frame"][2:]),
                at + ".albumFrame", "Frame must fit the image and stroke within the layer")
    require(not data or not kind, at + ".repeat", "Omit type on repeat layers")
    require("children" not in layer or kind in (None, "finder"), at + ".children", "Only groups, repeats and focus marks can have children")
    require("source" not in layer or kind in (None, "finder", "image"), at + ".source", "This layer cannot reference a file")
    if kind == "text":
        require(len(layer.keys() & {"icon", "read", "text"}) == 1, at, "Choose one of text, icon or read")
    if kind == "image":
        require(("source" in layer) != ("preview" in layer), at, "Choose source or preview")
        require("tile" not in layer or "source" in layer, at + ".tile", "Only local images can tile")
        require(layer.get("preview") != "item" or item == "recipes", at + ".preview", "Item previews require recipe options")
    if kind is None or (kind == "finder" and layer.keys() & {"children", "source"}):
        require(("source" in layer) != ("children" in layer), at, "Choose source or children")
    gestures(layer, at)


def configuration_ready(layer):
    return "configurationTargets" not in layer and ("configurations" not in layer or "ready" in layer["configurations"])


def visible_at_rest(layer, *, container=False):
    """Count only controls visible at rest without scrolling, opening panels or requiring specific devices."""
    return (layer.get("initiallyVisible", True) and layer.get("opacity", 1) > 0 and "showWhen" not in layer and not layer.get("progress")
            and "stages" not in layer and configuration_ready(layer)
            and ("phases" not in layer or "idle" in layer["phases"])
            and layer.get("condition") in (None, "notRecording", "manualCollapsed", "released", "enabled")
            and (container or "repeat" not in layer) and layer.get("slide", {}).get("from", 0) == 0)


def has_marker(layer):
    """Match the marker to its button. Inspect labels, artwork and occlusion in the actual layout."""
    if layer.get("type") == "text":
        return "icon" in layer or bool(layer.get("text", "").strip())
    if layer.get("type") == "image":
        return "source" in layer or layer.get("preview") == "album"
    return layer.get("type") == "shape" and "mask" in layer and ("color" in layer or "stroke" in layer)


@dataclass
class Declarations:
    regions: set
    mode_limit: int = 0
    actions: set = field(default_factory=set)
    capture: set = field(default_factory=set)
    flags: set = field(default_factory=set)
    references: dict = field(default_factory=dict)
    inactive_focus_controls: set = field(default_factory=set)

    def record(self, layer, at, interactive, visible_action):
        for key in ("showWhen", "hideWhen"):
            if key in layer:
                self.references.setdefault(layer[key], f"{at}.{key}")
        if layer.get("preview") == "capture":
            self.capture.add("capturePreview")
        if layer.get("repeat") == "timers" or layer.get("action") == "timer":
            self.capture.add("timer")
        if any(layer.get(key) in ("flash", "torch") for key in ("action", "longPress", "doubleTap")):
            self.capture.add("light")
        if not interactive:
            if layer.keys() & {"action", "drag", "hold", "longPress", "doubleTap", "slide"}:
                self.inactive_focus_controls.add(layer["id"])
            return
        if layer.get("type") == "finder":
            self.actions.update(("finder", "focus"))
        if visible_action in VISIBLE_TAPS and has_marker(layer):
            self.actions.add(visible_action)
        if layer.get("action") in ("shutter", "photo"):
            self.capture.add(layer["action"])
        if layer.get("hold") == "record":
            self.capture.add("record")
        if layer.get("repeat") == "modes":
            self.mode_limit = max(self.mode_limit, layer.get("limit", 3))
        for key in ("action", "longPress", "doubleTap"):
            if layer.get(key) in ("shutter", "photo"):
                self.actions.add("shutter")
            if layer.get(key) == "toggle":
                self.flags.add(layer["flag"])


def collectible_image(group):
    child = group.get("children", {})
    if len(child.get("layers", [])) != 1:
        return False
    image = child["layers"][0]
    for layer in (group, image):
        if (layer.keys() & {"showWhen", "hideWhen", "condition", "onFinder", "mask", "every", "itemKey", "configurations", "configurationTargets"}
                or "stages" in layer and set(layer["stages"]) != {"preparing", "presenting", "holding", "dismissing"}
                or layer.get("opacity", 1) <= 0.01 or "finishing" not in layer.get("phases", ["finishing"])):
            return False
    x, y, w, h = image["frame"]
    x += image.get("travelX", 0)
    y += image.get("travelY", 0)
    return (image.get("preview") == "capture" and x < child["width"] and y < child["height"]
            and x + w > 0 and y + h > 0)


def inspect_component(component, at, root, chain, plans, depth=0, item=None, interactive=True,
                      parent_action=None, visible=True, moving=False, staged=False, collecting=False):
    require(depth < 8, at, "More than eight levels including the page")
    layers = component["layers"]
    finders = {layer["id"]: layer for layer in layers if layer.get("type") == "finder"}
    ids = set()
    for index, layer in enumerate(layers):
        here = f"{at}.layers[{index}]"
        require(layer["id"] not in ids, here + ".id", f"Duplicate sibling ID {layer['id']}")
        ids.add(layer["id"])
        layer_rules(layer, here, item)
        require(staged or not layer.keys() & {"stages", "stageProgress"}, here, "Missing display stages")
        require(collecting or layer.get("motion", {}).get("kind") != "curl", here, "Curl requires the captured image inside a collection group")
        require(not (staged and collecting and layer.get("progress")) or layer.get("stageProgress"),
                here, "Bind the collected image to stage progress")
        kind = layer.get("type")
        passive = kind not in ("finder", "quick") and not layer.keys() & {"action", "drag", "slide", "repeat"}
        if "dismissTarget" in layer:
            target = next((v for v in layers if v["id"] == layer["dismissTarget"]), None)
            require(depth == 0 and passive and not kind and layer.get("phases") == ["finishing"]
                    and not layer.keys() & {"travelX", "travelY"} and collectible_image(layer)
                    and sum("dismissTarget" in v for v in layers) == 1
                    and target and target.get("action") == "album"
                    and all({layer.get("region"), target.get("region")} - {None} <= p.regions for p in plans),
                    here + ".dismissTarget", "Use one top-level finishing group targeting an album button present in every layout")
        if moving:
            require(passive and not layer.keys() & {"longPress", "doubleTap"}, here, "Moving groups accept decorative layers only")
        if layer.get("condition") in ACTION_STATES:
            require(parent_action and passive, here + ".condition", "Action state requires a decorative child of an action or cycle template")
        action = parent_action if passive else layer.get("action")
        if layer.get("select") == "cycle":
            action = "cycle"
        shown = visible and visible_at_rest(layer)
        regions = {layer.get("region")} - {None}
        if "onFinder" in layer:
            require(layer["onFinder"] in finders, here + ".onFinder", "Missing sibling viewfinder")
            anchor = finders[layer["onFinder"]]
            shown = shown and visible_at_rest(anchor)
            if "region" in anchor:
                regions.add(anchor["region"])
        if "region" in layer:
            require(depth == 0 and any(layer["region"] in plan.regions for plan in plans),
                    here + ".region", f"Unknown page region {layer['region']}")
        active = [plan for plan in plans if regions <= plan.regions]
        for plan in active:
            plan.record(layer, here, interactive, action if shown else None)
        if "mask" in layer:
            resource(root, layer["mask"], here + ".mask")
        if "mask" in layer.get("albumFrame", {}):
            resource(root, layer["albumFrame"]["mask"], here + ".albumFrame.mask")
        if "rotor" in layer.get("arc", {}):
            resource(root, layer["arc"]["rotor"], here + ".arc.rotor")
        child, child_at, ancestry = layer.get("children"), here + ".children", chain
        if "source" in layer:
            path = resource(root, layer["source"], here + ".source")
            if kind != "image":
                require(path not in chain, here + ".source", f"Circular reference to {layer['source']}")
                child, child_at, ancestry = read(path, "component"), f"{path}  $", chain + (path,)
        repetition(layer, child, here)
        if child is not None:
            can_interact = interactive and kind != "finder"
            inspect_component(child, child_at, root, ancestry, active, depth + 1, layer.get("repeat", item),
                              interactive=can_interact, parent_action=action if can_interact else None, visible=shown,
                              moving=moving or bool(layer.keys() & {"travelX", "travelY", "dismissTarget"}),
                              staged=staged, collecting="dismissTarget" in layer)
        if "footer" in layer:
            inspect_component(layer["footer"], here + ".footer", root, chain, active, depth + 1,
                              interactive=interactive, visible=False, staged=staged)


def validate_sound(path, event, at):
    kib, seconds = (256, 2.5) if event in ("shutterConfirmed", "presenting") else (128, 0.5)
    require(path.suffix.lower() == ".wav" and path.stat().st_size <= kib * 1024,
            at, f"Expected a WAV file up to {kib} KiB")
    try:
        with wave.open(str(path), "rb") as audio:
            channels, width, rate, frames, codec, _ = audio.getparams()
            require(codec == "NONE" and channels in (1, 2) and 8000 <= rate <= 48000,
                    at, "Expected mono or stereo linear PCM WAV at 8–48 kHz")
            require(0 < frames <= rate * seconds, at, f"Sound duration must be positive and at most {seconds} seconds")
            require(len(audio.readframes(frames)) == frames * channels * width, at, "Truncated WAV data")
    except (wave.Error, EOFError) as error:
        raise ValueError(f"{at} cannot read linear PCM WAV") from error


def validate(file, strict, ids, *, converted=None):
    root = file.parent
    body = read(file, "body") if converted is None else converted
    if converted is not None:
        fields(body, SCHEMA, "$", converted=True)
    where = f"{file}  $"
    require(body["id"] not in ids, where + ".id", f"Duplicate body ID also used by {ids.get(body['id'])}")
    ids[body["id"]] = file
    require(("stages" in body) == any("dismissTarget" in layer for layer in body["page"]["layers"]),
            where + ".stages", "Declare display stages and collection group together")
    if "sounds" in body:
        require(body["sounds"], where + ".sounds", "Declare at least one sound")
        for event, sound in body["sounds"].items():
            at = where + ".sounds." + event
            validate_sound(resource(root, sound, at), event, f"{at}  {sound}")
    plans = {mode: Declarations(regions) for mode, regions in layout(root, body, where).items()}
    inspect_component(body["page"], where + ".page", root, (file,), plans.values(), staged="stages" in body)
    for mode, plan in plans.items():
        for flag, at in plan.references.items():
            require(flag in plan.flags, at, f"{mode} layout needs a toggle for {flag}")
        missing = [name for key, name in ENTRIES.items() if key not in plan.actions]
        if missing:
            reason = f"{mode} layout is missing {', '.join(missing)}"
            if VISIBLE_TAPS - plan.actions:
                reason += ". Album and settings each require a single-tap button visible at rest with a marker on the action layer or its child"
            require(not strict, where + ".page", reason)
            print(f"Partial example {file.name}  {reason}", file=sys.stderr)
    return plans

def camera_controls(camera, plans, at):
    """Check declared controls per layout. Verify visibility, availability and mode changes interactively."""
    for layout_name, plan in plans.items():
        controls = plan.capture
        require("capturePreview" not in controls or "photoCycleMs" in camera,
                at + ".photoCycleMs", f"{layout_name} needs a photo interval when showing the captured image")
        require(camera.get("allowsLight", True) or "light" not in controls,
                at + ".allowsLight", f"{layout_name} still includes light controls")
        require(camera.get("allowsTimer", True) or "timer" not in controls,
                at + ".allowsTimer", f"{layout_name} still includes a timer")
        modes = camera["captureModes"]
        reachable = set()
        if "shutter" in controls:
            displayed = [mode for mode in ("motionPhoto", "photo", "video") if mode in modes]
            reachable.update(displayed[:plan.mode_limit] if plan.mode_limit else modes[:1])
        if "photo" in controls:
            reachable.add("photo")
        if "record" in controls:
            reachable.add("video")
        missing = [mode for mode in modes if mode not in reachable]
        require(not missing, at + ".captureModes", f"{layout_name} lacks capture or mode controls {missing}")


def lens_policy(camera, at):
    policy = camera.get("lensPolicy", "physical")
    require(policy in ("physical", "automatic"), at + ".lensPolicy", "Choose physical or automatic lens selection")
    return policy

def capture_options(camera, at):
    if "captureModes" in camera:
        modes = camera["captureModes"]
        require(isinstance(modes, list) and modes and all(m in ("photo", "motionPhoto", "video") for m in modes)
                and len(set(modes)) == len(modes), at + ".captureModes", "Specify a nonempty list of distinct capture modes")
    if "fixedFraming" in camera:
        require(camera["fixedFraming"] in ("4:3", "1:1", "16:9"), at + ".fixedFraming", "Unsupported fixed aspect ratio")
    for option in ("allowsTimer", "allowsLight"):
        if option in camera:
            require(type(camera[option]) is bool, at + "." + option, "Expected a Boolean")
    if "photoCycleMs" in camera:
        ms = camera["photoCycleMs"]
        require("photo" in camera.get("captureModes", ["photo"]) and type(ms) is int and 1 <= ms <= 2500,
                at + ".photoCycleMs", "Enable photos and set an integer interval of 1 to 2500 ms")
