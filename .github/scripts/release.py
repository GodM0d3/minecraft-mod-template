"""Prepare and publish the exact production JARs from the runtime job."""

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ENV = os.environ
OPTIONS = json.loads(ENV["RELEASE_OPTIONS"])
CONFIG = tomllib.loads(Path("stonecutter.properties.toml").read_text("utf-8"))
PUBLISH = CONFIG["publishing"]
MOD = CONFIG["mod"]
VERSION = MOD["version"]
CHANNEL = OPTIONS["channel"]
DRY = OPTIONS["dry_run"]
DESTINATIONS = [
    d
    for d in ("github", "modrinth", "curseforge", "maven")
    if OPTIONS.get("publish_" + d)
]
ROOT = Path(ENV["RUNNER_TEMP"]) / "release-jars"
LOADERS = {"fabric": "Fabric", "forge": "Forge", "neoforge": "NeoForge"}
TAG = "v" + VERSION
REPO = ENV["GITHUB_REPOSITORY"]
MAVEN = PUBLISH["maven"]["repository"]
MODRINTH = "https://api.modrinth.com/v2"


def require(condition, message):
    if not condition:
        sys.exit(message)


def summary(line):
    print(line, flush=True)
    with open(ENV["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
        print(line, file=out)


def changelog():
    text = Path("CHANGELOG.md").read_text("utf-8")
    entries = re.split(r"(?m)^##[ \t]+([^\n]+)$", text)
    matches = [
        body.strip()
        for title, body in zip(entries[1::2], entries[2::2])
        if title.strip() == VERSION
    ]
    require(
        len(matches) == 1 and matches[0],
        f"Expected one nonempty '## {VERSION}' in CHANGELOG.md",
    )
    return matches[0]


def validate():
    require(
        type(DRY) is bool and CHANNEL in ("release", "beta", "alpha"),
        "Invalid release options",
    )
    require(
        re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._+-]*", VERSION)
        and ".." not in VERSION
        and not VERSION.endswith((".", ".lock")),
        "Invalid mod.version",
    )
    require(DESTINATIONS, "Select at least one destination")
    if not DRY:
        require(ENV["GITHUB_REF"] == "refs/heads/main", "Publishing requires main")
        require(OPTIONS["confirm_version"] == VERSION, "Confirm mod.version exactly")
        require(MOD["id"] != "template", "Rename the template mod before publishing")
        require(
            changelog() != "- Initial template release.", "Replace the sample changelog"
        )
    for dest in DESTINATIONS:
        require(
            PUBLISH[dest]["enabled"] is True, f"Enable publishing.{dest} in TOML first"
        )
    require(OPTIONS["mode"] in ("missing", "selected"), "Unknown release mode")
    for dest, pattern in (
        ("modrinth", r"[A-Za-z0-9]+"),
        ("curseforge", r"[1-9][0-9]*"),
    ):
        if dest in DESTINATIONS:
            require(
                re.fullmatch(pattern, PUBLISH[dest]["project_id"]),
                f"Invalid {dest} project_id",
            )
    if "maven" in DESTINATIONS:
        url = urlsplit(MAVEN)
        require(
            MAVEN == "github"
            or (
                url.scheme == "https"
                and url.hostname
                and url.username is None
                and not url.query
                and not url.fragment
            ),
            "Invalid Maven repository",
        )
        require(
            re.fullmatch(r"[\w-]+(?:\.[\w-]+)*", MOD["group"]), "Invalid Maven group"
        )
        require(not VERSION.endswith("-SNAPSHOT"), "Use a fixed Maven release version")
        require(DRY or MOD["group"] != "com.example", "Replace the sample Maven group")
    changelog()


def variants():
    result = []
    for loader, label in LOADERS.items():
        for mc in CONFIG.get(loader, {}):
            if OPTIONS["loader"] not in ("all", loader) or OPTIONS["minecraft"].strip() not in ("all", mc):
                continue
            releases = CONFIG[mc]["mod"]["mc_releases"]
            require(
                isinstance(releases, list) and mc in releases,
                f"Check mod.mc_releases for {mc}",
            )
            name = f"{loader}-{mc}"
            stem = f"{MOD['id']}-{loader}-{VERSION}+{mc}"
            api = loader == "fabric" and bool(CONFIG["features"]["fabric_api_modules"])
            suffix = ""
            if loader == "forge":
                suffix = "-all-srg" if tuple(map(int, mc.split("."))) < (1, 20, 5) else "-all"
            result.append((name, ROOT / (stem + suffix + ".jar"), label, releases, api))
    require(result, "No configured variants match the selected loader and Minecraft version")
    return result


def github_release():
    url = f"https://api.github.com/repos/{REPO}"
    headers = {"Authorization": "Bearer " + ENV["GH_TOKEN"]}
    data = request(f"{url}/releases/tags/{TAG}", headers, missing_ok=True)
    if data is None:
        refs = json.loads(request(f"{url}/git/matching-refs/tags/{TAG}", headers))
        require(not any(ref["ref"] == "refs/tags/" + TAG for ref in refs),
                f"{TAG} already exists without a public release. Check for drafts.")
        return None, {}
    release = json.loads(data)
    require(release["tag_name"] == TAG and not release["draft"], "Unexpected GitHub release")
    assets = {}
    page = 1
    while True:
        batch = json.loads(request(
            f"{url}/releases/{release['id']}/assets?per_page=100&page={page}", headers))
        for asset in batch:
            require(asset["state"] == "uploaded", "Check incomplete GitHub release assets")
            assets[asset["name"]] = asset.get("digest") or ""
        if len(batch) < 100:
            return release, assets
        page += 1


def curseforge_files():
    project = PUBLISH["curseforge"]["project_id"]
    key = ENV.get("CURSEFORGE_API_KEY")
    require(key, "Set CURSEFORGE_API_KEY for read access to CurseForge")
    files = {}
    index = 0
    while True:
        url = f"https://api.curseforge.com/v1/mods/{project}/files?index={index}&pageSize=50"
        page = json.loads(request(url, {"x-api-key": key}))
        require(page["pagination"]["index"] == index, "Unexpected CurseForge page")
        for file in page["data"]:
            sha = next((h["value"] for h in file["hashes"] if h["algo"] == 1), "")
            files[file["fileName"]] = "sha1:" + sha if sha else ""
        index += len(page["data"])
        if index >= page["pagination"]["totalCount"]:
            return files
        require(page["data"] and index < 10000, "Incomplete CurseForge inventory")


def maven_base(name):
    repo = "https://maven.pkg.github.com/" + REPO.lower() if MAVEN == "github" else MAVEN.rstrip("/")
    artifact = f"{MOD['id']}-{name}"
    return f"{repo}/{MOD['group'].replace('.', '/')}/{artifact}/{VERSION}/{artifact}-{VERSION}"


def maven_inventory(items):
    user, password = ENV.get("MAVEN_READ_USER"), ENV.get("MAVEN_READ_PASSWORD")
    if MAVEN == "github":
        user, password = ENV["GITHUB_ACTOR"], ENV["GH_TOKEN"]
    require(bool(user) == bool(password), "Incomplete Maven read credentials")
    headers = {}
    if user:
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        headers["Authorization"] = "Basic " + token
    result = {}
    for name, path, *_ in items:
        base = maven_base(name)
        jar = request(base + ".jar", headers, missing_ok=True)
        pom = request(base + ".pom", headers, missing_ok=True)
        require((jar is None) == (pom is None), f"Incomplete Maven artifact at {base}")
        if jar is not None:
            require(jar.startswith(b"PK") and b"<project" in pom, f"Unexpected response at {base}")
            result[path.name] = "sha256:" + digest(jar)
    return result


def modrinth_files(items):
    project = PUBLISH["modrinth"]["project_id"]
    token = ENV.get("MODRINTH_READ_TOKEN")
    versions = json.loads(request(f"{MODRINTH}/project/{project}/version",
                                  {"Authorization": token} if token else {}))
    files = {}
    for version in versions:
        for name, path, *_ in items:
            for file in version["files"]:
                if file["filename"] == path.name or (
                    version["version_number"] == f"{VERSION}+{name}" and file["primary"]
                ):
                    files[path.name] = "sha512:" + file["hashes"]["sha512"]
    return files


def inventory():
    items = variants()
    uploads, existing = {}, {}
    for dest in DESTINATIONS:
        release = None
        if dest == "github":
            release, found = github_release()
        elif dest == "modrinth":
            found = modrinth_files(items)
        elif dest == "curseforge":
            found = curseforge_files()
        else:
            found = maven_inventory(items)
        uploads[dest] = [name for name, path, *_ in items if path.name not in found]
        existing[dest] = {name: found[path.name] for name, path, *_ in items if path.name in found}
        if release and uploads[dest]:
            require(not release.get("immutable"), f"GitHub release {TAG} is immutable")
            require(release["prerelease"] == (CHANNEL != "release"), "GitHub release type mismatch")
    needed = {name for names in uploads.values() for name in names}
    tests = [name for name, *_ in items if OPTIONS["mode"] == "selected" or name in needed]
    return dict(uploads=uploads, existing=existing, tests=tests,
                count=sum(len(names) for names in uploads.values()))


def plan():
    data = inventory()
    summary(f"## {TAG} · {OPTIONS['mode']}\n")
    summary("| Variant | " + " | ".join(DESTINATIONS) + " | Server test |")
    summary("|---" * (len(DESTINATIONS) + 2) + "|")
    for name, *_ in variants():
        states = ["Upload" if name in data["uploads"][d] else "Present" for d in DESTINATIONS]
        states.append("Yes" if name in data["tests"] else "No")
        summary(f"| {name} | " + " | ".join(states) + " |")
    summary(f"\n{len(data['tests'])} server tests · {data['count']} planned JAR uploads")
    if not data["tests"]:
        summary("\nAll selected files are present. Skipping build and publication.")
    with open(ENV["GITHUB_OUTPUT"], "a") as out:
        print("plan=" + json.dumps(data, separators=(",", ":")), file=out)
        print("needed=" + str(bool(data["tests"])).lower(), file=out)


def check_existing(data, items):
    for name, path, *_ in items:
        for dest, hashes in data["existing"].items():
            if hashes.get(name):
                algo, expected = hashes[name].split(":", 1)
                require(algo in ("sha1", "sha256", "sha512"), "Unsupported remote digest")
                if hashlib.new(algo, path.read_bytes()).hexdigest() != expected.lower():
                    print(f"::warning::{dest} has different bytes for {name}. Keeping the existing file.")


def files(package, data):
    tests = set(data["tests"])
    result = [item for item in variants() if item[0] in tests]
    require(result and len(result) == len(tests), "Invalid release test plan")
    if package:
        runtime = json.loads((ROOT.parent / "runtime-plan.json").read_text())
        require(tests == {f"{loader}-{mc}" for loader, mc in runtime["targets"]},
                "Server tests differ from release selection")
        ROOT.mkdir()
        for _, path, *_ in result:
            shutil.copyfile(ROOT.parent / "runtime-jars" / path.name, path)
        check_existing(data, result)
    require(set(ROOT.glob("*.jar")) == {item[1] for item in result}, "Unexpected release files")
    return result


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(items):
    return "".join(
        f"{digest(path.read_bytes())}  {path.name}\n" for _, path, *_ in items
    ).encode()


def package(items, checksums, data):
    (ROOT / "SHA256SUMS").write_bytes(checksums)
    with open(ENV["GITHUB_OUTPUT"], "a") as out:
        print(f"manifest_hash={digest(checksums)}", file=out)
        print(f"bundle=tested-jars-{ENV['GITHUB_RUN_ATTEMPT']}", file=out)
    mode = "Dry run" if DRY else "Ready for publication"
    summary(f"## {mode} · {TAG} ({CHANNEL})\n")
    for dest in DESTINATIONS:
        target = PUBLISH[dest].get("project_id", MAVEN if dest == "maven" else REPO)
        summary(f"- {dest} · `{target}`")
    summary("")
    summary("| Tested file | Minecraft | Fabric API | Upload to |\n|---|---|---|---|")
    for name, path, _, releases, api in items:
        selected = ", ".join(d for d in DESTINATIONS if name in data["uploads"][d]) or "—"
        summary(
            f"| {path.name} | {', '.join(releases)} | {'required' if api else '—'} | {selected} |"
        )
    summary("\n### Release notes\n\n" + changelog())


def verify_uploads(data, items):
    fresh = inventory()
    check_existing(fresh, items)
    with open(ENV["GITHUB_ENV"], "a") as out:
        for dest, names in fresh["uploads"].items():
            require(set(names) <= set(data["uploads"][dest]), f"{dest} inventory changed. Run again.")
            if not names:
                continue
            if dest != "github" and not (dest == "maven" and MAVEN == "github"):
                require(ENV.get("HAS_" + dest.upper()) == "true", f"Missing credentials for {dest}")
            print(f"UPLOAD_{dest.upper()}=true", file=out)
    (ROOT.parent / "verified-uploads.json").write_text(json.dumps(fresh["uploads"]))


def github(items):
    release, assets = github_release()
    paths = [str(path) for _, path, *_ in items]
    require(not any(path.name in assets for _, path, *_ in items), "GitHub assets changed. Retry.")
    sha = ENV["GITHUB_SHA"]
    if release:
        require(not release.get("immutable"), "GitHub release is immutable")
        args = ["gh", "release", "upload", TAG]
    else:
        args = ["gh", "release", "create", TAG, "--target", sha, "--title",
                f"{MOD['name']} {VERSION}", "--notes-file", "-"]
        if CHANNEL != "release":
            args.append("--prerelease")
    # Keep an append-only checksum record pointing back to the actual build commit.
    sums = ROOT / f"SHA256SUMS-{sha}-{ENV['GITHUB_RUN_ID']}-{ENV['GITHUB_RUN_ATTEMPT']}"
    sums.write_bytes(manifest(items))
    subprocess.run(args + paths + [str(sums)], input=None if release else changelog(),
                   text=True, check=True)
    summary(f"- [GitHub {TAG}](https://github.com/{REPO}/releases/tag/{TAG}) · {sha}")


# Never forward upload credentials through redirects.
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, headers, body=None, missing_ok=False):
    headers = {**headers, "User-Agent": f"{REPO}/release (https://github.com/{REPO})"}
    try:
        with build_opener(NoRedirect).open(
            Request(url, body, headers), timeout=120
        ) as response:
            return response.read()
    except HTTPError as error:
        if missing_ok and error.code == 404:
            return None
        sys.exit(
            f"HTTP {error.code} for {url}. Check the destination and previous uploads."
        )


def upload(url, auth, field, metadata, path):
    boundary = uuid.uuid4().hex
    start = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"\r\n'
        "Content-Type: application/json\r\n\r\n"
        + json.dumps(metadata)
        + f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"'
        "\r\nContent-Type: application/java-archive\r\n\r\n"
    )
    data = start.encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    return json.loads(
        request(
            url,
            {**auth, "Content-Type": f"multipart/form-data; boundary={boundary}"},
            data,
        )
    )


def modrinth(name, path, label, releases, api):
    project = PUBLISH["modrinth"]["project_id"]
    auth = {"Authorization": ENV["MODRINTH_TOKEN"]}
    sha = hashlib.sha512(path.read_bytes()).hexdigest()
    existing = request(
        f"{MODRINTH}/version_file/{sha}?algorithm=sha512", auth, missing_ok=True
    )
    if existing:
        version = json.loads(existing)
        require(
            version["project_id"] == project
            and version["version_number"] == f"{VERSION}+{name}",
            "This file already belongs to another Modrinth release",
        )
    else:
        versions = json.loads(request(f"{MODRINTH}/project/{project}/version", auth))
        require(
            not any(v["version_number"] == f"{VERSION}+{name}" for v in versions),
            f"Modrinth version {VERSION}+{name} already exists with different content",
        )
        metadata = {
            "project_id": project,
            "name": f"{MOD['name']} {VERSION} ({name})",
            "version_number": f"{VERSION}+{name}",
            "version_type": CHANNEL,
            "game_versions": releases,
            "loaders": [label.lower()],
            "changelog": changelog(),
            "dependencies": [{"project_id": "P7dR8mSH", "dependency_type": "required"}]
            if api
            else [],
            "file_parts": ["file"],
            "primary_file": "file",
            "featured": False,
        }
        version = upload(MODRINTH + "/version", auth, "data", metadata, path)
    summary(f"- [{name}](https://modrinth.com/mod/{project}/version/{version['id']})")


def curseforge(name, path, label, releases, api):
    project = PUBLISH["curseforge"]["project_id"]
    metadata = {
        "displayName": f"{MOD['name']} {VERSION} ({name})",
        "gameVersionNames": [label, *releases],
        "releaseType": CHANNEL,
        "changelog": changelog(),
        "changelogType": "markdown",
    }
    if api:
        metadata["relations"] = {
            "projects": [{"slug": "fabric-api", "type": "requiredDependency"}]
        }
    result = upload(
        f"https://minecraft.curseforge.com/api/projects/{project}/upload-file",
        {"X-Api-Token": ENV["CURSEFORGE_TOKEN"]},
        "metadata",
        metadata,
        path,
    )
    summary(
        f"- [{name}](https://www.curseforge.com/projects/{project}/files/{result['id']})"
    )


def maven(name, path, *_):
    group = MOD["group"]
    artifact = f"{MOD['id']}-{name}"
    repo = MAVEN.rstrip("/")
    env = os.environ.copy()
    if MAVEN == "github":
        repo = "https://maven.pkg.github.com/" + REPO.lower()
        env.update(MAVEN_USER=ENV["GITHUB_ACTOR"], MAVEN_PASSWORD=ENV["GH_TOKEN"])
    auth = base64.b64encode(
        f"{env['MAVEN_USER']}:{env['MAVEN_PASSWORD']}".encode()
    ).decode()
    base = maven_base(name)
    headers = {"Authorization": "Basic " + auth}
    existing = request(base + ".jar", headers, missing_ok=True)
    if existing is not None:
        require(
            existing == path.read_bytes() and request(base + ".pom", headers),
            f"Conflicting or incomplete Maven artifact at {base}",
        )
    else:
        with tempfile.TemporaryDirectory() as work:
            settings = Path(work) / "settings.xml"
            settings.write_text(
                "<settings><servers><server><id>release</id>"
                "<username>${env.MAVEN_USER}</username>"
                "<password>${env.MAVEN_PASSWORD}</password>"
                "</server></servers></settings>"
            )
            subprocess.run(
                [
                    "mvn",
                    "-B",
                    "-ntp",
                    "-s",
                    str(settings),
                    "org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file",
                    "-DrepositoryId=release",
                    f"-Durl={repo}",
                    f"-Dfile={path}",
                    f"-DgroupId={group}",
                    f"-DartifactId={artifact}",
                    f"-Dversion={VERSION}",
                    "-Dpackaging=jar",
                    "-DgeneratePom=true",
                ],
                cwd=work,
                env=env,
                check=True,
            )
    summary(f"- [{group}:{artifact}:{VERSION}]({base}.jar)")


def main(action):
    validate()
    if action == "plan":
        plan()
        return
    data = json.loads(ENV["RELEASE_PLAN"])
    items = files(action == "package", data)
    checksums = manifest(items)
    if action == "package":
        package(items, checksums, data)
        return
    require(not DRY, "Publishing blocked in dry run")
    require(
        digest(checksums) == ENV["MANIFEST_HASH"]
        and checksums == (ROOT / "SHA256SUMS").read_bytes(),
        "Release bundle integrity check failed",
    )
    if action == "verify":
        verify_uploads(data, items)
        return
    require(action in DESTINATIONS, "Destination not selected")
    names = json.loads((ROOT.parent / "verified-uploads.json").read_text())[action]
    items = [item for item in items if item[0] in names]
    require(len(items) == len(names) and set(names) <= set(data["uploads"][action]),
            "Unplanned upload")
    summary(f"### {action} · {TAG}\n")
    if action == "github":
        github(items)
        return
    publish = {"modrinth": modrinth, "curseforge": curseforge, "maven": maven}[action]
    for item in items:
        print(f"Processing {item[0]}", flush=True)
        publish(*item)


if __name__ == "__main__":
    main(sys.argv[1])
