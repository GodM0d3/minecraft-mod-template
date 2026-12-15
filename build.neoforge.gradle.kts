import dev.kikugie.stonecutter.controller.task.StonecutterTaskMutexService

plugins {
    alias(libs.plugins.neoforge)
}

// Shared build configuration
extra["getProperty"] = { key: String -> sc.properties.getOrNull(key) }
extra["minecraftVersion"] = sc.current.version
extra["modLoader"] = sc.current.project.substringAfter('-')

val minimumLoader = sc.properties["deps.neo_loader"]
apply(from = rootProject.file("gradle/common.gradle.kts"))
@Suppress("UNCHECKED_CAST")
val features = extra["features"] as Map<String, Boolean>
fun enabledFeature(name: String) = features.getValue(name)



neoForge {
    version = minimumLoader

    if (enabledFeature("access_transformer")) {
        accessTransformers.from(
            sc.process(
                rootProject.file("src/main/resources/META-INF/neoforge.accesstransformer.cfg"),
                "build/processed-at.cfg"
            )
        )
    }

    mods {
        register(sc.properties["mod.id"]) {
            sourceSet(sourceSets.main.get())
        }
    }

    runs {
        configureEach {
            gameDirectory = rootProject.file(
                "run/${sc.current.project}/${name}"
            )
        }

        register("client") {
            client()
        }

        register("server") {
            server()
        }
    }
}

// See examples/dependencies.md for dependency declarations.

dependencies {

}

tasks {
    processResources {
        @Suppress("UNCHECKED_CAST")
        val props = (project.extra["modMetadata"] as Map<String, String>) + mapOf(
            "neoforge" to "[$minimumLoader,)",
            "icon_property" to
                if (sc.current.parsed >= "26.2") "iconFile" else "logoFile"
        )

        val showIcon = enabledFeature("icon")
        val showMixins = enabledFeature("mixins")
        inputs.properties(props)

        filesMatching("META-INF/neoforge.mods.toml") {
            expand(props)
            if (!showIcon) filter { line: String ->
                if (line.startsWith("iconFile") || line.startsWith("logoFile")) null else line
            }
            if (!showMixins) filter { line: String ->
                if (line == "[[mixins]]" || line.startsWith("config = ")) null else line
            }
        }
        
        filesMatching("META-INF/neoforge.accesstransformer.cfg") {
            name = "accesstransformer.cfg"
        }

        exclude(
            "fabric.mod.json",
            "META-INF/forge.mods.toml",
            "META-INF/forge.accesstransformer.cfg",
            "*.ct",
            "*.classtweaker",
            "pack.legacy.mcmeta",
            "pack.modern.mcmeta"
        )
    }

    named("createMinecraftArtifacts") {
        dependsOn("stonecutterGenerate")
        usesService(StonecutterTaskMutexService.create(gradle, name))
    }

}

// Register artifacts for the central collector
val collectArtifacts =
    extra["collectArtifacts"] as ConfigurableFileCollection

collectArtifacts.from(
    tasks.named<Jar>("jar").flatMap { it.archiveFile }
)
