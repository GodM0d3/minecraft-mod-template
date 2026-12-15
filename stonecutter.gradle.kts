plugins {
    alias(libs.plugins.loom) apply false
    alias(libs.plugins.loomRemap) apply false
}

stonecutter active "26.3-fabric"

// See https://stonecutter.kikugie.dev/wiki/config/params
stonecutter parameters {
    val (version, loader) = current.project.split('-', limit = 2)

    // Makes version- and loader-specific properties apply from `stoncutter.properties.toml`
    properties {
        tags(version, loader)
    }

    // Adds constants to Stonecutter comments (i.e. for `//? if fabric {...`)
    constants {
        match(loader, "fabric", "neoforge", "forge")
    }

    swaps["mod_id"] = "\"${properties["mod.id"]}\";"
    swaps["mod_version"] = "\"${properties["mod.version"]}\";"
    swaps["minecraft"] = "\"${current.version}\";"
    
    constants["release"] = properties["mod.id"] != "template"
    constants["access_test"] = properties["features.access_transformer"].toBoolean()
    targets["fapi"] = properties.getOrNull("deps.fabric_api") ?: "0"

    replacements {
        string(current.parsed >= "1.21.11") {
            replace("ResourceLocation", "Identifier")
        }

        string(current.parsed >= "26.1") {
            replace("classTweaker v1 named", "classTweaker v1 official")
        }
    }
}

// Collect production and sources JARs from all targets
tasks.register<Copy>("buildAndCollect") {
    group = "build"
    description = "Builds and collects mod JARs from all targets"

    into(layout.buildDirectory.dir("libs"))

    duplicatesStrategy = DuplicatesStrategy.FAIL
}

subprojects {
    // Shared repositories for external mod dependencies
    repositories {
        fun strictMaven(url: String, alias: String, vararg groups: String) = exclusiveContent {
            forRepository { maven(url) { name = alias } }
            filter { groups.forEach(::includeGroup) }
        }

        strictMaven("https://www.cursemaven.com", "CurseForge", "curse.maven")
        strictMaven("https://api.modrinth.com/maven", "Modrinth", "maven.modrinth")
    }

    val centralEula = rootProject.file("run/eula.txt")
    val serverEula = rootProject.file("run/${name}/server/eula.txt")

    tasks.matching { it.name == "runServer" }.configureEach {
        doFirst {
            // Create the central EULA if missing
            if (!centralEula.exists()) {
                centralEula.parentFile.mkdirs()
                centralEula.writeText(
                    "# https://aka.ms/MinecraftEULA\n" +
                    "eula=false\n"
                )
            }

            // Check EULA acceptance
            val properties = java.util.Properties()
            centralEula.inputStream().use { properties.load(it) }

            if (!properties.getProperty("eula", "false").equals("true", ignoreCase = true)) {
                throw GradleException(
                    "Minecraft EULA not accepted. " +
                    "Read https://aka.ms/MinecraftEULA " +
                    "and edit $centralEula if you agree."
                )
            }

            // Copy the central EULA to the server directory
            serverEula.parentFile.mkdirs()
            centralEula.copyTo(serverEula, overwrite = true)
        }
    }
}
