"""Shared Stonecutter targets and artifact naming for CI (Python 3.11+)."""
import argparse
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Loader:
    label: str
    pin: str
    metadata: str
    access_file: str


LOADERS = {
    "fabric": Loader("Fabric", "fabric_loader", "fabric.mod.json", "{id}.ct"),
    "forge": Loader("Forge", "forge_loader", "META-INF/mods.toml", "META-INF/forge.accesstransformer.cfg"),
    "neoforge": Loader("NeoForge", "neo_loader", "META-INF/neoforge.mods.toml", "META-INF/neoforge.accesstransformer.cfg"),
}


def read_config(root=ROOT):
    with (root / "stonecutter.properties.toml").open("rb") as source:
        return tomllib.load(source)


@dataclass(frozen=True)
class Variant:
    loader: str
    minecraft: str
    java: int
    stem: str

    @property
    def name(self):
        return f"{self.loader}-{self.minecraft}"

    @property
    def legacy_forge(self):
        return self.loader == "forge" and tuple(map(int, self.minecraft.split("."))) < (1, 20, 5)

    @property
    def jar_name(self):
        suffix = ""
        if self.loader == "forge":
            suffix = "-all-srg" if self.legacy_forge else "-all"
        return self.stem + suffix + ".jar"

    @property
    def sources_name(self):
        return self.stem + "-sources.jar"


def select(config, loader="all", minecraft="all"):
    mod = config["mod"]
    for key in LOADERS:
        if loader not in ("all", key):
            continue
        for mc in config.get(key, {}):
            if minecraft.strip() in ("all", mc):
                stem = f"{mod['id']}-{key}-{mod['version']}+{mc}"
                yield Variant(key, mc, config[mc]["java"]["version"], stem)


def java_versions(config):
    build = config["build"]["java"]
    versions = {v.java for v in select(config)}
    if not versions or any(type(v) is not int or v < 17 for v in versions | {build}):
        raise SystemExit("Expected integer JDK versions >= 17 for Gradle and Minecraft")
    # setup-java uses the final JDK as the default for Gradle.
    return [*sorted(versions - {build}), build]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java-versions", action="store_true", required=True)
    parser.parse_args()
    versions = java_versions(read_config())
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("versions<<END", *versions, "END", sep="\n", file=out)
    print(*versions, sep="\n")
