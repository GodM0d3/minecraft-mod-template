plugins {
    java
    id("net.minecraftforge.gradle") version "7.0.41"
    id("net.minecraftforge.renamer") version "1.1.2"
}

// Shared build configuration
extra["getProperty"] = { key: String -> sc.properties.getOrNull(key) }
extra["minecraftVersion"] = sc.current.version
extra["modLoader"] = sc.current.project.substringAfter('-')

apply(from = rootProject.file("gradle/common.gradle.kts"))
val mixinConfig = sc.properties["mod.mixin_config"]

minecraft {
    if (sc.current.parsed < "26.1") {
        mappings("official", sc.current.version)
    }

    accessTransformers = files(
        sc.process(
            rootProject.file("src/main/resources/META-INF/forge.accesstransformer.cfg"),
            "build/processed-at.cfg"
        )
    )

    runs {
        configureEach {
            workingDir.set(
                rootProject.layout.projectDirectory.dir(
                    "run/${sc.current.project}/${name}"
                )
            )

            // Modern Forge does not use the Renamer for Mixin registration.
            if (sc.current.parsed >= "1.20.5") {
                args("--mixin.config=$mixinConfig")
            }
        }

        register("client") {}

        register("server") {
            args("--nogui")
        }
    }
}

repositories {
    minecraft.mavenizer(this)
    maven(fg.forgeMaven)
    maven(fg.minecraftLibsMaven)
    mavenCentral()
}

dependencies {
    implementation(
        minecraft.dependency(
            "net.minecraftforge:forge:${sc.current.version}-${sc.properties["deps.forge_loader"]}"
        )
    )

    if (sc.current.parsed < "1.20.5") {
        annotationProcessor("org.spongepowered:mixin:0.8.7:processor")
    }
}


tasks {
    processResources {
        @Suppress("UNCHECKED_CAST")
        val props = (project.extra["modMetadata"] as Map<String, String>) + mapOf(
            "minecraft" to sc.properties["mod.mc_compat"],
            "loader" to sc.properties["mod.loader_compat"]
        )

        inputs.properties(props)

        // Forge mod metadata
        filesMatching("META-INF/forge.mods.toml") {
            expand(props)
            name = "mods.toml"
        }

        // Access Transformer
        filesMatching("META-INF/forge.accesstransformer.cfg") {
            name = "accesstransformer.cfg"
        }

        // Resource pack metadata
        val packFormat = sc.properties["mod.pack_format"]
        val legacyPack = sc.current.parsed < "1.21.9"

        inputs.property("pack_format", packFormat)
        inputs.property("legacy_pack", legacyPack)

        val packFile = if (legacyPack) {
            "pack.legacy.mcmeta"
        } else {
            "pack.modern.mcmeta"
        }

        filesMatching(packFile) {
            expand(
                "name" to props.getValue("name"),
                "pack_format" to packFormat
            )
            name = "pack.mcmeta"
        }

        exclude(
            if (legacyPack) {
                "pack.modern.mcmeta"
            } else {
                "pack.legacy.mcmeta"
            }
        )

        // Exclude resources belonging to other mod loaders
        exclude(
            "fabric.mod.json",
            "META-INF/neoforge.mods.toml",
            "META-INF/neoforge.accesstransformer.cfg",
            "*.ct",
            "*.classtweaker"
        )
    }

    jar {
        manifest {
            attributes["MixinConfigs"] = mixinConfig
        }
    }
}

// Legacy Forge SRG remapping
if (sc.current.parsed < "1.20.5") {
    renamer.enableMixinRefmaps {
        config(mixinConfig)
    }

    renamer.mappings(minecraft.dependency.toSrg)

    renamer.classes(tasks.named<Jar>("jar")) {
        mappings(renamer.mixin.generatedMappings)
        archiveClassifier = "srg"
    }

    tasks.named("build") {
        dependsOn("renameJar")
    }
}

// Register artifacts for the central collector
val collectArtifacts =
    extra["collectArtifacts"] as ConfigurableFileCollection

if (sc.current.parsed < "1.20.5") {
    val renamedJar = tasks.named("renameJar")

    collectArtifacts.from(renamedJar)
    collectArtifacts.builtBy(renamedJar)
} else {
    collectArtifacts.from(
        tasks.named<Jar>("jar").flatMap { it.archiveFile }
    )
}

collectArtifacts.from(
    tasks.named<Jar>("sourcesJar").flatMap { it.archiveFile }
)