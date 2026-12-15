"""Prepare and publish the exact production JARs from the runtime job."""

import base64
import hashlib
import json
import os
import re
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
ROOT = Path(ENV["RUNNER_TEMP"]) / "runtime-jars"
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
    if "github" in DESTINATIONS:
        require(
            not OPTIONS.get("variant"), "GitHub releases must include every variant"
        )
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
            releases = CONFIG[mc]["mod"]["mc_releases"]
            require(
                isinstance(releases, list) and mc in releases,
                f"Check mod.mc_releases for {mc}",
            )
            name = f"{loader}-{mc}"
            stem = f"{MOD['id']}-{loader}-{VERSION}+{mc}"
            api = loader == "fabric" and bool(CONFIG["features"]["fabric_api_modules"])
            result.append((name, stem, label, releases, api))
    require(
        result
        and (
            not OPTIONS.get("variant") or OPTIONS["variant"] in {v[0] for v in result}
        ),
        "Unknown variant or empty release",
    )
    return result


def files():
    jars = set(ROOT.glob("*.jar"))
    result = []
    for name, stem, label, releases, api in variants():
        matches = jars.intersection(
            ROOT / (stem + s) for s in (".jar", "-all.jar", "-all-srg.jar")
        )
        require(len(matches) == 1, f"Expected one tested JAR for {name}")
        path = matches.pop()
        jars.remove(path)
        result.append((name, path, label, releases, api))
    require(not jars, "Unexpected JARs in release bundle")
    return result


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(items):
    return "".join(
        f"{digest(path.read_bytes())}  {path.name}\n" for _, path, *_ in items
    ).encode()


def package(items, checksums):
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
    summary("| Tested file | Minecraft | Fabric API | Selected |\n|---|---|---|---|")
    for name, path, _, releases, api in items:
        selected = not OPTIONS.get("variant") or OPTIONS["variant"] == name
        summary(
            f"| {path.name} | {', '.join(releases)} | {'required' if api else '—'} | {selected} |"
        )
    summary("\n### Release notes\n\n" + changelog())


def verify_credentials():
    for dest in DESTINATIONS:
        if dest == "github" or (dest == "maven" and MAVEN == "github"):
            continue
        require(
            ENV.get("HAS_" + dest.upper()) == "true", f"Missing credentials for {dest}"
        )


def github(items):
    # gh creates the tag at the tested commit and aborts on an existing release.
    ref = subprocess.run(
        ["gh", "api", f"repos/{REPO}/git/matching-refs/tags/{TAG}"],
        check=True,
        capture_output=True,
    )
    require(
        not any(r["ref"] == "refs/tags/" + TAG for r in json.loads(ref.stdout)),
        f"Tag {TAG} already exists. Disable GitHub for external retries.",
    )
    args = [
        "gh",
        "release",
        "create",
        TAG,
        "--target",
        ENV["GITHUB_SHA"],
        "--title",
        f"{MOD['name']} {VERSION}",
        "--notes-file",
        "-",
    ]
    if CHANNEL != "release":
        args.append("--prerelease")
    args.extend(str(path) for _, path, *_ in items)
    args.append(str(ROOT / "SHA256SUMS"))
    subprocess.run(args, input=changelog(), text=True, check=True)
    summary(f"- [GitHub {TAG}](https://github.com/{REPO}/releases/tag/{TAG})")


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
    base = f"{repo}/{group.replace('.', '/')}/{artifact}/{VERSION}/{artifact}-{VERSION}"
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
    variants()
    if action == "plan":
        print(f"Preparing {TAG} for {', '.join(DESTINATIONS)}")
        return
    items = files()
    checksums = manifest(items)
    if action == "package":
        package(items, checksums)
        return
    require(not DRY, "Publishing blocked in dry run")
    require(
        digest(checksums) == ENV["MANIFEST_HASH"]
        and checksums == (ROOT / "SHA256SUMS").read_bytes(),
        "Release bundle integrity check failed",
    )
    if action == "verify":
        verify_credentials()
        return
    require(action in DESTINATIONS, "Destination not selected")
    summary(f"### {action} · {TAG}\n")
    if action == "github":
        github(items)
        return
    publish = {"modrinth": modrinth, "curseforge": curseforge, "maven": maven}[action]
    for item in items:
        if not OPTIONS.get("variant") or OPTIONS["variant"] == item[0]:
            print(f"Processing {item[0]}", flush=True)
            publish(*item)


if __name__ == "__main__":
    main(sys.argv[1])
