"""Run dedicated server smoke tests on a Linux GitHub Actions runner."""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

TEMP = Path(os.environ["RUNNER_TEMP"])
PLAN = TEMP / "runtime-plan.json"
CONFIG = tomllib.loads(Path("stonecutter.properties.toml").read_text("utf-8"))
MOD = CONFIG["mod"]
FEATURES = CONFIG["features"]
PINS = {"fabric": "fabric_loader", "forge": "forge_loader", "neoforge": "neo_loader"}


def plan():
    timeout = int(os.environ["START_TIMEOUT"])
    if not 60 <= timeout <= 600:
        sys.exit("Startup timeout must be between 60 and 600 seconds")
    targets = [
        (loader, mc)
        for loader in PINS
        if os.environ["LOADER"] in ("all", loader)
        for mc in CONFIG.get(loader, {})
        if os.environ["MINECRAFT"].strip() in ("all", mc)
    ]
    if os.environ.get("RELEASE_PLAN"):
        requested = set(json.loads(os.environ["RELEASE_PLAN"])["tests"])
        targets = [(loader, mc) for loader, mc in targets if f"{loader}-{mc}" in requested]
        if len(targets) != len(requested):
            sys.exit("Unknown target in release plan")
    if not targets:
        sys.exit(
            "No matching loader and Minecraft version in stonecutter.properties.toml"
        )
    print(f"Selected {len(targets)} targets: {targets}")
    PLAN.write_text(json.dumps({"targets": targets, "timeout": timeout}))


def install(folder, env, loader, mc, version, deps):
    def download(url, name):
        subprocess.run(
            ["curl", "-fsSL", "--retry", "2", "--max-time", "120", "-o", name, url],
            cwd=folder,
            check=True,
            timeout=390,
        )

    mods = folder / "mods"
    mods.mkdir()
    stem = f"{MOD['id']}-{loader}-{MOD['version']}+{mc}"
    jars = [
        TEMP / "runtime-jars" / (stem + suffix)
        for suffix in (".jar", "-all.jar", "-all-srg.jar")
    ]
    (jar,) = [path for path in jars if path.is_file()]
    shutil.copyfile(jar, mods / jar.name)
    shutil.copyfile(TEMP / "mod-probe.jar", folder / "mod-probe.jar")
    probe = f"-javaagent:mod-probe.jar={loader}"

    if loader == "fabric":
        if FEATURES["fabric_api_modules"]:
            api = deps["fabric_api"]
            download(
                f"https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/{api}/"
                f"fabric-api-{api}.jar",
                "mods/fabric-api.jar",
            )
        download(
            f"https://meta.fabricmc.net/v2/versions/loader/{mc}/{version}/1.1.2/server/jar",
            "server.jar",
        )
        return ["java", "-Xmx2G", probe, "-jar", "server.jar", "nogui"]

    if loader == "forge":
        coord = f"{mc}-{version}"
        url = f"https://maven.minecraftforge.net/net/minecraftforge/forge/{coord}/forge-{coord}"
    else:
        url = f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{version}/neoforge-{version}"
    download(url + "-installer.jar", "installer.jar")
    with (folder / "install.log").open("wb") as log:
        subprocess.run(
            ["java", "-jar", "installer.jar", "--installServer"],
            cwd=folder,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=480,
            check=True,
        )
    (folder / "user_jvm_args.txt").write_text(f"-Xmx2G\n{probe}\n")
    return ["bash", "run.sh", "nogui"]


def check_registration(folder, process, loader):
    request = folder / "probe.request"
    result = folder / "probe.result"
    request.with_suffix(".id").write_text(MOD["id"], encoding="utf-8")
    request.with_suffix(".id").replace(request)
    deadline = time.monotonic() + 15
    while not result.is_file():
        if process.poll() is not None:
            raise RuntimeError("Server exited during the loader registry check")
        if time.monotonic() >= deadline:
            raise TimeoutError(f"{loader} registry probe did not respond")
        time.sleep(0.1)
    reply = result.read_text(encoding="utf-8")
    if reply != f"version {MOD['version']}":
        raise RuntimeError(
            f"Expected {MOD['id']} {MOD['version']} in {loader} registry, got {reply}"
        )
    print(f"Verified {MOD['id']} {MOD['version']} in {loader} registry", flush=True)


def start(folder, env, command, timeout, loader):
    (folder / "eula.txt").write_text("eula=true\n")
    (folder / "server.properties").write_text(
        "server-ip=127.0.0.1\nview-distance=3\nsimulation-distance=3\nlevel-type=minecraft:flat\n"
    )
    console = folder / "console.log"
    with console.open("wb") as log, console.open("r", errors="replace") as reader:
        process = subprocess.Popen(
            command,
            cwd=folder,
            env=env,
            stdin=subprocess.PIPE,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            deadline = time.monotonic() + timeout
            output = ""
            while True:
                output += reader.read()
                if process.poll() is not None:
                    raise RuntimeError(
                        f"Exited before startup completed (code {process.returncode})"
                    )
                if re.search(r"Done \([0-9.,]+s\)!", output):
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Startup exceeded {timeout}s")
                time.sleep(1)
            try:
                check_registration(folder, process, loader)
            finally:
                process.communicate(b"stop\n", timeout=90)
            output += reader.read()
            if process.returncode or "Stopping server" not in output:
                raise RuntimeError(f"Unclean shutdown (code {process.returncode})")
        finally:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            process.stdin.close()

    if re.search(
        r"Mixin apply failed|MixinTransformerError|MixinApplyError|InvalidMixinException",
        output,
    ):
        raise RuntimeError("Mixin error in server log")
    if any((folder / "crash-reports").glob("*.txt")):
        raise RuntimeError("Server produced a crash report")


def run():
    if os.environ.get("ACCEPT_EULA") != "true":
        sys.exit("Explicit Minecraft EULA acceptance required")
    settings = json.loads(PLAN.read_text())
    failed = 0
    with (TEMP / "runtime-summary.md").open("w") as summary:
        print(
            "## Dedicated server smoke tests\n\n| Loader | Minecraft | Pin | Java | Result |\n"
            "|---|---|---|---|---|",
            file=summary,
            flush=True,
        )
        for loader, mc in settings["targets"]:
            deps = CONFIG[loader][mc]["deps"]
            version = deps[PINS[loader]]
            java = CONFIG[mc]["java"]["version"]
            print(
                f"::group::{loader} {version} / Minecraft {mc} / Java {java}",
                flush=True,
            )
            result = "Passed"
            with tempfile.TemporaryDirectory(dir=TEMP) as directory:
                folder = Path(directory)
                try:
                    home = os.environ[f"JAVA_HOME_{java}_X64"]
                    env = dict(
                        os.environ,
                        JAVA_HOME=home,
                        PATH=home + "/bin:" + os.environ["PATH"],
                    )
                    command = install(folder, env, loader, mc, version, deps)
                    start(folder, env, command, settings["timeout"], loader)
                except Exception as error:  # noqa: BLE001
                    failed += 1
                    result = "Failed"
                    print(f"::error::{loader} {mc}: {error}")
                    dest = TEMP / "runtime-failures" / f"{loader}-{mc}"
                    dest.mkdir(parents=True, exist_ok=True)
                    (dest / "failure.txt").write_text(str(error))
                    for path in folder.glob("*.log"):
                        shutil.copyfile(path, dest / path.name)
                    for name in ("logs", "crash-reports"):
                        if (folder / name).is_dir():
                            shutil.copytree(folder / name, dest / name)
            print(
                f"| {loader} | {mc} | {version} | {java} | {result} |",
                file=summary,
                flush=True,
            )
            print(result, "\n::endgroup::", flush=True)
    if failed:
        sys.exit(f"{failed} server test(s) failed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--plan"]:
        plan()
    else:
        run()
