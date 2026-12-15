import dev.eav.tomlkt.Toml
import dev.eav.tomlkt.TomlLiteral
import dev.eav.tomlkt.TomlTable

pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
        maven("https://maven.fabricmc.net/") { name = "FabricMC" }
        maven("https://maven.neoforged.net/releases/") { name = "NeoForged" }
        maven("https://maven.kikugie.dev/releases") { name = "KikuGie Releases" }
        maven("https://maven.kikugie.dev/snapshots") { name = "KikuGie Snapshots" }
        maven("https://maven.minecraftforge.net/") { name = "MinecraftForge" }
    }
}

plugins {
    // Check the latest version on https://stonecutter.kikugie.dev/blog/changes/0.10
    id("dev.kikugie.stonecutter") version "0.10.1"

    // Used for cross-compat for 26.1+ and older versions (https://codeberg.org/KikuGie/loom-back-compat)
    id("dev.kikugie.loom-back-compat") version "0.4.3"

    // Sometimes it is needed to make Gradle run at all, so it doesn't hurt to have
    // (https://github.com/gradle/foojay-toolchains)
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

// Use Stonecutter's bundled TOML parser so Gradle sees the same targets as CI.
val config = Toml.parseToTomlTable(settingsDir.resolve("stonecutter.properties.toml").readText())
val loaderTables = listOf("fabric", "forge", "neoforge")
    .filter { it in config }
    .associateWith { config.getValue(it) as TomlTable }
val minecraftVersions = config.keys.filter { it.matches(Regex("""\d+(\.\d+)+""")) }
val modTargets = minecraftVersions.flatMap { mc ->
    val loaders = loaderTables.filterValues { mc in it }.keys
    require(loaders.isNotEmpty()) { "No loader configured for Minecraft $mc" }
    loaders.map { loader -> mc to loader }
}
for ((loader, table) in loaderTables) {
    for (mc in table.keys) {
        require(mc in minecraftVersions) { "Missing Minecraft table [\"$mc\"] for $loader" }
    }
}
val vcsTargets = modTargets.filter { (mc, loader) ->
    val target = loaderTables.getValue(loader).getValue(mc) as TomlTable
    (target["vcs"] as? TomlLiteral)?.content == "true"
}
require(vcsTargets.size == 1) { "Set vcs = true in exactly one loader table in stonecutter.properties.toml" }
val vcsProject = vcsTargets.single().let { (mc, loader) -> "$mc-$loader" }

stonecutter {
    create(rootProject) {
        for ((mc, loader) in modTargets) {
            version("$mc-$loader", mc).buildscript("build.$loader.gradle.kts")
        }
        vcsVersion = vcsProject
    }
}

rootProject.name = "Template Multiloader"
