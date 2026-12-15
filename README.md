# Stonecutter Fabric, Forge & NeoForge template

## Start a new mod

Run the one-time setup in a fresh copy before opening Gradle. Use Python
3.11 or newer. No packages, network access or Git credentials are required.

```powershell
python scripts/init-template.py --dry-run
python scripts/init-template.py
```

For noninteractive setup, pass the values directly.

```powershell
python scripts/init-template.py --name "No Lightning Fires" --id nolightningfires --package io.github.username.nolightningfires --author Username --version 1.0.0
```

The script derives a Java class prefix from the display name. Override it with
`--prefix`. Use `--description` for the mod description. The initial Maven
group matches the Java package. The license stays CC0-1.0 unless you provide
both `--license` and `--license-file`. Review the changes before committing.
The setup leaves all Minecraft versions, loader targets and workflows in place.

## Optional features

Edit the global `[features]` table in `stonecutter.properties.toml`. The default
project contains shared initialization and three loader entrypoints. Fabric API,
Mixins, access changes and the icon are disabled. The [examples](examples/)
are reference files outside the source sets. For a minimal Mixin mod, use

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

Add your classes under the `mixin` package and list them in the JSON file named
by `mod.mixin_config` before enabling Mixins. Keep the Forge and NeoForge mod
classes for those targets. The Fabric entrypoint can be removed when disabled.

## Runtime smoke tests

After server startup a test-only Java agent queries the active loader for
the configured mod ID and version. This works without mod log messages or
a Fabric entrypoint. The probe runs outside the mods directory and stays
out of release artifacts. Missing registrations, version mismatches and
probe errors fail the target. Server readiness, shutdown, crash reports and
Mixin errors are checked separately. Registration does not prove gameplay behavior.

| Setting | Effect |
| --- | --- |
| `mixins` | Registers the configured mixin JSON. Disabling it excludes Java sources under `mixin/` and skips legacy refmap generation. |
| `mixinextras` | Requires mixins. Embeds MixinExtras on legacy Forge. Loaders may also provide it themselves. |
| `class_tweaker` | Enables Fabric's `<mod.id>.ct`. |
| `access_transformer` | Enables each Forge and NeoForge access transformer. |
| `fabric_entrypoint` | Registers the Fabric main initializer. |
| `fabric_api_modules` | Lists Fabric API module IDs for Gradle and the mod metadata. An empty list needs no Fabric API version. |
| `icon` | Packages and registers `icon.png`. |
| `sources_jar` | Generates a sources archive for each target and requires it in CI. |

After changing features, refresh Gradle. `buildAndCollect` synchronizes
`build/libs/<mod.version>/` with the current artifacts from all targets.
It removes stale files in that directory, including disabled sources JARs.
Keep manual files elsewhere. Other version directories are preserved.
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

## Releases

Use **Actions → Release → Run workflow**. A push never publishes a release.
Set `mod.version` in `stonecutter.properties.toml` and add a matching
`## 1.2.3` section to `CHANGELOG.md` without a leading v. Use a distinct
version for every alpha, beta and stable release, such as `1.2.3-beta.1`.

1. Select the destinations. Each selected destination must also be enabled
   under `[publishing.<destination>]`. Only GitHub is enabled by default.
2. Leave **Dry run** checked for the first run. Accept the Minecraft EULA
   only if you agree. Inspect the inventory summary and, if tests ran, the
   seven-day Actions artifact containing tested JARs and `SHA256SUMS`.
   Dry runs query the selected registries with read access and skip publishing.
3. Before publishing, replace the example mod ID and changelog. Configure the
   GitHub environment `release` under **Settings → Environments**. Restrict it
   to `main` and configure required reviewers if available. Without reviewers,
   publishing starts automatically after successful tests on a real run.
4. Dispatch again on `main`, uncheck **Dry run** and enter the exact version
   in `confirm_version`. This run tests its own commit. The publishing job
   verifies the checksums from that run and uploads the same files without
   rebuilding. GitHub creates tag `v<version>` and marks alpha/beta as prereleases.

### Selecting releases

| Minecraft | Loader | Mode | Result |
| --- | --- | --- | --- |
| `26.4` | `all` | `missing` | Add missing 26.4 files for every configured loader |
| `all` | `all` | `missing` | Fill every gap for the current mod version |
| `all` | `fabric` | `selected` | Test all Fabric targets and upload only missing files |

The default `missing` mode skips the build if all files are present. Otherwise
Gradle builds and validates the whole project. Only variants missing from at
least one selected destination start a server, once per variant. The
`selected` mode always tests the entire selection. Neither mode replaces files.
When adding ports to an existing GitHub release, keep the same mod version.
The tag and release notes stay unchanged. The checksum asset name records
the source commit for that batch. Immutable releases cannot be extended.

### Credentials

Store upload credentials as environment secrets in `release`. Never put
credentials in the TOML file. The inventory runs before environment approval.
Supply separate **repository secrets** for read access where needed.

- CurseForge requires `CURSEFORGE_API_KEY` for its REST file listing.
- Private Modrinth projects can use `MODRINTH_READ_TOKEN`.
- Private external Maven repositories need `MAVEN_READ_USER` and
  `MAVEN_READ_PASSWORD`. Use a read-only account.
- GitHub releases and GitHub Packages use the workflow token.

| Destination | TOML setting in addition to enabled | Credentials |
| --- | --- | --- |
| GitHub | None | Automatic workflow token |
| Modrinth | `project_id` (project ID, not slug) | `MODRINTH_TOKEN` with version creation and project read access |
| CurseForge | Numeric `project_id` as a string | `CURSEFORGE_TOKEN` (upload token) |
| GitHub Packages | Maven `repository = "github"` | Automatic workflow token |
| External Maven | HTTPS deployment URL in `repository` | `MAVEN_USERNAME` and `MAVEN_PASSWORD` with read and deploy access |

Modrinth and CurseForge use `mod.mc_releases` for supported Minecraft
versions and mark Fabric API as required when Fabric API modules are enabled.
Maven publishes one standalone JAR with a generated minimal POM per target
using `<mod.group>:<mod.id>-<loader>-<minecraft>:<mod.version>`. Set your
own group first. Repositories requiring signing or staging need extra setup.

Uploads run sequentially and stop on error. Earlier uploads remain published.
Before retrying in `missing` mode, check for draft releases and pending
moderation. Only files visible to the read APIs can be detected. Keep the
template's filenames for GitHub and CurseForge. Modrinth also recognizes
`<version>+<loader>-<minecraft>` and Maven uses the coordinates above.
If a tested file differs from an available remote checksum the workflow
warns and preserves the published file. Use a new version for code changes.

## Useful links
- [Stonecutter beginner's guide](https://stonecutter.kikugie.dev/wiki/start/): *spoiler: you* ***need*** *to understand how it works!*
- [Fabric Discord server](https://discord.gg/v6v4pMv): for mod development help.
- [Stonecutter Discord server](https://discord.kikugie.dev/): for Stonecutter and Gradle help.
- [How To Ask Questions - the guide](http://www.catb.org/esr/faqs/smart-questions.html): also in [video form](https://www.youtube.com/results?search_query=How+To+Ask+Questions+The+Smart+Way).
