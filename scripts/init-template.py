"""Initialize a fresh Stonecutter template in place with Python 3.11+."""
import argparse
import json
from pathlib import Path
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
JAVA = Path("src/main/java")
RES = Path("src/main/resources")
CONFIG = Path("stonecutter.properties.toml")
KEYWORDS = set("""
abstract assert boolean break byte case catch char class const continue default do double
else enum extends final finally float for goto if implements import instanceof int interface
long native new package private protected public return short static strictfp super switch
synchronized this throw throws transient try void volatile while true false null _
""".split())


def check(ok, message):
    if not ok:
        raise ValueError(message)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", help="Display name")
    parser.add_argument("--id", help="Lowercase mod ID shared by all loaders")
    parser.add_argument("--package", help="Java package and initial Maven group")
    parser.add_argument("--prefix", help="Class name prefix, e.g. NoLightningFires")
    parser.add_argument("--author")
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--description")
    parser.add_argument("--license", help="New license identifier, requires --license-file")
    parser.add_argument("--license-file", type=Path, help="File containing the complete license")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without writing")
    args = parser.parse_args()
    interactive = not any((args.name, args.id, args.package, args.author, args.prefix))
    if interactive:
        args.name = input("Mod name: ").strip()
        args.id = input("Mod ID: ").strip()
        args.package = input("Java package: ").strip()
        args.author = input("Author: ").strip()
        args.version = input(f"Version [{args.version}]: ").strip() or args.version
    if not all((args.name, args.id, args.package, args.author)):
        parser.error("Provide --name, --id, --package and --author together")
    words = re.findall(r"[A-Za-z0-9]+", args.name)
    prefix = "".join(word[0].upper() + word[1:] for word in words)
    if interactive:
        args.prefix = input(f"Class prefix [{prefix}]: ").strip()
    args.prefix = args.prefix or prefix
    args.description = args.description or args.name
    return args


def validate(args):
    check(re.fullmatch(r"[a-z][a-z0-9_]{1,63}", args.id)
          and not re.fullmatch(r"con|aux|nul|prn|com[1-9]|lpt[1-9]", args.id)
          and args.id not in {"template", "minecraft", "forge", "neoforge", "fabricloader"},
          "Use a unique mod ID of 2–64 lowercase letters, digits or underscores starting with a letter")
    parts = args.package.split(".")
    check(len(parts) >= 2 and args.package != "com.example" and parts[0] != "java"
          and all(re.fullmatch(r"[a-z][a-z0-9_]*", p) and p not in KEYWORDS
                  and not re.fullmatch(r"con|aux|nul|prn|com[1-9]|lpt[1-9]", p) for p in parts),
          "Choose a lowercase Java package such as io.github.username.mymod")
    check(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", args.prefix) and args.prefix != "TemplateMod",
          "Choose a Java class prefix with --prefix")
    check(re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._+-]*", args.version)
          and ".." not in args.version and not args.version.endswith((".", ".lock")),
          "Invalid version")
    check(bool(args.license) == bool(args.license_file), "Set both --license and --license-file")
    for value in (args.name, args.author, args.description, args.license or "CC0-1.0"):
        check(value.strip() and value.isprintable() and not any(
            x in value for x in ('"', "\\", "${", "'" * 3)),
            "Unsupported character or empty value in mod metadata")


def plan(args):
    validate(args)
    changes = {}

    def update(source, replacements, target=None):
        source = Path(source)
        target = Path(target or source)
        for path in (source, target):
            full = ROOT / path
            check(full.resolve() == full.absolute(), f"Unexpected linked path: {path}")
        check(source == target or not (ROOT / target).exists(), f"Destination exists: {target}")
        old = (ROOT / source).read_bytes()
        text = old.decode("utf-8")
        for needle in replacements:
            check(needle in text, f"Expected {needle!r} in {source}. Use a fresh template.")
        # Single pass so inserted values never become replacement patterns.
        if replacements:
            pattern = "|".join(re.escape(key) for key in replacements)
            text = re.sub(pattern, lambda match: replacements[match[0]], text)
        changes[source] = (target, old, text.encode("utf-8"))

    mod = tomllib.loads((ROOT / CONFIG).read_text("utf-8"))["mod"]
    check(mod["id"] == "template", "Already initialized. Setup only runs on a fresh template.")
    values = dict(id=args.id, name=args.name, group=args.package, version=args.version,
                  authors=args.author, description=args.description,
                  mixin_config=args.id + ".mixins.json")
    if args.license_file:
        license_text = args.license_file.read_text("utf-8")
        check(license_text.strip(), "Empty license file")
        update("LICENSE", {(ROOT / "LICENSE").read_bytes().decode("utf-8"): license_text})
        values["license"] = args.license
    update(CONFIG, {f'mod.{key} = {json.dumps(mod[key], ensure_ascii=False)}':
                    f'mod.{key} = {json.dumps(value, ensure_ascii=False)}'
                    for key, value in values.items()})
    tomllib.loads(changes[CONFIG][2].decode())
    package_dir = JAVA.joinpath(*args.package.split("."))
    for suffix in ("Common", "Fabric", "Forge", "NeoForge"):
        replacements = {"package com.example;": f"package {args.package};", "TemplateMod": args.prefix}
        if suffix == "Common":
            replacements.update({'"template"': f'"{args.id}"', '"0.1.0"': f'"{args.version}"'})
        update(JAVA / "com/example" / f"TemplateMod{suffix}.java", replacements,
               package_dir / f"{args.prefix}{suffix}.java")
    update(RES / "fabric.mod.json", {"com.example.TemplateModFabric": f"{args.package}.{args.prefix}Fabric"})
    update(RES / "template.mixins.json", {"com.example.mixin": args.package + ".mixin"},
           RES / values["mixin_config"])
    update(RES / "template.ct", {}, RES / (args.id + ".ct"))
    update("gradle/common.gradle.kts", {"TemplateModFabric.java": args.prefix + "Fabric.java"})
    update("settings.gradle.kts", {'rootProject.name = "Template Multiloader"':
                                   f'rootProject.name = "{args.id}"'})
    update("CHANGELOG.md", {"## 0.1.0": "## " + args.version,
                            "- Initial template release.": "- Initial release."})
    readme = (ROOT / "README.md").read_bytes().decode("utf-8")
    intro, marker, _ = readme.partition("## Optional features")
    check(marker and intro.startswith("# Stonecutter Fabric, Forge & NeoForge template"),
          "Unexpected README. Use a fresh template.")
    heading = f"# {args.name}\n\n"
    if args.description != args.name:
        heading += args.description + "\n\n"
    update("README.md", {intro: heading})
    return changes


def apply(changes):
    # Finish validation before touching any source. Keep originals in memory for rollback.
    written = []
    try:
        for source, (target, original, content) in changes.items():
            dest = ROOT / target
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("wb" if source == target else "xb") as stream:
                written.append(source)
                stream.write(content)
        for source, (target, _, _) in changes.items():
            if source != target:
                (ROOT / source).unlink()
    except (OSError, KeyboardInterrupt):
        for source in reversed(written):
            target, original, _ = changes[source]
            (ROOT / source).write_bytes(original)
            if source != target:
                (ROOT / target).unlink(missing_ok=True)
        raise


def main():
    args = arguments()
    changes = plan(args)
    for source, (target, _, _) in changes.items():
        print(f"{source} -> {target}" if source != target else source)
    if args.dry_run:
        print("Preview only. No files changed.")
        return
    apply(changes)
    print(f"Initialized {args.name} ({args.id}) {args.version}. Review features and refresh Gradle.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, EOFError) as error:
        sys.exit(f"Setup failed: {error}")
