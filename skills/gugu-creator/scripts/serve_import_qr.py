#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""Serve one .g4n, .g4r, .g4o, or .g4c over the LAN and generate a GUGU import QR code.

Use --qr to import in GUGU and --download-qr for an optional direct file download.
Serve only the selected file copied into a temporary directory. Press Ctrl+C to stop.
Use qrencode or, on macOS, Swift with Core Image. The GUGU import URL carries the manifest.json SHA-256.
The download QR code can be scanned with the system camera. Put the phone and computer on the same LAN.

Run from the skill directory on a trusted network. Stop the server after importing.
  python3 scripts/serve_import_qr.py look.g4r --qr import.png --port 0 --open
"""
import argparse
import hashlib
import http.server
import ipaddress
import math
from pathlib import Path
import secrets
import shutil
import socket
import struct
import subprocess
import tempfile
import sys
from urllib.parse import quote
import zipfile
import zlib

QR_SWIFT = """
import Foundation
import CoreImage
import CoreImage.CIFilterBuiltins
import ImageIO
import UniformTypeIdentifiers
let arguments = CommandLine.arguments
let filter = CIFilter.qrCodeGenerator()
filter.message = Data(arguments[1].utf8)
filter.correctionLevel = arguments[3]
guard let grid = filter.outputImage else { exit(1) }
let white = CIImage(color: CIColor.white).cropped(to: grid.extent.insetBy(dx: -4, dy: -4))
let image = grid.composited(over: white).transformed(by: CGAffineTransform(scaleX: 10, y: 10))
guard let picture = CIContext(options: [.useSoftwareRenderer: true]).createCGImage(image, from: image.extent) else { exit(1) }
guard let destination = CGImageDestinationCreateWithURL(URL(fileURLWithPath: arguments[2]) as CFURL,
                                                  UTType.png.identifier as CFString, 1, nil) else { exit(1) }
CGImageDestinationAddImage(destination, picture, nil)
guard CGImageDestinationFinalize(destination) else { exit(1) }
"""

# Use a 32-segment hue wheel for the GUGU ring and diagonal mark. Segment centers start at 1.875 degrees.
_LOGO_WHEEL_HEX = (
    "ff9ea4ffa098fea386f7aa74ecb166deb961d0c063bfc66a"
    "accb7898d08686d29676d4a368d6b25ad6c150d5d04ed3e0"
    "55d0ed66ccf980c5ff98beffa6baffb2b6ffbbb2ffc6aefe"
    "d1aaf8dca6efe4a4e6eca2dbf2a0d0f89ec4fb9eb8fe9eae"
)
_LOGO_WHEEL = tuple(
    (int(_LOGO_WHEEL_HEX[i:i + 2], 16),
     int(_LOGO_WHEEL_HEX[i + 2:i + 4], 16),
     int(_LOGO_WHEEL_HEX[i + 4:i + 6], 16))
    for i in range(0, len(_LOGO_WHEEL_HEX), 6)
)
_LOGO_BG = (17, 18, 20)
_SQRT_HALF = math.sqrt(0.5)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _decode_png_rgb(data):
    """Decode a non-interlaced 1/8-bit grayscale, indexed, RGB, or RGBA PNG as (width, height, RGB bytes)."""
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Not a valid PNG file")
    pos = 8
    width = height = bit_depth = color_type = None
    palette = None
    idat = bytearray()
    while pos + 8 <= len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, flt, interlace = struct.unpack(">IIBBBBB", chunk)
            if comp != 0 or flt != 0 or interlace != 0:
                raise ValueError("Unsupported PNG encoding or interlacing")
        elif ctype == b"PLTE":
            palette = [(chunk[i], chunk[i + 1], chunk[i + 2]) for i in range(0, len(chunk), 3)]
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
    if width is None or bit_depth not in (1, 8) or color_type not in (0, 2, 3, 6):
        raise ValueError(f"Unsupported PNG format (bit_depth={bit_depth}, color_type={color_type})")
    raw = zlib.decompress(bytes(idat))
    channels = {0: 1, 2: 3, 3: 1, 6: 4}[color_type]
    stride = (width * channels * bit_depth + 7) // 8
    bpp = max(1, (channels * bit_depth + 7) // 8)
    prev = bytearray(stride)
    rgb = bytearray(width * height * 3)
    src = 0
    for y in range(height):
        flt = raw[src]
        src += 1
        row = bytearray(raw[src:src + stride])
        src += stride
        if flt == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif flt == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif flt == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif flt == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, up, up_left)) & 0xFF
        elif flt != 0:
            raise ValueError(f"Unrecognized PNG filter: {flt}")
        prev = row
        dst = y * width * 3
        if bit_depth == 1:
            for x in range(width):
                bit = (row[x >> 3] >> (7 - (x & 7))) & 1
                if color_type == 3 and palette is not None:
                    r, g, b = palette[bit]
                else:
                    r = g = b = 255 if bit else 0
                rgb[dst] = r
                rgb[dst + 1] = g
                rgb[dst + 2] = b
                dst += 3
        elif color_type == 0:
            for x in range(width):
                v = row[x]
                rgb[dst] = v
                rgb[dst + 1] = v
                rgb[dst + 2] = v
                dst += 3
        elif color_type == 3:
            for x in range(width):
                r, g, b = palette[row[x]]
                rgb[dst] = r
                rgb[dst + 1] = g
                rgb[dst + 2] = b
                dst += 3
        elif color_type == 2:
            rgb[dst:dst + width * 3] = row
        else:  # RGBA
            for x in range(width):
                si = x * 4
                rgb[dst] = row[si]
                rgb[dst + 1] = row[si + 1]
                rgb[dst + 2] = row[si + 2]
                dst += 3
    return width, height, rgb


def _encode_png_rgb(width, height, rgb):
    def chunk(ctype, payload):
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    scan = bytearray()
    row_bytes = width * 3
    for y in range(height):
        scan.append(0)
        start = y * row_bytes
        scan += rgb[start:start + row_bytes]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(scan), 6))
        + chunk(b"IEND", b"")
    )


def _rounded_rect_sdf(dx, dy, half, radius):
    qx = abs(dx) - (half - radius)
    qy = abs(dy) - (half - radius)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - radius


def _wheel_color(dx, dy):
    angle = math.degrees(math.atan2(dx, -dy)) % 360.0
    pos = ((angle - 1.875) % 360.0) / 11.25
    idx = int(pos) % len(_LOGO_WHEEL)
    nxt = (idx + 1) % len(_LOGO_WHEEL)
    t = pos - math.floor(pos)
    c0, c1 = _LOGO_WHEEL[idx], _LOGO_WHEEL[nxt]
    return (
        c0[0] + (c1[0] - c0[0]) * t,
        c0[1] + (c1[1] - c0[1]) * t,
        c0[2] + (c1[2] - c0[2]) * t,
    )


def _overlay_gugu_logo(png_path):
    """Draw the antialiased GUGU mark over about 7% of a QR code using H-level error correction."""
    width, height, rgb = _decode_png_rgb(png_path.read_bytes())
    # Center on the bounds of the dark modules independently of the quiet zone.
    min_x, max_x = width, -1
    min_y, max_y = height, -1
    for y in range(height):
        row_off = y * width * 3
        for x in range(width):
            if rgb[row_off + x * 3] < 128:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if max_x <= min_x or max_y <= min_y:
        return
    grid_size = min(max_x - min_x + 1, max_y - min_y + 1)
    cx = (min_x + max_x + 1) * 0.5
    cy = (min_y + max_y + 1) * 0.5
    badge_size = max(24.0, grid_size * 0.215)
    pad = max(4.0, badge_size * 0.115)
    half_badge = badge_size * 0.5
    half_outer = half_badge + pad
    r_badge = badge_size * 0.225
    r_outer = r_badge + pad
    scale_to_320 = 320.0 / badge_size
    aa_logo = max(0.75, scale_to_320)

    x0 = max(0, int(math.floor(cx - half_outer - 2)))
    x1 = min(width, int(math.ceil(cx + half_outer + 2)))
    y0 = max(0, int(math.floor(cy - half_outer - 2)))
    y1 = min(height, int(math.ceil(cy + half_outer + 2)))

    for y in range(y0, y1):
        dy = (y + 0.5) - cy
        row_off = y * width * 3
        for x in range(x0, x1):
            dx = (x + 0.5) - cx
            d_outer = _rounded_rect_sdf(dx, dy, half_outer, r_outer)
            if d_outer >= 1.0:
                continue
            outer_a = min(1.0, max(0.0, 0.5 - d_outer))
            idx = row_off + x * 3
            br, bg, bb = rgb[idx], rgb[idx + 1], rgb[idx + 2]
            # Draw the concentric white quiet zone first.
            r = br + (255.0 - br) * outer_a
            g = bg + (255.0 - bg) * outer_a
            b = bb + (255.0 - bb) * outer_a

            d_badge = _rounded_rect_sdf(dx, dy, half_badge, r_badge)
            if d_badge < 1.0:
                badge_a = min(1.0, max(0.0, 0.5 - d_badge))
                lr, lg, lb = _LOGO_BG
                lx = dx * scale_to_320
                ly = dy * scale_to_320
                dist = math.hypot(lx, ly)
                across = abs((lx + ly) * _SQRT_HALF)
                d_mark = max(min(dist - 112.0, across - 12.0), 99.0 - dist)
                if d_mark < aa_logo:
                    mark_a = min(1.0, max(0.0, 0.5 - d_mark / aa_logo))
                    wr, wg, wb = _wheel_color(lx, ly)
                    lr = lr + (wr - lr) * mark_a
                    lg = lg + (wg - lg) * mark_a
                    lb = lb + (wb - lb) * mark_a
                r = r + (lr - r) * badge_a
                g = g + (lg - g) * badge_a
                b = b + (lb - b) * badge_a

            rgb[idx] = max(0, min(255, round(r)))
            rgb[idx + 1] = max(0, min(255, round(g)))
            rgb[idx + 2] = max(0, min(255, round(b)))
    png_path.write_bytes(_encode_png_rgb(width, height, rgb))


PRIVATE_LAN_NETWORKS = tuple(
    ipaddress.IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
LINK_LOCAL_NETWORK = ipaddress.IPv4Network("169.254.0.0/16")
LAN_NETWORKS = PRIVATE_LAN_NETWORKS + (LINK_LOCAL_NETWORK,)


def parse_lan_ipv4(value):
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError:
        return None
    return address if any(address in network for network in LAN_NETWORKS) else None


def lan_address():
    candidates = []

    def consider(raw):
        parsed = parse_lan_ipv4(raw)
        if parsed is not None and parsed not in candidates:
            candidates.append(parsed)

    if sys.platform == "darwin" and shutil.which("ipconfig"):
        # Include Wi-Fi and dock Ethernet, excluding virtual and non-private interfaces.
        for index in range(10):
            result = subprocess.run(["ipconfig", "getifaddr", f"en{index}"], capture_output=True, text=True)
            if result.returncode == 0 and result.stdout.strip():
                consider(result.stdout.strip())
    # Use UDP route selection without sending packets. Unicast avoids broadcast permission errors.
    for target in ("192.168.0.1", "172.16.0.1", "10.0.0.1"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.connect((target, 1))
                consider(probe.getsockname()[0])
        except OSError:
            pass
    # Prefer a private LAN address, then consider a 169.254/16 link-local address.
    for address in candidates:
        if any(address in network for network in PRIVATE_LAN_NETWORKS):
            return str(address)
    if candidates:
        return str(candidates[0])
    raise SystemExit("No LAN address detected. Use --host to specify a local IPv4 address reachable from the phone.")


def write_qr(message, path, *, logo=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    level = "H" if logo else "M"
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        output = Path(directory) / "qr.png"
        if executable := shutil.which("qrencode"):
            command = [executable, "-l", level, "-s", "10", "-m", "4", "-o", str(output), message]
        elif sys.platform == "darwin" and shutil.which("swift"):
            script = Path(directory) / "qr.swift"
            script.write_text(QR_SWIFT, encoding="utf-8")
            command = ["swift", str(script), message, str(output), level]
        else:
            raise SystemExit("Generating a QR code requires qrencode or macOS with Swift.")
        subprocess.run(command, check=True)
        if logo:
            _overlay_gugu_logo(output)
        output.replace(path)


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path, help="Input .g4n, .g4r, .g4o, or .g4c package")
    parser.add_argument("--qr", type=Path, required=True, help="Write a QR code PNG with the GUGU mark by default")
    parser.add_argument("--download-qr", type=Path, help="Also write a direct download code for the system camera")
    parser.add_argument("--no-logo", action="store_true", help="Omit the GUGU mark from the import QR code")
    parser.add_argument("--host", help="Local LAN IPv4 address (auto-detected by default)")
    parser.add_argument("--port", type=int, default=8765, help="Listening port, or 0 to select an available port")
    parser.add_argument("--open", action="store_true", help="Open the generated --qr image on macOS")
    return parser


def serve(parser, args, scheme="gugu"):
    if args.open and sys.platform != "darwin":
        parser.error("--open requires macOS. View the --qr PNG directly on other platforms.")
    if args.package.suffix.lower() not in (".g4n", ".g4r", ".g4o", ".g4c") or not args.package.is_file():
        parser.error("Provide an existing .g4n, .g4r, .g4o, or .g4c file.")
    camera = args.package.suffix.lower() == ".g4c"
    paths = [path.resolve() for path in (args.qr, args.download_qr) if path is not None]
    if any(path.suffix.lower() != ".png" for path in paths) or len(set(paths)) != len(paths):
        parser.error("Each QR code requires a different .png output path.")
    if not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535.")
    try:
        address = ipaddress.IPv4Address(args.host or lan_address())
    except ipaddress.AddressValueError as error:
        parser.error(str(error))
    if not any(address in network for network in LAN_NETWORKS):
        parser.error("A private or link-local IPv4 address is required.")
    with tempfile.TemporaryDirectory() as directory:
        name = secrets.token_hex(16) + args.package.suffix.lower()
        served = Path(directory) / name
        if camera and args.package.stat().st_size > 528 << 20:
            parser.error("Camera exceeds size limit")
        shutil.copyfile(args.package, served)
        if camera or served.suffix == ".g4r":
            try:
                if camera:
                    folder = Path(__file__).resolve().parent
                    if not (folder / "camera_package.py").is_file():
                        folder = folder.parent / "skills/gugu-creator/scripts"
                    sys.path.insert(0, str(folder))
                    from camera_package import verify
                    report, _, _ = verify(served, Path(directory))
                else:
                    from g4_check import check_package
                    report = check_package(served)
                from g4_check import require_shareable_materials
                require_shareable_materials(report)
            except (ValueError, OSError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
                parser.error(str(error))
        try:
            with zipfile.ZipFile(served) as archive:
                info = archive.getinfo("manifest.json")
                if info.file_size <= 0 or info.file_size > 8 << 20:
                    raise ValueError("manifest.json exceeds the allowed size")
                identity = hashlib.sha256(archive.read(info)).hexdigest()
        except (zipfile.BadZipFile, KeyError, ValueError) as error:
            raise SystemExit(f"Invalid G4 package (missing manifest.json or invalid ZIP): {error}") from None
        class SingleFileHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                if self.path != f"/{name}":
                    self.send_error(404)
                    return
                size = served.stat().st_size
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{name}"')
                self.send_header("Content-Length", str(size))
                self.end_headers()
                try:
                    with served.open("rb") as src:
                        shutil.copyfileobj(src, self.wfile, 1 << 20)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_HEAD(self):
                if self.path != f"/{name}":
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(served.stat().st_size))
                self.end_headers()

        with http.server.ThreadingHTTPServer((str(address), args.port), SingleFileHandler) as server:
            url = f"http://{address}:{server.server_port}/{name}"
            message = f"{scheme}://import?url={quote(url, safe='')}&sha256={identity}"
            write_qr(message, args.qr, logo=not args.no_logo)
            if args.download_qr:
                write_qr(url, args.download_qr, logo=False)
            print(f"{url}\nImport link {message}\nPress Ctrl+C to stop serving.", flush=True)
            if args.open:
                subprocess.run(["open", str(args.qr.resolve())], check=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    parser = argument_parser()
    serve(parser, parser.parse_args())
