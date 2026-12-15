# Stonecutter Fabric, Forge & NeoForge template

## Optional features

Edit the global `[features]` table in `stonecutter.properties.toml`. The checked-in
configuration enables all examples. For a minimal Mixin mod, replace that table with

```toml
[features]
mixins = true
mixinextras = false
class_tweaker = false
access_transformer = false
fabric_entrypoint = false
fabric_api_modules = []
icon = false
sources_jar = false
```

Keep the loader metadata and replace the example mixins with your own. Keep the
Forge and NeoForge mod classes for those targets. The Fabric entrypoint can be
removed when disabled. Delete `src/example` to remove the optional Fabric lifecycle
demo independently of the selected modules.

| Setting | Effect |
| --- | --- |
| `mixins` | Registers the configured mixin JSON. Disabling it excludes Java sources under `mixin/` and skips legacy refmap generation. |
| `mixinextras` | Requires mixins. Enables the example and embeds MixinExtras on legacy Forge. Loaders may also provide it themselves. |
| `class_tweaker` | Enables Fabric's `template.ct`. |
| `access_transformer` | Enables each Forge and NeoForge access transformer. |
| `fabric_entrypoint` | Registers the Fabric main initializer. |
| `fabric_api_modules` | Lists Fabric API module IDs for Gradle and the mod metadata. An empty list needs no Fabric API version. |
| `icon` | Packages and registers `icon.png`. |
| `sources_jar` | Generates a sources archive for each target and requires it in CI. |

After changing features, refresh Gradle and build into an empty collection directory.
The collector copies files and may retain old JARs from a previous configuration.
Run `./gradlew buildAndCollect` and then `python3 .github/scripts/validate-jars.py`
with Python 3.11 or newer. The validator checks the assembled archives without
starting Minecraft.

## Loader minimums

Edit one version in the matching target table in `stonecutter.properties.toml`.
Gradle builds against that version and writes the same lower bound into the
production JAR. For example, raising only `deps.neo_loader` under
`[neoforge."1.21.1"]` to `"21.1.268"` also sets the NeoForge range to
`[21.1.268,)`. The Minecraft range is configured independently.

| Target | Setting | Generated requirement |
| --- | --- | --- |
| Fabric | `deps.fabric_loader` | Fabric Loader at least this version |
| Fabric API | `deps.fabric_api` | Each selected module at least the version resolved by Loom |
| Forge | `deps.forge_loader` | Forge at least this version, JavaFML at least its major version |
| NeoForge | `deps.neo_loader` | NeoForge at least this version |

With an empty module list no Fabric API dependency is added. A new API or
library may itself require a newer loader. Check its requirements when changing
features. Test the packaged JAR on both the declared minimum and a recent
loader before publishing. The build and metadata checks alone cannot prove
runtime compatibility.

## Dependency updates

Dependabot checks on Mondays at 06:00 Europe/Berlin. It groups GitHub Actions
updates and proposes separate updates for the Gradle wrapper, Stonecutter,
Fabric Loom, ForgeGradle and NeoForge ModDev. Both Loom plugins share one
version in `gradle/libs.versions.toml`, which also defines the ForgeGradle and
ModDev plugin versions. Stonecutter stays in `settings.gradle.kts`.
Manage Minecraft, loader and Fabric API versions in `stonecutter.properties.toml`.
Review the CI results for all targets before merging each update.

## Useful links
- [Stonecutter beginner's guide](https://stonecutter.kikugie.dev/wiki/start/): *spoiler: you* ***need*** *to understand how it works!*
- [Fabric Discord server](https://discord.gg/v6v4pMv): for mod development help.
- [Stonecutter Discord server](https://discord.kikugie.dev/): for Stonecutter and Gradle help.
- [How To Ask Questions - the guide](http://www.catb.org/esr/faqs/smart-questions.html): also in [video form](https://www.youtube.com/results?search_query=How+To+Ask+Questions+The+Smart+Way).
