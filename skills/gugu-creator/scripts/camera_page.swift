// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
import Foundation

final class G4CLevelOneSchema {
    typealias Object = [String: Any]
    private let root: Object
    private let definitions: [String: Object]
    private var patterns: [String: NSRegularExpression] = [:]

    init(url: URL) throws {
        guard let root = try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? Object,
              let definitions = root["$defs"] as? [String: Object] else {
            throw CocoaError(.fileReadCorruptFile)
        }
        self.root = root
        self.definitions = definitions
    }

    func manifest(_ object: Object) throws {
        try check(object, root, "manifest.json", 0)
    }

    func document(_ object: Object, named name: String, path: String) throws {
        guard let rule = definitions[name] else { throw invalid(name) }
        try check(object, rule, path, 0)
    }

    private func invalid(_ path: String) -> NSError {
        NSError(domain: "G4C", code: 1, userInfo: [NSLocalizedDescriptionKey: "Invalid Level 1 camera declaration at " + path])
    }

    private func resolve(_ rule: Object) throws -> Object {
        guard let ref = rule["$ref"] as? String else { return rule }
        guard ref.hasPrefix("#/$defs/"), let target = definitions[String(ref.dropFirst(8))] else {
            throw invalid(ref)
        }
        return target
    }

    private func check(_ value: Any, _ input: Object, _ path: String, _ depth: Int) throws {
        guard depth < 80, !(value is NSNull) else { throw invalid(path) }
        let rule = try resolve(input)
        func matches(_ candidate: Object) -> Bool {
            (try? check(value, candidate, path, depth + 1)) != nil
        }
        if let choices = rule["enum"] as? [String] {
            guard let string = value as? String, choices.contains(string) else { throw invalid(path) }
        }
        if let flag = rule["const"] as? Bool {
            guard let n = value as? NSNumber, CFGetTypeID(n) == CFBooleanGetTypeID(),
                  n.boolValue == flag else { throw invalid(path) }
        }
        switch rule["type"] as? String {
        case "string":
            guard let string = value as? String, string.unicodeScalars.count >= (rule["minLength"] as? Int ?? 0)
            else { throw invalid(path) }
            if let pattern = rule["pattern"] as? String {
                let regex: NSRegularExpression
                if let cached = patterns[pattern] { regex = cached }
                else {
                    regex = try NSRegularExpression(pattern: pattern)
                    patterns[pattern] = regex
                }
                let range = NSRange(string.startIndex..., in: string)
                guard let match = regex.firstMatch(in: string, range: range),
                      !pattern.hasSuffix("$") || match.range == range else { throw invalid(path) }
            }
        case "integer", "number":
            guard let n = value as? NSNumber, CFGetTypeID(n) != CFBooleanGetTypeID(), n.doubleValue.isFinite,
                  n.doubleValue >= (rule["minimum"] as? Double ?? -.infinity),
                  n.doubleValue <= (rule["maximum"] as? Double ?? .infinity),
                  n.doubleValue > (rule["exclusiveMinimum"] as? Double ?? -.infinity),
                  n.doubleValue < (rule["exclusiveMaximum"] as? Double ?? .infinity) else { throw invalid(path) }
            if rule["type"] as? String == "integer",
               ["f", "d"].contains(String(cString: n.objCType)) || Int(exactly: n) == nil { throw invalid(path) }
        case "boolean":
            guard let n = value as? NSNumber, CFGetTypeID(n) == CFBooleanGetTypeID() else { throw invalid(path) }
        case "object":
            guard value is Object else { throw invalid(path) }
        case "array":
            guard value is [Any] else { throw invalid(path) }
        case nil: break
        default: throw invalid(path)
        }
        if let object = value as? Object {
            guard object.count >= (rule["minProperties"] as? Int ?? 0),
                  object.count <= (rule["maxProperties"] as? Int ?? .max) else { throw invalid(path) }
            for key in rule["required"] as? [String] ?? [] where object[key] == nil { throw invalid(path + "." + key) }
            for (key, needs) in rule["dependentRequired"] as? [String: [String]] ?? [:] where object[key] != nil {
                for field in needs where object[field] == nil { throw invalid(path + "." + field) }
            }
            if let keyRule = rule["propertyNames"] as? Object {
                for key in object.keys { try check(key, keyRule, path + "." + key, depth + 1) }
            }
            if rule["properties"] != nil || rule["additionalProperties"] != nil {
                let fields = rule["properties"] as? [String: Object] ?? [:]
                let extra = rule["additionalProperties"]
                for key in object.keys.sorted() {
                    if let child = fields[key] ?? (extra as? Object), let item = object[key] {
                        try check(item, child, path + "." + key, depth + 1)
                    } else if extra as? Bool == false { throw invalid(path + "." + key) }
                }
            }
        }
        if let items = value as? [Any] {
            guard items.count >= (rule["minItems"] as? Int ?? 0),
                  items.count <= (rule["maxItems"] as? Int ?? .max) else { throw invalid(path) }
            if rule["uniqueItems"] as? Bool == true {
                guard let strings = items as? [String], Set(strings).count == strings.count else { throw invalid(path) }
            }
            let prefix = rule["prefixItems"] as? [Object] ?? []
            for (i, item) in items.enumerated() {
                if let child = i < prefix.count ? prefix[i] : rule["items"] as? Object {
                    try check(item, child, path + "[\(i)]", depth + 1)
                }
            }
            if let includes = rule["contains"] as? Object,
               !items.contains(where: { (try? check($0, includes, path, depth + 1)) != nil }) { throw invalid(path) }
        }
        if let alternatives = rule["oneOf"] as? [Object] {
            let object = value as? Object
            let candidates = try alternatives.map(resolve).filter { candidate in
                if candidate["type"] as? String == "object", object == nil { return false }
                if candidate["type"] as? String == "string", !(value is String) { return false }
                let fields = candidate["properties"] as? [String: Object]
                for key in ["type", "kind"] {
                    if let allowed = fields?[key]?["enum"] as? [String],
                       let actual = object?[key] as? String, !allowed.contains(actual) { return false }
                }
                return true
            }
            if candidates.count == 1, let only = candidates.first {
                try check(value, only, path, depth + 1)
            } else if candidates.filter(matches).count != 1 { throw invalid(path) }
        }
        if let choices = rule["anyOf"] as? [Object], !choices.contains(where: matches) { throw invalid(path) }
        for child in rule["allOf"] as? [Object] ?? [] { try check(value, child, path, depth + 1) }
        if let forbidden = rule["not"] as? Object, matches(forbidden) { throw invalid(path) }
        if let condition = rule["if"] as? Object,
           let branch = rule[matches(condition) ? "then" : "else"] as? Object {
            try check(value, branch, path, depth + 1)
        }
    }
}

import Foundation

final class G4CPageConverter {
    typealias Object = [String: Any]
    private let schema: G4CLevelOneSchema
    private let defaults: [String: String]
    private let translations: [String: String]
    private let textTracks: [String: [String: String]]
    private let load: (String) throws -> Object
    private var remaining = 512
    private var usesStages = false
    private var states: [String: [String]] = [:]
    private var fonts = Set<String>()
    private var needsHorizon = false
    private var buttonScope = false
    private var itemScope: String?
    private(set) var components = Set<String>()

    init(schema: G4CLevelOneSchema, defaults: [String: String], translations: [String: String],
         textTracks: [String: [String: String]] = [:], load: @escaping (String) throws -> Object) {
        self.schema = schema
        self.defaults = defaults
        self.translations = translations
        self.textTracks = textTracks
        self.load = load
    }

    private func invalid(_ path: String) -> NSError {
        NSError(domain: "G4C", code: 1, userInfo: [NSLocalizedDescriptionKey: "Invalid or unsupported camera package at " + path])
    }

    func text(_ key: String) throws -> String {
        guard !key.isEmpty, let value = defaults[key],
              !value.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { throw invalid(key) }
        return translations[key] ?? value
    }

    func definition(_ body: Object, id: String, name: String) throws -> Object {
        usesStages = body["stages"] != nil
        var result = body
        guard let page = body["page"] as? String else { throw invalid("body.page") }
        result["id"] = id
        result["name"] = name
        if let key = body["gestureGuide"] {
            guard let key = key as? String, let original = defaults[key],
                  original.trimmingCharacters(in: .whitespacesAndNewlines).unicodeScalars.count <= 300 else {
                throw invalid("body.gestureGuide")
            }
            result["gestureGuide"] = try text(key)
        }
        let layout = try (body["layout"] as? String).map(load)
        if let layout {
            try schema.document(layout, named: "layout", path: body["layout"] as? String ?? "layout")
        }
        states = (body["states"] as? [String: Object] ?? [:]).compactMapValues { $0["values"] as? [String] }
        fonts = Set((body["fonts"] as? [String: String] ?? [:]).keys)
        let root = try component(page, depth: 1)
        if needsHorizon { result["needsHorizon"] = true }
        if !states.isEmpty {
            try checkStates(root, layout: layout)
        }
        if usesStages {
            guard let layers = root["layers"] as? [Object],
                  layers.filter({ $0["dismissTarget"] != nil }).count == 1 else { throw invalid("body.stages") }
        }
        result["page"] = root
        return result
    }

    private func motion(_ raw: Any, kind: String, depth: Int, layer: inout Object, path: String) throws {
        guard let motion = raw as? Object, let effect = motion["kind"] as? String else { throw invalid(path) }
        switch effect {
        case "rotate":
            guard kind == "repeat", layer["select"] as? String == "release",
                  (layer["arc"] as? Object)?["rotor"] is String else { throw invalid(path) }
        case "pulse":
            break
        case "slide":
            guard layer["condition"] as? String == "liveMode",
                  layer["travelX"] != nil || layer["travelY"] != nil else { throw invalid(path) }
        case "curl":
            guard kind == "image", layer["preview"] as? String == "capture",
                  layer["stageProgress"] as? Bool == true, (layer["travelY"] as? NSNumber)?.doubleValue ?? 0 > 0
            else { throw invalid(path) }
        case "moveTo":
            guard usesStages, kind == "group", depth == 1, layer["dismissTarget"] == nil,
                  let target = motion["target"] as? String, !target.isEmpty else { throw invalid(path) }
            layer["dismissTarget"] = target
            layer["motion"] = nil
        default: throw invalid(path)
        }
    }

    private func component(_ source: Any?, depth: Int, collecting: Bool = false) throws -> Object {
        guard depth <= 8 else { throw invalid("body.page.depth") }
        var value = source as? Object
        if let path = source as? String {
            guard path.hasPrefix("body/"), path.hasSuffix(".json") else {
                throw invalid(path)
            }
            let document = try load(path)
            if components.insert(path).inserted {
                try schema.document(document, named: depth == 1 ? "page" : "component", path: path)
            }
            value = document
        }
        guard var value, let layers = value["layers"] as? [Object], layers.count <= remaining else {
            throw invalid("body.layers")
        }
        remaining -= layers.count
        value["layers"] = try layers.map { input in
            let value = try layer(input, depth: depth)
            if (value["motion"] as? Object)?["kind"] as? String == "curl", !collecting {
                throw invalid((value["id"] as? String ?? "layer") + ".motion.curl")
            }
            if collecting && usesStages && value["progress"] != nil && value["stageProgress"] == nil {
                throw invalid("body.stages.progress")
            }
            return value
        }
        return value
    }

    private func layer(_ input: Object, depth: Int) throws -> Object {
        guard let kind = input["type"] as? String, let id = input["id"] as? String else {
            throw invalid("layer.id / type")
        }
        if depth != 1, input["region"] != nil || input["onFinder"] != nil || input["inset"] != nil {
            throw invalid(id)
        }
        let parentButton = buttonScope
        let parentItem = itemScope
        defer { buttonScope = parentButton; itemScope = parentItem }
        let gestures = input["interaction"] as? Object
        let passive = gestures == nil && input["slide"] == nil && ["shape","image","text","group"].contains(kind)
        buttonScope = gestures?["tap"] != nil || (passive && parentButton) || input["select"] as? String == "cycle"
        if kind == "repeat" { itemScope = input["source"] as? String }
        if kind == "scale" { itemScope = "steps" }
        var result = input
        if let slide = input["slide"] as? Object, let key = slide["state"] as? String {
            guard states[key]?.count == 2 else { throw invalid(id + ".slide.state") }
        }
        if let font = input["font"] as? String, !fonts.contains(font),
           !["system","mono","bold","rounded","logo"].contains(font) { throw invalid(id + ".font") }
        if input["tint"] != nil && input["source"] == nil { throw invalid(id + ".tint") }
        switch kind {
        case "group":
            result["type"] = nil
            result["component"] = nil
            let collecting = (input["motion"] as? Object)?["kind"] as? String == "moveTo"
            result["children"] = try component(input["children"] ?? input["component"], depth: depth + 1,
                                               collecting: collecting)
        case "shape":
            result["color"] = result.removeValue(forKey: "fill")
        case "image":
            result["tile"] = result.removeValue(forKey: "tileWidth")
            result["contentMode"] = nil
        case "text":
            if let key = result.removeValue(forKey: "localizedText") {
                guard let key = key as? String else { throw invalid(id + ".localizedText") }
                let fallback = try text(key)
                result["text"] = fallback
                if !textTracks.isEmpty {
                    result["textTranslations"] = textTracks.mapValues { track in
                        guard let value = track[key], !value.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                        else { return fallback }
                        return value
                    }
                }
            }
            if input["font"] as? String == "system" { result["font"] = nil }
            if let raw = result.removeValue(forKey: "readIcon") {
                guard let symbol = raw as? String, ["flash", "itemSymbol"].contains(symbol) else {
                    throw invalid(id + ".readIcon")
                }
                result["read"] = symbol
            }
        case "finder":
            if let marker = result.removeValue(forKey: "focusMarker") {
                result["children"] = try component(marker, depth: depth + 1)
            }
        case "quick": break
        case "repeat", "scale":
            result["type"] = nil
            result["children"] = try component(input["item"], depth: depth + 1)
            if kind == "repeat" {
                guard let select = input["select"] as? String, ["tap","release","cycle","snap"].contains(select),
                      let source = result.removeValue(forKey: "source") as? String,
                      ["lenses","rearLenses","physicalLenses","modes","timers","aspects"].contains(source) else {
                    throw invalid(id)
                }
                result["repeat"] = source
                if let raw = result.removeValue(forKey: select) {
                    guard var options = raw as? Object else { throw invalid(id) }
                    if let footer = options["footer"] { options["footer"] = try component(footer, depth: depth + 1) }
                    if let action = options.removeValue(forKey: "centerAction") {
                        let target = try translate(action)
                        guard target == "photo" || target == "shutter" else { throw invalid(id) }
                        result["action"] = target
                    }
                    result.merge(options) { _, new in new }
                }
            } else {
                result["repeat"] = "steps"
                result["bind"] = result.removeValue(forKey: "param")
                guard (input["linear"] == nil) != (input["radial"] == nil),
                      let options = (result.removeValue(forKey: "linear") ?? result.removeValue(forKey: "radial")) as? Object
                else { throw invalid(id) }
                result.merge(options) { _, new in new }
            }
            result["item"] = nil
        default: throw invalid(id + ".type")
        }
        if let raw = result.removeValue(forKey: "when") {
            var budget = 8
            let rule = try expression(raw, path: id + ".when", budget: &budget,
                                      control: parentButton && passive, item: parentItem)
            var flat = result
            if (try? predicate(raw, layer: &flat, path: id + ".when")) != nil {
                result = flat
            } else {
                result["expression"] = rule
                result["initiallyVisible"] = resting(rule) == true
            }
        }
        if let raw = result.removeValue(forKey: "bindings") {
            try mappings(raw, layer: &result, path: id + ".bindings", control: parentButton && passive)
        }
        if let raw = input["motion"] {
            try motion(raw, kind: kind, depth: depth, layer: &result, path: id + ".motion")
        }
        if let raw = result.removeValue(forKey: "interaction") {
            guard let gestures = raw as? Object, !gestures.isEmpty else { throw invalid(id) }
            for (key, action) in gestures {
                if key == "holdMs" || key == "hold" {
                    result[key] = action
                } else if key == "drag" {
                    guard let drag = action as? Object else { throw invalid(id + ".drag") }
                    result["dragThreshold"] = drag["threshold"]
                    guard result["bind"] == nil || result["bind"] as? String == drag["param"] as? String else {
                        throw invalid(id + ".drag.param")
                    }
                    result["dragTravel"] = drag["dragTravel"]
                    result["drag"] = drag["axis"]
                    result["bind"] = drag["param"]
                    result["step"] = drag["step"]
                    result["reversed"] = drag["reversed"]
                    result["tickLimit"] = drag["tickLimit"]
                } else {
                    let target: String
                    if let change = action as? [String: String], change["kind"] == "state" {
                        guard let name = change["state"], let values = states[name],
                              change["value"].map({ values.contains($0) && (change["op"] != "toggle" || $0 != values.first) })
                                ?? (change["op"] == "cycle" || values.count == 2) else { throw invalid(id + "." + key + ".state") }
                        target = ["tap": "stateTap", "longPress": "stateHold"][key] ?? "stateDouble"
                        result[target] = change
                    } else if let op = action as? [String: String], op["kind"] == "param", op.count == 3,
                       let param = op["param"], let operation = op["op"], ["increment", "decrement", "reset"].contains(operation) {
                        guard result["bind"] == nil || result["bind"] as? String == param else {
                            throw invalid(id + ".param")
                        }
                        result["bind"] = param
                        target = operation
                    } else {
                        target = try translate(action)
                    }
                    result[key == "tap" ? "action" : key] = target
                }
            }
        }
        return result
    }

    private func checkStates(_ root: Object, layout: Object?) throws {
        let regions = try (layout ?? [:]).values.map { raw -> Set<String> in
            guard let plan = raw as? Object, let rows = plan["rows"] as? [Object] else {
                throw invalid("body.layout.rows")
            }
            let bands = rows + ["rail", "pane"].compactMap { plan[$0] as? Object }
            return Set(bands.flatMap { [$0["id"] as? String ?? ""] + ($0["includes"] as? [String] ?? []) })
        }
        var used = Set<String>()
        for names in regions.isEmpty ? [Set<String>()] : regions {
            var reads = Set<String>(), writes = Set<String>()
            func scan(_ value: Any) {
                if let items = value as? [Object] { for item in items { scan(item) } }
                guard let object = value as? Object else { return }
                if let region = object["region"] as? String, !names.isEmpty && !names.contains(region) { return }
                if let id = object["state"] as? String {
                    if object["op"] != nil || object["axis"] != nil { writes.insert(id) }
                    else { reads.insert(id) }
                }
                for child in object.values { scan(child) }
            }
            scan(root)
            guard reads.isSubset(of: writes) else { throw invalid("body.states." + reads.subtracting(writes).sorted()[0]) }
            used.formUnion(writes)
        }
        if let unused = Set(states.keys).subtracting(used).sorted().first { throw invalid("body.states." + unused) }
    }

    private func resting(_ rule: Object) -> Bool? {
        if let key = rule["state"] as? String, let first = states[key]?.first {
            return (rule["values"] as? [String])?.contains(first)
        }
        if let phases = rule["phases"] as? [String] { return phases.contains("idle") }
        if let states = rule["configurations"] as? [String] { return states.contains("ready") }
        if rule["configurationTargets"] != nil { return false }
        if let child = (rule["not"] as? [Object])?.first { return resting(child).map { !$0 } }
        for op in ["all","any"] {
            if let terms = rule[op] as? [Object] {
                let values = terms.map(resting)
                let decisive = op == "any"
                if values.contains(decisive) { return decisive }
                return values.contains(nil) ? nil : !decisive
            }
        }
        if let condition = rule["condition"] as? String, ["recording","manualExpanded"].contains(condition) { return false }
        return nil
    }

    private func expression(_ raw: Any, path: String, budget: inout Int, control: Bool, item: String?) throws -> Object {
        guard let atom = raw as? Object else { throw invalid(path) }
        for op in ["all", "any", "not"] where atom[op] != nil {
            let parts = (atom[op] as? [Object]) ?? [atom[op] as? Object ?? [:]]
            return [op: try parts.enumerated().map { index, child in
                try expression(child, path: path + ".\(op)[\(index)]", budget: &budget, control: control, item: item)
            }]
        }
        budget -= 1
        guard budget >= 0, atom["control"] == nil || control, atom["tickEvery"] == nil || item == "steps",
              atom["item"] == nil || item != nil, atom["itemKey"] == nil || item == "steps" || item == "modes",
              atom["stage"] == nil || usesStages else { throw invalid(path) }
        if let key = atom["itemKey"] as? String {
            let keys = item == "steps" ? ["negative", "zero", "positive", "higher", "lower"] : ["photo", "video", "live"]
            guard keys.contains(key) else { throw invalid(path + ".itemKey") }
        }
        if let key = atom["state"] as? String {
            let values = atom["in"] as? [String] ?? [atom["is"] as? String ?? ""]
            guard let allowed = states[key], Set(values).isSubset(of: allowed) else { throw invalid(path + ".state") }
            return ["state": key, "values": values]
        }
        if let flag = atom["host"] as? String, ["manualExposure","hasProgress","horizonAvailable"].contains(flag) {
            if flag == "horizonAvailable" { needsHorizon = true }
            return ["condition": flag]
        }
        var result: Object = [:]
        try predicate(atom, layer: &result, path: path)
        return result
    }

    private func mappings(_ raw: Any, layer: inout Object, path: String, control: Bool) throws {
        guard let items = raw as? [Object] else { throw invalid(path) }
        var seen = Set<String>()
        for (index, binding) in items.enumerated() {
            guard let source = binding["source"] as? [String: String], let property = binding["property"] as? String,
                  seen.insert(property).inserted, source["control"] == nil || control,
                  source["stage"] == nil || usesStages,
                  let from = binding["from"] as? [Double], from.count == 2, from[0] != from[1],
                  let to = binding["to"] as? [Double], to.count == 2,
                  !property.hasPrefix("scale") || to.allSatisfy({ $0 >= 0 }),
                  !["opacity","trim"].contains(property) || to.allSatisfy({ (0...1).contains($0) }),
                  property != "trim" || (layer["shape"] as? String == "circle" && layer["stroke"] != nil)
            else { throw invalid(path + "[\(index)]") }
            if source["sensor"] != nil { needsHorizon = true }
        }
        let motion = (layer["motion"] as? Object)?["kind"] as? String
        if motion == "slide" || motion == "curl" {
            guard items.first?["clamp"] as? Bool != false else { throw invalid(path) }
            try progress(raw, layer: &layer, path: path)
            return
        }
        let phases = layer["phases"] as? [String] ?? []
        var fast = layer
        if seen == ["trim"], !phases.isEmpty, Set(phases).isSubset(of: ["countdown", "recording"]),
           items.first?["clamp"] as? Bool != false,
           (try? progress(raw, layer: &fast, path: path)) != nil {
            layer = fast
            return
        }
        layer["mappings"] = items
    }

    private func predicate(_ raw: Any, layer: inout Object, path: String, depth: Int = 1) throws {
        guard depth <= 3, let object = raw as? Object else { throw invalid(path) }
        if let items = object["all"] as? [Object], object.count == 1, (2...8).contains(items.count) {
            for (index, item) in items.enumerated() {
                try predicate(item, layer: &layer, path: path + ".all[\(index)]", depth: depth + 1)
            }
            return
        }
        if object.count == 1, object["host"] as? String == "configuring", layer["configurations"] == nil {
            layer["configurations"] = ["configuring"]
            return
        }
        for (key, target, values) in [
            ("configurationTarget", "configurationTargets", ["lens", "mode", "recipe"]),
            ("configuration", "configurations", ["ready", "configuring", "restoring", "failed"]),
            ("stage", "stages", ["preparing", "presenting", "holding", "dismissing"]),
            ("phase", "phases", ["idle", "waiting", "countdown", "capturing", "recording",
                                 "betweenSegments", "finishing", "failed"])
        ] where object[key] != nil {
            guard object.count == 1, layer[target] == nil, key != "stage" || usesStages,
                  let list = object[key] as? [String], !list.isEmpty, Set(list).count == list.count,
                  Set(list).isSubset(of: values) else { throw invalid(path + "." + key) }
            layer[target] = list
            return
        }
        for (source, target) in [("itemKey", "itemKey"), ("tickEvery", "every")] {
            if let value = object[source], object.count == 1, layer[target] == nil, !(value is NSNull) {
                layer[target] = value
                return
            }
        }
        guard layer["condition"] == nil else { throw invalid(path) }
        let negated = object["not"] != nil
        let atom = (object["not"] as? Object) ?? object
        guard !negated || (object.count == 1 && depth < 3 && object["not"] is Object) else { throw invalid(path) }
        let value: String
        if let param = atom["param"] as? String, let state = atom["is"] as? String,
           atom.count == 2, ["supported","adjustable","unavailable","adjusting"].contains(state),
           layer["bind"] == nil || layer["bind"] as? String == param {
            layer["bind"] = param
            value = state
        } else if let flag = atom["host"] as? String, atom.count == 1,
                  ["motionPhoto","recording","preparingRecording","focusLocked","canFlip","frontFacing","timerSet","manualPanelExpanded",
                   "shutterPulse","stoppable","canCancel","canFinish"].contains(flag) {
            value = ["motionPhoto":"liveMode", "manualPanelExpanded":"manualExpanded"][flag] ?? flag
        } else if let item = atom["item"] as? String, atom.count == 1,
                  ["selected","pending","highlighted","hasSymbol","optical"].contains(item) {
            value = item
        } else if let control = atom["control"] as? String, atom.count == 1, ["pressed","enabled"].contains(control) {
            value = control
        } else { throw invalid(path) }
        if negated {
            let inverse = ["pressed":"released", "enabled":"disabled", "hasSymbol":"noSymbol", "selected":"unselected",
                           "highlighted":"unhighlighted", "supported":"unsupported", "recording":"notRecording",
                           "manualExpanded":"manualCollapsed"]
            guard let opposite = inverse[value] else { throw invalid(path) }
            layer["condition"] = opposite
        } else {
            layer["condition"] = value
        }
    }

    private func progress(_ raw: Any, layer: inout Object, path: String) throws {
        guard let items = raw as? [Object], items.count == 1, let binding = items.first,
              let source = binding["source"] as? [String: String],
              source == ["capture": "progress"] || (usesStages && source == ["stage": "progress"]),
              let property = binding["property"] as? String,
              let from = binding["from"] as? [NSNumber], let to = binding["to"] as? [NSNumber],
              from.count == 2, to.count == 2,
              (from + to).allSatisfy({ CFGetTypeID($0) != CFBooleanGetTypeID() }),
              from[0] == 0, to[0] == 0, from[1].doubleValue > 0, from[1].doubleValue <= 1
        else { throw invalid(path) }
        if source["stage"] != nil {
            guard layer["condition"] as? String != "liveMode" else { throw invalid(path) }
            layer["stageProgress"] = true
        }
        switch property {
        case "trim":
            guard layer["shape"] as? String == "circle", layer["stroke"] != nil,
                  from[1] == 1, to[1] == 1 else { throw invalid(path) }
            layer["progress"] = true
        case "offsetX", "offsetY":
            layer[property == "offsetX" ? "travelX" : "travelY"] = to[1]
            if from[1] != 1 { layer["travelEnd"] = from[1] }
            if (layer["motion"] as? Object)?["kind"] as? String != "slide" { layer["progress"] = true }
        default: throw invalid(path + ".property")
        }
    }

    private func translate(_ raw: Any) throws -> String {
        guard let action = raw as? [String: String], let kind = action["kind"] else {
            throw invalid("interaction")
        }
        if action.count == 1, ["shutter","photo","cancelCapture","finishSegments"].contains(kind) { return kind }
        if action.count == 2, let target = action["target"],
           (kind == "menu" && ["timer","aspect"].contains(target)) ||
            (kind == "open" && ["settings","album","lenses"].contains(target)) { return target }
        if action.count == 2, kind == "camera", let op = action["op"],
           ["flash","torch","flip","toggleManual"].contains(op) { return op }
        throw invalid("interaction." + kind)
    }
}

import Foundation
import CoreGraphics
import ImageIO

@main
struct CheckCameraPage {
    static func main() {
        do {
            typealias Object = G4CPageConverter.Object
            let bytes = FileHandle.standardInput.readDataToEndOfFile()
            if CommandLine.arguments.count == 4, CommandLine.arguments[1] == "--image" {
                let coverWidth = Int(CommandLine.arguments[3])
                guard let coverWidth, let source = CGImageSourceCreateWithData(bytes as CFData, nil),
                      CGImageSourceGetCount(source) == 1,
                      CGImageSourceGetType(source) as String? == CommandLine.arguments[2],
                      let info = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
                      let width = info[kCGImagePropertyPixelWidth] as? Int,
                      let height = info[kCGImagePropertyPixelHeight] as? Int,
                      (1...2048).contains(width), (1...2048).contains(height),
                      coverWidth == 0 || (width == coverWidth && height == coverWidth * 3 / 4 &&
                          (info[kCGImagePropertyOrientation] as? Int ?? 1) == 1),
                      let image = CGImageSourceCreateImageAtIndex(source, 0, [kCGImageSourceShouldCacheImmediately: true] as CFDictionary),
                      image.width == width, image.height == height,
                      CGImageSourceGetStatusAtIndex(source, 0) == .statusComplete
                else { throw CocoaError(.fileReadCorruptFile) }
                return
            }
            guard CommandLine.arguments.count == 2,
                  let input = try JSONSerialization.jsonObject(with: bytes) as? Object,
                  let defaults = input["strings"] as? [String: String],
                  let manifest = input["manifest"] as? Object,
                  let body = manifest["body"] as? Object,
                  let pages = input["pages"] as? [String: Object] else { throw CocoaError(.fileReadCorruptFile) }
            if let fonts = body["fonts"] as? [String: String] {
                let data = input["fontData"] as? [String: String] ?? [:]
                for (name, path) in fonts {
                    guard let encoded = data[path], let bytes = Data(base64Encoded: encoded), bytes.count <= 8 << 20,
                          let provider = CGDataProvider(data: bytes as CFData), CGFont(provider) != nil else {
                        throw NSError(domain: "G4C", code: 1, userInfo: [NSLocalizedDescriptionKey: "body.fonts." + name])
                    }
                }
            }
            let schema = try G4CLevelOneSchema(url: URL(fileURLWithPath: CommandLine.arguments[1]))
            try schema.manifest(manifest)
            let converter = G4CPageConverter(schema: schema, defaults: defaults, translations: defaults) { path in
                guard let page = pages[path] else { throw CocoaError(.fileNoSuchFile) }
                return page
            }
            let definition = try converter.definition(body, id: "camera", name: "camera")
            let output: Object = ["definition": definition, "components": Array(converter.components)]
            FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: output))
        } catch {
            FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
            exit(1)
        }
    }
}
