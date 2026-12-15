"""Validate buildAndCollect output against Stonecutter targets (Python 3.11+)."""
import argparse
import json
import os
import re
import shutil
import sys
import tomllib
import zipfile
import zlib
from email.parser import Parser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
METADATA = {
    "fabric": "fabric.mod.json",
    "forge": "META-INF/mods.toml",
    "neoforge": "META-INF/neoforge.mods.toml",
}
AT = "META-INF/accesstransformer.cfg"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_mod(jar, names, loader, target, mod, features, legacy_forge):
    def read(name):
        data = jar.read(name).decode("utf-8")
        require(data.strip(), f"Empty resource: {name}")
        require(not re.search(r"\$\{[^}]+\}", data), f"Unresolved placeholder in {name}")
        return data

    path = METADATA[loader]
    foreign = names.intersection(METADATA.values()) - {path}
    require(not foreign, f"Unexpected metadata: {sorted(foreign)}")
    require(any(n.endswith(".class") and jar.read(n).startswith(bytes.fromhex("cafebabe"))
                for n in names), "No compiled Java classes")
    tweaks = {n for n in names if n.endswith((".ct", ".classtweaker", ".accesswidener"))}
    require(("pack.mcmeta" in names) == (loader == "forge"), "Unexpected or missing pack.mcmeta")
    config = mod["mixin_config"] if features["mixins"] else None
    expected_mixins = [config] if config else []
    icon = None
    if loader == "fabric":
        info = json.loads(read(path))
        require(info["id"] == mod["id"], "Wrong Fabric id")
        require(AT not in names, "Unexpected access transformer")
        if features["class_tweaker"]:
            require(info["accessWidener"] in tweaks, "Missing class tweaker")
            read(info["accessWidener"])
        else:
            require(not tweaks and "accessWidener" not in info, "Unexpected class tweaker")
        main = info.get("entrypoints", {}).get("main", [])
        require(bool(main) == features["fabric_entrypoint"], "Wrong Fabric main entrypoint setting")
        for entry in main:
            name = entry if isinstance(entry, str) else entry["value"]
            require(name.split("::")[0].replace(".", "/") + ".class" in names, f"Missing entrypoint: {name}")
        minimum = target["deps"]["fabric_loader"]
        require(info["depends"].get("fabricloader") == f">={minimum}",
                f"Expected Fabric Loader >= {minimum}")
        modules = set(features["fabric_api_modules"])
        declared = {k for k in info["depends"] if k.startswith("fabric-")}
        require(declared == modules, f"Expected Fabric API modules {sorted(modules)}, got {sorted(declared)}")
        for module in modules:
            require(re.fullmatch(r">=[0-9][^ ]*", info["depends"][module]),
                    f"Missing minimum version for {module}")
        registered = info.get("mixins", [])
        icon = info.get("icon")
        minecraft = info["depends"]["minecraft"]
    else:
        require(not tweaks, f"Unexpected class tweaker: {sorted(tweaks)}")
        if features["access_transformer"]:
            read(AT)
        else:
            require(AT not in names, "Unexpected access transformer")
        data = tomllib.loads(read(path))
        info = data["mods"][0]
        icon = info.get("iconFile", info.get("logoFile"))
        require(info["modId"] == mod["id"], "Wrong modId")
        deps = data["dependencies"][mod["id"]]
        minecraft = next((d["versionRange"] for d in deps if d["modId"] == "minecraft"), None)
        minimum = target["deps"]["forge_loader" if loader == "forge" else "neo_loader"]
        versions = [d["versionRange"] for d in deps if d["modId"] == loader]
        require(versions == [f"[{minimum},)"], f"Expected {loader} >= {minimum}, got {versions}")
        if loader == "forge":
            require(data["loaderVersion"] == f"[{minimum.split('.')[0]},)", "Wrong JavaFML range")
            manifest = Parser().parsestr(read("META-INF/MANIFEST.MF"))
            registered = manifest.get("MixinConfigs", "").split(",") if "MixinConfigs" in manifest else []
            require("pack" in json.loads(read("pack.mcmeta")), "Missing pack metadata")
            extras = {n for n in names if n.startswith("META-INF/jarjar/mixinextras-forge-")}
            version = None
            if legacy_forge and features["mixinextras"]:
                version = target["deps"].get("mixinextras")
                require(version, "Legacy Forge needs deps.mixinextras when MixinExtras is enabled")
            expected = {f"META-INF/jarjar/mixinextras-forge-{version}.jar"} if version else set()
            require(extras == expected, f"Expected embedded MixinExtras {expected}, got {extras}")
        else:
            registered = [m["config"] for m in data.get("mixins", [])]

    require(registered == expected_mixins, f"Expected mixins {expected_mixins}, got {registered}")
    if features["icon"]:
        require(icon and jar.read(icon), "Missing icon")
    else:
        require(icon is None and "icon.png" not in names, "Unexpected icon")
    require(info["version"] == mod["version"], f"Expected mod version {mod['version']}")
    require(minecraft == target["mod"]["mc_compat"], f"Wrong Minecraft dependency: {minecraft}")
    if not config:
        require(not any(n.endswith((".mixins.json", ".refmap.json")) for n in names),
                "Unexpected mixin resources")
        return
    mixin = json.loads(read(config))
    package = mixin["package"]
    has_entries = False
    for side in ("mixins", "client", "server"):
        entries = mixin.get(side, [])
        require(isinstance(entries, list), f"Invalid {side} list")
        has_entries |= bool(entries)
        for entry in entries:
            cls = f"{package}.{entry}".replace(".", "/") + ".class"
            require(cls in names, f"Missing mixin class: {cls}")
    refmap = target.get("mixin", {}).get("refmap")
    require(mixin.get("refmap") == refmap, f"Unexpected refmap, expected {refmap}")
    if refmap:
        require(isinstance(json.loads(read(refmap)), dict), "Invalid refmap")
    if not has_entries:
        prefix = "::warning::" if os.environ.get("GITHUB_ACTIONS") == "true" else "WARNING: "
        print(f"{prefix}{Path(jar.filename).name}: Mixins enabled but {config} registers "
              "no classes in mixins, client or server.")


def validate(path, loader, target, mod, features, sources, legacy_forge):
    with zipfile.ZipFile(path) as jar:
        bad = jar.testzip()
        require(bad is None, f"CRC failure: {bad}")
        files = [item.filename for item in jar.infolist() if not item.is_dir()]
        names = set(files)
        require(len(files) == len(names), "Duplicate archive entries")
        require(jar.read("LICENSE-" + mod["id"]).strip(), "Empty license")
        if sources:
            require(any(n.endswith(".java") for n in names), "Missing Java sources")
        else:
            validate_mod(jar, names, loader, target, mod, features, legacy_forge)


def write_summary(path, config, variants, valid, errors):
    mod = config["mod"]
    lines = [f"**{mod['id']} {mod['version']}**", "",
             "| Minecraft | Java | Fabric | Forge | NeoForge |",
             "| --- | --- | --- | --- | --- |"]
    for mc in dict.fromkeys(mc for mc, _ in variants):
        row = [mc, str(config[mc]["java"]["version"])]
        for loader in METADATA:
            names = variants.get((mc, loader))
            if not names:
                row.append("—")
            else:
                row.append("✅" if all(n in valid for n in names) else "❌")
        lines.append("| " + " | ".join(row) + " |")

    lines.extend(["", "Each cell covers all required JARs for that target.", "",
                  "| Validated archives | Passed | Size |", "| --- | ---: | ---: |"])
    for index, label in enumerate(("Production", "Sources")):
        required = [names[index] for names in variants.values() if len(names) > index]
        passed = [valid[n] for n in required if n in valid]
        size = sum(jar.stat().st_size for jar in passed)
        count = f"{len(passed)}/{len(required)}" if required else "Disabled"
        lines.append(f"| {label} | {count} | {size / 1024:.1f} KiB |")
    if errors:
        lines.extend(["", f"### Validation errors ({len(errors)})", ""])
        for error in errors[:40]:
            lines.append("    " + " ".join(error.split())[:500])
        if len(errors) > 40:
            lines.extend(["", "See the job log for all errors."])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("libs", nargs="?", type=Path, default=ROOT / "build/libs")
    parser.add_argument("--summary", type=Path, help="Write a Markdown report")
    parser.add_argument("--stage", type=Path, help="Copy validated production JARs to a new directory")
    args = parser.parse_args()
    config = tomllib.loads((ROOT / "stonecutter.properties.toml").read_text("utf-8"))
    mod = config["mod"]
    features = config["features"]
    if features["mixinextras"] and not features["mixins"]:
        sys.exit("features.mixinextras requires features.mixins")
    folder = args.libs / mod["version"]
    variants = {}
    expected = {}
    for loader in METADATA:
        for mc, target in config.get(loader, {}).items():
            stem = f"{mod['id']}-{loader}-{mod['version']}+{mc}"
            legacy_forge = loader == "forge" and tuple(map(int, mc.split("."))) < (1, 20, 5)
            suffix = ""
            if loader == "forge":
                suffix = "-all-srg" if legacy_forge else "-all"
            names = [stem + suffix + ".jar"]
            if features["sources_jar"]:
                names.append(stem + "-sources.jar")
            variants[mc, loader] = names
            for index, name in enumerate(names):
                expected[name] = (loader, target, index == 1, legacy_forge)

    if not expected:
        sys.exit("No configured targets")
    errors = []
    valid = {}
    for path in sorted(folder.rglob("*.jar")):
        spec = expected.pop(path.name, None)
        if spec is None:
            valid.pop(path.name, None)
            errors.append(f"Unexpected or duplicate JAR: {path}")
            continue
        loader, target, source, legacy_forge = spec
        try:
            validate(path, loader, target, mod, features, source, legacy_forge)
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError,
                RuntimeError, zipfile.BadZipFile, zlib.error, EOFError) as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        print(f"OK {path.name}")
        valid[path.name] = path

    errors.extend(f"Missing JAR: {name}" for name in expected)
    production = [valid[names[0]] for names in variants.values() if names[0] in valid]
    print(f"Validated {len(production)} production JARs and {len(valid) - len(production)} sources JARs.")
    if args.summary:
        write_summary(args.summary, config, variants, valid, errors)
    if args.stage and not errors:
        args.stage.mkdir()
        for jar in production:
            shutil.copyfile(jar, args.stage / jar.name)
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
