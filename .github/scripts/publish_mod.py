#!/usr/bin/env python3
"""Upload GitHub release JARs to Modrinth and CurseForge.

Each release asset becomes one version per platform, named:
    v<mod version>+mc<minecraft version>
For example: v2.4.0+mc1.20.1

Uploads are idempotent: existing Modrinth files (matched by SHA-1) and
existing CurseForge files (matched by file/display name) are skipped.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from dataclasses import dataclass
from typing import Any

GITHUB_API = "https://api.github.com"
MODRINTH_API = "https://api.modrinth.com/v2"
CURSEFORGE_API = "https://minecraft.curseforge.com/api"

USER_AGENT = "sdphantomz3-release-publisher/1.0 (+https://github.com/sdphantomz3)"


class HttpError(RuntimeError):
    def __init__(self, method: str, url: str, status: int | None, body: str):
        self.method = method
        self.url = url
        self.status = status
        self.body = body
        super().__init__(f"{method} {url} failed ({status}): {body[:500]}")


@dataclass
class AssetInfo:
    filename: str
    download_url: str
    data: bytes
    mod_version: str
    mc_version: str
    version_number: str
    depends_dlib: bool
    sha1: str


@dataclass
class ReleaseInfo:
    tag: str
    name: str
    body: str
    prerelease: bool
    draft: bool
    assets: list[dict[str, Any]]


def http_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    data: bytes | None = None,
    timeout: int = 120,
    retries: int = 0,
) -> tuple[int, bytes, dict[str, str]]:
    """Perform an HTTP request. Retries only safe GET/repeatable attempts."""
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)

    attempt = 0
    while True:
        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.read(), dict(resp.headers)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            if attempt < retries and (exc.code >= 500 or exc.code == 429):
                attempt += 1
                time.sleep(1.5**attempt)
                continue
            raise HttpError(method, url, exc.code, body) from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt < retries:
                attempt += 1
                time.sleep(1.5**attempt)
                continue
            raise HttpError(method, url, None, str(exc)) from exc


def json_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    payload: Any | None = None,
    retries: int = 0,
) -> Any:
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    _, raw, _ = http_request(method, url, headers=req_headers, data=body, retries=retries)
    if not raw:
        return None
    return json.loads(raw.decode("utf-8"))


def multipart_request(
    url: str,
    fields: dict[str, str],
    file_field: str,
    filename: str,
    file_bytes: bytes,
    *,
    headers: dict[str, str] | None = None,
) -> Any:
    boundary = f"----modpublisher{uuid.uuid4().hex}"
    parts: list[bytes] = []

    for name, value in fields.items():
        parts.append(
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{value}\r\n".encode("utf-8")
        )

    safe_filename = filename.replace('"', "%22")
    parts.append(
        f'--{boundary}\r\n'
        f'Content-Disposition: form-data; name="{file_field}"; filename="{safe_filename}"\r\n'
        f"Content-Type: application/java-archive\r\n\r\n".encode("utf-8")
    )
    parts.append(file_bytes)
    parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    req_headers = {
        "Accept": "application/json",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }
    if headers:
        req_headers.update(headers)

    _, raw, _ = http_request("POST", url, headers=req_headers, data=body, timeout=300)
    if not raw:
        return None
    return json.loads(raw.decode("utf-8"))


def github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def get_repo() -> str:
    repo = os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY")
    if repo:
        return repo
    try:
        import subprocess

        url = subprocess.check_output(
            ["git", "config", "--get", "remote.origin.url"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        match = re.search(r"github\.com[:/]([^/]+/[^/.]+)", url)
        if match:
            return match.group(1)
    except Exception:
        pass
    raise SystemExit("Could not determine GitHub repository. Pass --repo owner/name.")


def list_releases(repo: str) -> list[ReleaseInfo]:
    releases: list[ReleaseInfo] = []
    page = 1
    while True:
        url = f"{GITHUB_API}/repos/{repo}/releases?per_page=100&page={page}"
        items = json_request("GET", url, headers=github_headers(), retries=3) or []
        if not items:
            break
        for item in items:
            releases.append(
                ReleaseInfo(
                    tag=item["tag_name"],
                    name=item.get("name") or item["tag_name"],
                    body=item.get("body") or "",
                    prerelease=bool(item.get("prerelease")),
                    draft=bool(item.get("draft")),
                    assets=item.get("assets") or [],
                )
            )
        if len(items) < 100:
            break
        page += 1
    return releases


def select_releases(releases: list[ReleaseInfo], tags: str) -> list[ReleaseInfo]:
    if tags.strip():
        wanted = [tag for tag in re.split(r"[,\s]+", tags.strip()) if tag]
        by_tag = {release.tag: release for release in releases if not release.draft}
        missing = [tag for tag in wanted if tag not in by_tag]
        if missing:
            raise SystemExit(f"Release tag(s) not found in GitHub: {', '.join(missing)}")
        return [by_tag[tag] for tag in wanted]

    # Oldest first, so dependent libraries are published before mods that use them.
    selected = [release for release in releases if not release.draft]
    return list(reversed(selected))


def release_type(release: ReleaseInfo, mod_version: str) -> str:
    if not release.prerelease:
        return "release"
    text = f"{release.tag} {mod_version}".lower()
    if "alpha" in text:
        return "alpha"
    return "beta"


def read_jar_metadata(data: bytes) -> dict[str, Any] | None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as jar:
            for name in jar.namelist():
                if name.lower() == "fabric.mod.json":
                    with jar.open(name) as entry:
                        return json.loads(entry.read().decode("utf-8-sig"))
    except (zipfile.BadZipFile, json.JSONDecodeError, KeyError, OSError):
        return None
    return None


def parse_mc_from_metadata(metadata: dict[str, Any] | None) -> str | None:
    if not metadata:
        return None
    depends = metadata.get("depends") or {}
    minecraft = depends.get("minecraft")
    if isinstance(minecraft, list):
        minecraft = " ".join(str(part) for part in minecraft)
    if not minecraft:
        return None
    match = re.search(r"\d+(?:\.\d+)+", str(minecraft))
    if match:
        return match.group(0)
    return None


def parse_asset(release: ReleaseInfo, asset: dict[str, Any]) -> AssetInfo | None:
    filename = str(asset.get("name") or "")
    lower = filename.lower()
    if not lower.endswith(".jar"):
        return None
    if lower.endswith(("-sources.jar", "-javadoc.jar", "-dev.jar")):
        return None

    download_url = asset.get("browser_download_url")
    if not download_url:
        return None

    _, data, _ = http_request(
        "GET",
        download_url,
        headers={"Accept": "application/octet-stream"},
        timeout=300,
        retries=3,
    )
    metadata = read_jar_metadata(data)
    meta_version = ""
    if metadata:
        meta_version = str(metadata.get("version") or "")

    stem = filename[:-4]
    plus_match = re.search(r"-(\d+(?:\.\d+)*)\+(\d+(?:\.\d+)*)$", stem)
    dash_match = re.search(r"-(\d+(?:\.\d+)*)-(\d+(?:\.\d+)*)$", stem)

    mod_version: str | None = None
    mc_version: str | None = None
    if plus_match:
        mod_version, mc_version = plus_match.group(1), plus_match.group(2)
    elif dash_match:
        mod_version, mc_version = dash_match.group(1), dash_match.group(2)
    else:
        # Old single-version JARs (e.g. dlib-1.4.0.jar) rely on fabric.mod.json.
        if "+" in meta_version:
            mod_version = meta_version.split("+", 1)[0]
            suffix = meta_version.split("+", 1)[1]
            if suffix.startswith("mc"):
                suffix = suffix[2:]
            if re.fullmatch(r"\d+(?:\.\d+)*", suffix):
                mc_version = suffix
        if not mod_version:
            name_match = re.search(r"-(\d+(?:\.\d+)*)$", stem)
            if name_match:
                mod_version = name_match.group(1)
            elif meta_version:
                mod_version = meta_version
        if not mc_version:
            mc_version = parse_mc_from_metadata(metadata)

    if not mod_version or not mc_version:
        raise ValueError(
            f"Could not determine mod/Minecraft version for {filename} "
            f"(metadata version={meta_version!r})"
        )

    depends = (metadata or {}).get("depends") or {}
    depends_dlib = "dlib" in depends
    version_number = f"v{mod_version}+mc{mc_version}"

    return AssetInfo(
        filename=filename,
        download_url=download_url,
        data=data,
        mod_version=mod_version,
        mc_version=mc_version,
        version_number=version_number,
        depends_dlib=depends_dlib,
        sha1=hashlib.sha1(data).hexdigest(),
    )


class ModrinthPublisher:
    def __init__(self, project_id: str, slug: str, token: str, dep_project_id: str):
        self.project_id = project_id
        self.slug = slug
        self.token = token
        self.dep_project_id = dep_project_id
        self.existing_hashes: set[str] = set()
        self.existing_numbers: set[str] = set()

    def load_existing(self) -> None:
        versions = json_request(
            "GET",
            f"{MODRINTH_API}/project/{self.project_id}/version",
            headers=self.public_headers(),
            retries=3,
        ) or []
        for version in versions:
            number = version.get("version_number")
            if number:
                self.existing_numbers.add(str(number))
            for file in version.get("files") or []:
                sha1 = (file.get("hashes") or {}).get("sha1")
                if sha1:
                    self.existing_hashes.add(str(sha1).lower())

    @staticmethod
    def public_headers() -> dict[str, str]:
        return {"Accept": "application/json"}

    def auth_headers(self) -> dict[str, str]:
        headers = self.public_headers()
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def check(self, info: AssetInfo) -> str | None:
        if info.sha1 in self.existing_hashes:
            return "file already uploaded (same SHA-1)"
        if info.version_number in self.existing_numbers:
            return "version number already exists with different file"
        return None

    def upload(
        self,
        info: AssetInfo,
        release: ReleaseInfo,
        changelog: str,
        version_type: str,
    ) -> str:
        dependencies = []
        if info.depends_dlib and self.dep_project_id:
            dependencies.append(
                {"project_id": self.dep_project_id, "dependency_type": "required"}
            )

        metadata = {
            "name": info.version_number,
            "version_number": info.version_number,
            "changelog": changelog,
            "dependencies": dependencies,
            "game_versions": [info.mc_version],
            "version_type": version_type,
            "loaders": ["fabric"],
            "featured": False,
            "project_id": self.project_id,
            "file_parts": ["file"],
            "primary_file": "file",
        }
        result = multipart_request(
            f"{MODRINTH_API}/version",
            {"data": json.dumps(metadata)},
            "file",
            info.filename,
            info.data,
            headers=self.auth_headers(),
        ) or {}
        self.existing_hashes.add(info.sha1)
        self.existing_numbers.add(info.version_number)
        version_id = result.get("id", "?")
        if self.slug:
            return f"https://modrinth.com/mod/{self.slug}/version/{version_id}"
        return f"https://modrinth.com/mod/{self.project_id}/version/{version_id}"


def load_state(path: str) -> dict[str, Any]:
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {}


def save_state(path: str, state: dict[str, Any]) -> None:
    if not path:
        return
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp_path, path)


class CurseForgePublisher:
    def __init__(
        self,
        project_id: str,
        slug: str,
        token: str,
        dep_project_id: str,
        dep_slug: str,
        state_path: str,
    ):
        self.project_id = project_id
        self.slug = slug
        self.token = token
        self.dep_project_id = dep_project_id
        self.dep_slug = dep_slug
        self.state_path = state_path
        self.state = load_state(state_path)
        files = self.state.get("curseforge_files")
        if not isinstance(files, dict):
            files = {}
            self.state["curseforge_files"] = files
        self.state_files: dict[str, Any] = files
        self.existing_names: set[str] = set()

    def headers(self) -> dict[str, str]:
        return {"Accept": "application/json", "X-Api-Token": self.token}

    @staticmethod
    def _extract_files(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict):
            for key in ("files", "data", "items"):
                value = payload.get(key)
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]
        return []

    def load_existing(self) -> None:
        try:
            payload = json_request(
                "GET",
                f"{CURSEFORGE_API}/projects/{self.project_id}/files",
                headers=self.headers(),
                retries=3,
            )
        except HttpError as exc:
            print(
                f"  note: CurseForge file listing unavailable ({exc.status}); "
                "using .github/publish-state.json for duplicates"
            )
            return
        names: set[str] = set()
        for item in self._extract_files(payload):
            for key in ("fileName", "filename", "name", "displayName"):
                value = item.get(key)
                if value:
                    names.add(str(value).strip().lower())
        self.existing_names = names

    def check(self, info: AssetInfo) -> str | None:
        if info.filename in self.state_files:
            return "already published (publish state)"
        if info.filename.lower() in self.existing_names:
            return "file already exists on CurseForge"
        if info.version_number.lower() in self.existing_names:
            return "display name already exists on CurseForge"
        return None

    def upload(
        self,
        info: AssetInfo,
        release: ReleaseInfo,
        changelog: str,
        version_type: str,
    ) -> str:
        metadata: dict[str, Any] = {
            "changelog": changelog,
            "changelogType": "markdown",
            "displayName": info.version_number,
            "gameVersionNames": ["Client", "Fabric", info.mc_version],
            "releaseType": version_type,
        }
        if info.depends_dlib and self.dep_project_id:
            relation: dict[str, Any] = {
                "projectID": str(self.dep_project_id),
                "type": "requiredDependency",
            }
            if self.dep_slug:
                relation["slug"] = self.dep_slug
            metadata["relations"] = {"projects": [relation]}

        result = multipart_request(
            f"{CURSEFORGE_API}/projects/{self.project_id}/upload-file",
            {"metadata": json.dumps(metadata)},
            "file",
            info.filename,
            info.data,
            headers=self.headers(),
        ) or {}
        self.existing_names.add(info.filename.lower())
        self.existing_names.add(info.version_number.lower())
        file_id = result.get("id", "unknown")
        self.state_files[info.filename] = file_id
        save_state(self.state_path, self.state)
        if self.slug:
            return f"https://www.curseforge.com/minecraft/mc-mods/{self.slug}/files/{file_id}"
        return f"https://www.curseforge.com/projects/{self.project_id} (file {file_id})"


def env_bool(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        default=None,
        help="GitHub repository (owner/name); defaults to GH_REPO/GITHUB_REPOSITORY.",
    )
    parser.add_argument(
        "--tags",
        default=os.environ.get("RELEASE_TAGS", ""),
        help="Comma/space-separated release tags to sync. Empty = all published releases.",
    )
    parser.add_argument(
        "--platforms",
        default=os.environ.get("PLATFORMS", "modrinth,curseforge"),
        help="Comma-separated platforms: modrinth,curseforge.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=env_bool("DRY_RUN"),
        help="Print what would be uploaded without uploading.",
    )
    parser.add_argument(
        "--state-file",
        default=os.environ.get("PUBLISH_STATE_FILE", ".github/publish-state.json"),
        help="Path to the publish state JSON file.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo = args.repo or get_repo()
    platforms = {
        item.strip().lower()
        for item in args.platforms.split(",")
        if item.strip()
    }
    unknown_platforms = platforms - {"modrinth", "curseforge"}
    if unknown_platforms:
        raise SystemExit(f"Unknown platform(s): {', '.join(sorted(unknown_platforms))}")

    dry_run = args.dry_run

    mr: ModrinthPublisher | None = None
    if "modrinth" in platforms:
        mr_id = os.environ.get("MODRINTH_PROJECT_ID", "").strip()
        mr_token = os.environ.get("MODRINTH_TOKEN", "").strip()
        if not mr_id:
            raise SystemExit("MODRINTH_PROJECT_ID is not set.")
        if not mr_token and not dry_run:
            raise SystemExit(
                "MODRINTH_TOKEN is not set. Add it as a repository secret or environment variable."
            )
        mr = ModrinthPublisher(
            project_id=mr_id,
            slug=os.environ.get("MODRINTH_SLUG", "").strip(),
            token=mr_token,
            dep_project_id=os.environ.get("MODRINTH_DEPENDENCY_PROJECT_ID", "").strip(),
        )
        print(f"Modrinth project: {mr_id} ({mr.slug or 'no slug'})")
        mr.load_existing()
        print(f"  existing Modrinth versions: {len(mr.existing_numbers)}")

    cf: CurseForgePublisher | None = None
    if "curseforge" in platforms:
        cf_id = os.environ.get("CURSEFORGE_PROJECT_ID", "").strip()
        cf_token = os.environ.get("CURSEFORGE_TOKEN", "").strip()
        if not cf_id:
            raise SystemExit("CURSEFORGE_PROJECT_ID is not set.")
        if not cf_token and not dry_run:
            raise SystemExit(
                "CURSEFORGE_TOKEN is not set. Add it as a repository secret or environment variable."
            )
        cf = CurseForgePublisher(
            project_id=cf_id,
            slug=os.environ.get("CURSEFORGE_SLUG", "").strip(),
            token=cf_token,
            dep_project_id=os.environ.get("CURSEFORGE_DEPENDENCY_PROJECT_ID", "").strip(),
            dep_slug=os.environ.get("CURSEFORGE_DEPENDENCY_SLUG", "").strip(),
            state_path=args.state_file,
        )
        print(f"CurseForge project: {cf_id} ({cf.slug or 'no slug'})")
        if cf_token:
            cf.load_existing()
            print(
                f"  tracked CurseForge files: {len(cf.state_files)} state, "
                f"{len(cf.existing_names)} from API"
            )
        elif dry_run:
            print("  CURSEFORGE_TOKEN not set; using publish state only (dry run)")

    releases = list_releases(repo)
    selected = select_releases(releases, args.tags)
    print(f"Repository: {repo}")
    print(f"Releases selected: {len(selected)}")
    if not selected:
        print("Nothing to do.")
        return 0

    uploaded = 0
    would_upload = 0
    skipped = 0
    failed = 0

    for release in selected:
        print(f"\n=== {release.tag} ({len(release.assets)} assets) ===")
        changelog = release.body.strip() or f"Release {release.tag}"
        for asset in release.assets:
            try:
                info = parse_asset(release, asset)
            except Exception as exc:
                print(f"  ERROR parsing {asset.get('name')}: {exc}")
                failed += 1
                continue
            if info is None:
                continue

            print(f"  {info.filename} -> {info.version_number} (MC {info.mc_version})")
            version_type = release_type(release, info.mod_version)

            if mr is not None:
                try:
                    reason = mr.check(info)
                    if reason:
                        print(f"    modrinth: skip ({reason})")
                        skipped += 1
                    elif dry_run:
                        print(f"    modrinth: WOULD upload {info.version_number}")
                        would_upload += 1
                    else:
                        url = mr.upload(info, release, changelog, version_type)
                        print(f"    modrinth: uploaded -> {url}")
                        uploaded += 1
                except Exception as exc:
                    print(f"    modrinth: ERROR {exc}")
                    failed += 1

            if cf is not None:
                try:
                    reason = cf.check(info)
                    if reason:
                        print(f"    curseforge: skip ({reason})")
                        skipped += 1
                    elif dry_run:
                        print(f"    curseforge: WOULD upload {info.version_number}")
                        would_upload += 1
                    else:
                        url = cf.upload(info, release, changelog, version_type)
                        print(f"    curseforge: uploaded -> {url}")
                        uploaded += 1
                except Exception as exc:
                    print(f"    curseforge: ERROR {exc}")
                    failed += 1

            time.sleep(0.15)

    summary = f"\nDone: {uploaded} uploaded, {skipped} skipped, {failed} failed"
    if dry_run:
        summary += f", {would_upload} would upload"
    print(summary)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
