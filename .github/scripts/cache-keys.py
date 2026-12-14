"""Generate loader-specific GitHub Actions cache keys using Python 3.11+."""

import hashlib
import json
import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMMON = (
    "gradle/wrapper/gradle-wrapper.properties",
    "gradle.properties",
    "gradle/common.gradle.kts",
    "settings.gradle.kts",
    "stonecutter.gradle.kts",
)
RESOURCES = {
    "fabric": "template.ct",
    "forge": "META-INF/forge.accesstransformer.cfg",
    "neoforge": "META-INF/neoforge.accesstransformer.cfg",
}


def cache_keys(root):
    config = tomllib.loads((root / "stonecutter.properties.toml").read_text("utf-8"))
    catalog = tomllib.loads((root / "gradle/libs.versions.toml").read_text("utf-8"))
    common = {path: (root / path).read_text("utf-8") for path in COMMON}
    for loader, resource in RESOURCES.items():
        features = config["features"]
        targets = config.get(loader, {})
        access = "class_tweaker" if loader == "fabric" else "access_transformer"
        enabled = features[access] and bool(targets)
        inputs = {
            "common": common,
            "build": (root / f"build.{loader}.gradle.kts").read_text("utf-8"),
            "access": (root / "src/main/resources" / resource).read_text("utf-8")
            if enabled
            else None,
            "mixins": features["mixins"],
            "mixinextras": features["mixinextras"],
            "targets": targets,
            "java": {version: config[version]["java"] for version in targets},
        }
        # The global Fabric loader and Loom versions live outside the target tables.
        if loader == "fabric" and targets:
            inputs["modules"] = features["fabric_api_modules"]
            inputs["loader"] = config["deps"]["fabric_loader"]
            inputs["loom"] = catalog["versions"]["loom"]
        elif loader in catalog["plugins"]:
            inputs["plugin"] = catalog["plugins"][loader]
        payload = json.dumps(inputs, sort_keys=True).encode()
        yield f"{loader}={hashlib.sha256(payload).hexdigest()}"


if __name__ == "__main__":
    keys = "\n".join(cache_keys(ROOT))
    print(keys)
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(keys, file=output)
