plugins {
    java
    alias(libs.plugins.forge)
    id("net.minecraftforge.renamer") version "1.1.2"
    id("net.minecraftforge.jarjar") version "0.2.3"
}

// Shared build configuration
extra["getProperty"] = { key: String -> sc.properties.getOrNull(key) }
extra["minecraftVersion"] = sc.current.version
extra["modLoader"] = sc.current.project.substringAfter('-')

val minimumLoader = sc.properties["deps.forge_loader"]
apply(from = rootProject.file("gradle/common.gradle.kts"))
@Suppress("UNCHECKED_CAST")
val features = extra["features"] as Map<String, Boolean>
fun enabledFeature(name: String) = features.getValue(name)
val useMixins = enabledFeature("mixins")
val useExtras = enabledFeature("mixinextras")
val mixinConfig = if (useMixins) sc.properties["mod.mixin_config"] else ""

minecraft {
    if (sc.current.parsed < "26.1") {
        mappings("official", sc.current.version)
    }

    if (enabledFeature("access_transformer")) {
        accessTransformers = files(
            sc.process(
                rootProject.file("src/main/resources/META-INF/forge.accesstransformer.cfg"),
                "build/processed-at.cfg"
            )
        )
    }

    runs {
        configureEach {
            workingDir.set(
                rootProject.layout.projectDirectory.dir(
                    "run/${sc.current.project}/${name}"
                )
            )

            // Modern Forge does not use the Renamer for Mixin registration.
            if (useMixins && sc.current.parsed >= "1.20.5") {
                args("--mixin.config=$mixinConfig")
            } else if (useExtras) {
                args("--mixin.config", "mixinextras.init.mixins.json")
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


// ============================================================
// Dependency reference
// ============================================================
//
// External Minecraft mods (Legacy, requires remapping):
// implementation(renamer.dependency("group:artifact:version"))
// compileOnly(renamer.dependency("group:artifact:version"))
// runtimeOnly(renamer.dependency("group:artifact:version"))
//
// External Minecraft mods (Modern, no remapping):
// implementation("group:artifact:version")
// compileOnly("group:artifact:version")
// runtimeOnly("group:artifact:version")
//
// Regular Java libraries:
// implementation("group:artifact:version")     // Compile + Runtime
// compileOnly("group:artifact:version")         // Compile only
// runtimeOnly("group:artifact:version")         // Runtime only
//
// Embedded dependencies (Jar-in-Jar):
// implementation("group:artifact:version")
// "jarJar"("group:artifact:version")
//
// Legacy Forge automatically receives JarJar dependencies
// through extraLibraries in the run configurations.
//
// Local JAR files (no automatic remapping):
// implementation(files("path/to/mod.jar"))
// implementation(files("path/to/library.jar"))
//
// Repository examples (Modern):
// implementation("maven.modrinth:PROJECT:VERSION")
// implementation("curse.maven:NAME-PROJECT_ID:FILE_ID")
//
// Repository examples (Legacy):
// implementation(renamer.dependency("maven.modrinth:PROJECT:VERSION"))
// implementation(renamer.dependency("curse.maven:NAME-PROJECT_ID:FILE_ID"))
//
// Annotation processors:
// annotationProcessor("group:artifact:version")

jarJar.register() {
    archiveClassifier = "all"
}

dependencies {
    implementation(
        minecraft.dependency(
            "net.minecraftforge:forge:${sc.current.version}-${minimumLoader}"
        )
    )

    if (useMixins && sc.current.parsed < "1.20.5") {
        annotationProcessor("org.spongepowered:mixin:0.8.7:processor")
    }
    if (useExtras && sc.current.parsed < "1.20.5") {
        // MixinExtras for legacy Forge
        val mixinExtrasVersion = sc.properties["deps.mixinextras"]

        compileOnly(
            "io.github.llamalad7:mixinextras-common:$mixinExtrasVersion"
        )

        annotationProcessor(
            "io.github.llamalad7:mixinextras-common:$mixinExtrasVersion"
        )

        implementation(
            "io.github.llamalad7:mixinextras-forge:$mixinExtrasVersion"
        )

        "jarJar"(
            "io.github.llamalad7:mixinextras-forge:$mixinExtrasVersion"
        )
    }
}

// Legacy Forge requires embedded libraries on the Minecraft classpath.
if (useExtras && sc.current.parsed < "1.20.5") {
    val mixinExtrasRuntime = configurations.detachedConfiguration(
        dependencies.create(
            "io.github.llamalad7:mixinextras-common:${sc.properties["deps.mixinextras"]}"
        )
    )

    minecraft.runs.configureEach {
        extraLibraries.from(configurations.named("jarJarClasspath"))
        extraLibraries.from(mixinExtrasRuntime)
    }
}

tasks {
    processResources {
        @Suppress("UNCHECKED_CAST")
        val props = (project.extra["modMetadata"] as Map<String, String>) + mapOf(
            "minecraft" to sc.properties["mod.mc_compat"],
            "loader" to "[${minimumLoader.substringBefore('.')},)",
            "forge" to "[$minimumLoader,)"
        )

        val showIcon = enabledFeature("icon")
        inputs.properties(props)

        // Forge mod metadata
        filesMatching("META-INF/forge.mods.toml") {
            expand(props)
            if (!showIcon) filter { line: String -> if (line.startsWith("logoFile")) null else line }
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
        if (useMixins) manifest {
            attributes["MixinConfigs"] = mixinConfig
        }
    }
}

// Legacy Forge SRG remapping
if (sc.current.parsed < "1.20.5") {
    if (useMixins) renamer.enableMixinRefmaps {
        config(mixinConfig)
    }

    renamer.mappings(minecraft.dependency.toSrg)

    renamer.classes("renameJar", tasks.named<Jar>("jarJar")) {
        if (useMixins) mappings(renamer.mixin.generatedMappings)
        archiveClassifier = "srg"
    }

    tasks.named("build") {
        dependsOn("renameJar")
    }
} else {
    tasks.named("build") {
        dependsOn("jarJar")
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
        tasks.named<Jar>("jarJar").flatMap { it.archiveFile }
    )
}

if (enabledFeature("sources_jar")) collectArtifacts.from(
    tasks.named<Jar>("sourcesJar").flatMap { it.archiveFile }
)
