#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""Audit the public GUGU Hub repository using the Python 3.11+ standard library.

Run for pushes and pull requests. Check paths, file sizes, metadata, links, and required asset files.
Require regular files under 1 MiB and reject symlinks or internal references.
Inspect cover images for EXIF, XMP, comments, and preview thumbnails.
Check required files for nodes, recipes, and original media groups.
Use g4_check.py --release for final package artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

MAX_REPO_FILE_BYTES = 1 << 20  # 1 MiB
MAX_COVER_BYTES = 512 << 10    # 512 KiB
LINK_RE = re.compile(r'\]\(([^)\s]+)\)')

ALLOWED_SUFFIXES = {
    '.md', '.json', '.py', '.c', '.h', '.rs', '.wgsl', '.txt', '.jpg', '.jpeg', '.png', '.yaml', '.yml', '.cube',
}
STRICT_TEXT_NAMES = {'NOTICE', 'Cargo.toml', 'Cargo.lock'}
ALLOWED_NAMES = {'LICENSE', '.gitignore'} | STRICT_TEXT_NAMES
TEXT_SUFFIXES = {'.md', '.json', '.py', '.c', '.h', '.rs', '.wgsl', '.txt', '.yaml', '.yml', '.cube'}
TEXT_CONTROL_CHARACTERS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]')

FORBIDDEN_TEXT_PATTERNS = [
    (re.compile(r'/Users/|/home/[a-z][a-z0-9_-]*/|[A-Za-z]:\\Users\\'), 'local absolute path'),
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'), 'private key material'),
    (re.compile(r'\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b'), 'GitHub token'),
    (re.compile(r'\bgithub_pat_[A-Za-z0-9_]{20,}\b'), 'GitHub personal access token'),
    (re.compile(r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b'), 'AWS Access Key'),
    (re.compile(r'[?&]X-[A-Za-z0-9]+-Signature=[0-9a-fA-F]{16,}', re.IGNORECASE), 'presigned object storage credential'),
]

# Exempt only this exact relative path, so other files with its basename still receive the full scan.
SELF_EXEMPT_PATHS = {'.github/scripts/audit_repo.py'}


def decode_repo_text(path: Path, data: bytes) -> str:
    if path.name not in STRICT_TEXT_NAMES and path.suffix.lower() != '.rs':
        return data.decode('utf-8', 'replace')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError as error:
        raise ValueError('File must be valid UTF-8 text') from error
    if TEXT_CONTROL_CHARACTERS.search(text):
        raise ValueError('Text file contains disallowed control characters')
    return text


def default_g4_check() -> Path:
    here = Path(__file__).resolve().parent
    for cand in (
        here / 'g4_check.py',
        here.parents[1] / 'skills/gugu-creator/scripts/g4_check.py' if len(here.parents) >= 2 else here,
    ):
        if cand.is_file():
            return cand
    return here / 'g4_check.py'


def load_cover_inspector():
    # The workflow starts this script in the trusted checkout. Treat --repo solely as audit input.
    path = default_g4_check()
    spec = importlib.util.spec_from_file_location('g4_check', path)
    if spec is None or spec.loader is None:
        raise ImportError(f'Could not load the cover validator: {path}')
    module = importlib.util.module_from_spec(spec)
    # Keep the working tree clean even when it contains both the tools and the audit target.
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module.inspect_jpeg_cover


inspect_jpeg_cover = load_cover_inspector()


def inspect_jpeg(data: bytes) -> tuple[tuple[int, int] | None, list[str]]:
    return inspect_jpeg_cover(data, repository=True)


PNG_METADATA_CHUNKS = {b'tEXt', b'iTXt', b'zTXt', b'eXIf', b'tIME'}
# Allow only display metadata. Treat other ancillary chunks, including private chunks, as possible metadata.
PNG_SAFE_ANCILLARY = {b'gAMA', b'cHRM', b'sRGB', b'iCCP', b'cICP', b'pHYs', b'sBIT', b'bKGD', b'tRNS'}


def inspect_png(data: bytes) -> list[str]:
    """Inspect PNG text, EXIF, and timestamp chunks using the standard library."""
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        return ['Not a valid PNG file']
    problems: list[str] = []
    pos = 8
    while pos + 8 <= len(data):
        length = struct.unpack_from('>I', data, pos)[0]
        kind = data[pos + 4:pos + 8]
        if pos + 12 + length > len(data):
            return problems + ['Invalid PNG chunk length or truncated file']
        if kind in PNG_METADATA_CHUNKS:
            problems.append(f'Contains PNG {kind.decode("ascii", "replace")} metadata')
        elif kind[:1].islower() and kind not in PNG_SAFE_ANCILLARY:
            problems.append(f'Contains disallowed PNG ancillary chunk {kind.decode("ascii", "replace")}')
        if kind == b'IEND':
            if data[pos + 12:].strip(b'\x00 \t\r\n'):
                problems.append('Unexpected data after PNG IEND')
            return problems
        pos += 12 + length
    return problems + ['PNG is missing IEND']


def heading_slug(text: str) -> str:
    text = re.sub(r'`([^`]*)`', r'\1', text.strip())
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text).lower()
    return ''.join(ch for ch in text if ch.isalnum() or ch in (' ', '-', '_')).replace(' ', '-')


def markdown_anchors(text: str) -> set[str]:
    anchors, counts, in_fence = set(), {}, False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r'^#{1,6}\s+(.*)$', line)
        if match:
            slug = heading_slug(match.group(1))
            count = counts.get(slug, 0)
            anchors.add(slug if count == 0 else f'{slug}-{count}')
            counts[slug] = count + 1
    return anchors


def strip_markdown_code(text: str) -> str:
    out_lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            in_fence = not in_fence
            continue
        if not in_fence:
            out_lines.append(re.sub(r'`[^`]*`', '', line))
    return '\n'.join(out_lines)


def check_asset_structure(file_keys: set[str]) -> list[str]:
    """Check for the required files under nodes/, recipes/, and originals/."""
    issues: list[str] = []
    grouped: dict[tuple[str, str], set[str]] = {}
    for key in file_keys:
        parts = Path(key).parts
        if len(parts) >= 3 and parts[0] in ('nodes', 'recipes', 'originals') and not parts[1].startswith('.'):
            grouped.setdefault((parts[0], parts[1]), set()).add('/'.join(parts[2:]))
    required_map = {
        'nodes': ('README.md',),
        'recipes': ('README.md',),
        'originals': ('README.md', 'cover.jpg', 'licenses/license.txt'),
    }
    for (kind, name), rels in sorted(grouped.items()):
        for req in required_map[kind]:
            if req not in rels:
                issues.append(f'{kind}/{name}: missing required file {req}')
        if kind == 'nodes':
            if 'cover.jpg' not in rels and 'package/media/cover.jpg' not in rels:
                issues.append(f'nodes/{name}: missing cover.jpg or package/media/cover.jpg')
            if 'LICENSE' not in rels and 'licenses/license.txt' not in rels and 'package/licenses/license.txt' not in rels:
                issues.append(f'nodes/{name}: missing license file')
            if 'cover-notice.txt' not in rels and 'licenses/cover.txt' not in rels and 'package/licenses/cover.txt' not in rels:
                issues.append(f'nodes/{name}: missing cover provenance and license notice')
        elif kind == 'recipes':
            prefix = 'package/' if 'package/manifest.json' in rels else ''
            for req in ('manifest.json', 'media/cover.jpg', 'licenses/license.txt', 'licenses/cover.txt'):
                if prefix + req not in rels:
                    issues.append(f'recipes/{name}: missing required file {prefix + req}')
    return issues


def generated_manifest(digests: dict[str, str]) -> bytes:
    content = {"format": "guguhub-generated-content", "version": 1, "files": dict(sorted(digests.items()))}
    return (json.dumps(content, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def is_python_cache(path: Path) -> bool:
    return '__pycache__' in path.parts or path.suffix.lower() in ('.pyc', '.pyo')


def repo_entries(root: Path):
    directories = [root]
    while directories:
        for path in directories.pop().iterdir():
            if path.name == '.git':
                continue
            if path.name == '__pycache__' or path.is_symlink() or not path.is_dir():
                yield path
            else:
                directories.append(path)


def check_repo(root: Path) -> list[str]:
    if not root.is_dir():
        return [f'Repository directory not found: {root}']
    issues: list[str] = []
    files: dict[str, Path] = {}
    md_texts: dict[str, str] = {}
    managed_digests: dict[str, str] = {}
    recorded_manifest = None
    has_git = (root / '.git').exists()
    if has_git:
        # Include ignored files added to the index and unignored files that could be committed.
        result = subprocess.run(['git', '-C', str(root), 'ls-files', '-z', '--cached', '--others',
                                 '--exclude-standard'], capture_output=True)
        if result.returncode:
            return [f'Could not read Git file inventory: {os.fsdecode(result.stderr).strip()}']
        for name in sorted(set(result.stdout.split(b'\0')) - {b''}):
            rel = Path(os.fsdecode(name))
            if is_python_cache(rel):
                issues.append(f'{rel.as_posix()}: Python bytecode and caches may not be committed')
    for path in sorted(repo_entries(root)):
        rel = path.relative_to(root)
        if is_python_cache(rel):
            # A staged export has no index. Include any cache files it contains in the audit.
            if not has_git:
                issues.append(f'{rel.as_posix()}: Python bytecode and caches may not be committed')
            continue
        if path.name == '.DS_Store':
            issues.append(f'{rel.as_posix()}: exclude .DS_Store')
            continue
        if path.is_symlink():
            issues.append(f'{rel.as_posix()}: symbolic links are disallowed')
            continue
        if not path.is_file():
            continue
        key = rel.as_posix()
        files[key] = path

        size = path.stat().st_size
        if size > MAX_REPO_FILE_BYTES:
            issues.append(f'{key}: exceeds 1 MiB ({size} bytes)')
            continue
        if path.name not in ALLOWED_NAMES and path.suffix.lower() not in ALLOWED_SUFFIXES:
            issues.append(f'{key}: disallowed file type')
            continue

        is_text = path.name in ALLOWED_NAMES or path.suffix.lower() in TEXT_SUFFIXES
        is_jpeg = path.suffix.lower() in ('.jpg', '.jpeg')
        is_png = path.suffix.lower() == '.png'
        if not is_text and not is_jpeg and not is_png:
            continue

        data = path.read_bytes()
        if key.startswith('docs/'):
            issues.append(f'{key}: public specifications belong in skills/gugu-creator/references/')
        if key.startswith('skills/gugu-creator/'):
            managed_digests[key] = hashlib.sha256(data).hexdigest()
        elif key == '.github/generated.json':
            recorded_manifest = data
        if is_text:
            try:
                text = decode_repo_text(path, data)
            except ValueError as error:
                issues.append(f'{key}: {error}')
                continue
            if key.endswith('.md'):
                md_texts[key] = text
            if key not in SELF_EXEMPT_PATHS:
                for pattern, desc in FORBIDDEN_TEXT_PATTERNS:
                    if pattern.search(text):
                        issues.append(f'{key}: disallowed content ({desc})')

        if is_png:
            for msg in inspect_png(data):
                issues.append(f'{key}: {msg}')

        if is_jpeg:
            dims, jpg_issues = inspect_jpeg(data)
            for msg in jpg_issues:
                issues.append(f'{key}: {msg}')
            if size > MAX_COVER_BYTES:
                issues.append(f'{key}: JPEG cover exceeds 512 KiB ({size} bytes)')
            parts = rel.parts
            if ((len(parts) == 3 and parts[0] == 'nodes' and parts[2] == 'cover.jpg') or
                    (len(parts) == 5 and parts[0] == 'nodes' and parts[2] == 'package' and parts[3] == 'media' and parts[4] == 'cover.jpg')):
                if dims != (640, 480):
                    issues.append(f'{key}: node cover must be 640×480, found {dims}')
            elif (
                (len(parts) == 4 and parts[0] == 'recipes' and parts[2] == 'media' and parts[3] == 'cover.jpg')
                or (len(parts) == 5 and parts[0] == 'recipes' and parts[2] == 'package' and parts[3] == 'media' and parts[4] == 'cover.jpg')
                or (len(parts) == 3 and parts[0] == 'originals' and parts[2] == 'cover.jpg')
            ):
                if dims != (1280, 960):
                    issues.append(f'{key}: recipe or original media cover must be 1280×960, found {dims}')

    # Check Markdown links and anchors outside inline or fenced code.
    exported = set(files)
    anchors_by_file = {key: markdown_anchors(text) for key, text in md_texts.items()}
    for key, text in md_texts.items():
        clean = strip_markdown_code(text)
        for match in LINK_RE.finditer(clean):
            href = match.group(1)
            if re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:', href) or href.startswith('/'):
                continue
            link, _, anchor = href.partition('#')
            if link == '':
                target = key
            else:
                resolved = (Path(key).parent / link).as_posix()
                parts: list[str] = []
                for part in resolved.split('/'):
                    if part == '..':
                        if not parts:
                            parts = ['<outside>']
                            break
                        parts.pop()
                    elif part not in ('', '.'):
                        parts.append(part)
                target = '/'.join(parts)
            if target not in exported and not any(e.startswith(target + '/') for e in exported):
                issues.append(f'{key}: broken link to {href}')
            elif anchor and target.endswith('.md') and target in anchors_by_file and anchor not in anchors_by_file[target]:
                issues.append(f'{key}: missing anchor in {href}')

    issues.extend(check_asset_structure(exported))
    if recorded_manifest != generated_manifest(managed_digests):
        issues.append('.github/generated.json is missing or disagrees with generated file paths or SHA-256 digests')

    return issues


def check_package(pkg: Path, g4_check: Path, *, official_nodes: Path | None = None) -> list[str]:
    if not g4_check.is_file():
        return [f'{pkg.name}: validator not found at {g4_check}']
    cmd = [sys.executable, str(g4_check), '--release']
    if official_nodes is not None:
        cmd += ['--official-nodes', str(official_nodes)]
    cmd.append(str(pkg))
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        return [f'{pkg.name}: {res.stderr.strip() or res.stdout.strip()}']
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--repo', type=Path, help='Public repository directory to audit')
    parser.add_argument('--package', type=Path, action='append', default=[], help='Release package to check with g4_check.py --release')
    parser.add_argument('--g4-check', type=Path, default=default_g4_check(), help='g4_check.py path')
    parser.add_argument('--official-nodes', type=Path, default=None, help='Optional path to official-nodes.json')
    args = parser.parse_args()
    if args.repo is None and not args.package:
        parser.error('Specify --repo, --package, or both.')

    issues: list[str] = []
    if args.repo is not None:
        issues.extend(check_repo(args.repo.resolve()))
    for pkg in args.package:
        issues.extend(check_package(pkg.resolve(), args.g4_check.resolve(),
                                    official_nodes=args.official_nodes.resolve() if args.official_nodes else None))

    print(json.dumps({'ok': not issues, 'issueCount': len(issues), 'issues': issues}, ensure_ascii=False, indent=2))
    if issues:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
