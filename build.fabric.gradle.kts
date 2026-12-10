plugins {
    // This plugin applies the correct loom variant based on the Minecraft version
    id("dev.kikugie.loom-back-compat")
}

// Shared build configuration
extra["getProperty"] = { key: String -> sc.properties.getOrNull(key) }
extra["minecraftVersion"] = sc.current.version
extra["modLoader"] = sc.current.project.substringAfter('-')

apply(from = rootProject.file("gradle/common.gradle.kts"))

// This can be used for publishing on Modrinth and Curseforge
val compatibleVersions: List<String> = sc.properties.rawOrNull("mod", "mc_releases")
    ?.asList().orEmpty().map { it.toString() }

// ============================================================
// Dependency reference
// ============================================================
//
// External Minecraft mods:
// modImplementation("group:artifact:version")  // Compile + Runtime
// modCompileOnly("group:artifact:version")      // Compile only
// modRuntimeOnly("group:artifact:version")      // Runtime only
//
// Regular Java libraries:
// implementation("group:artifact:version")     // Compile + Runtime
// compileOnly("group:artifact:version")         // Compile only
// runtimeOnly("group:artifact:version")         // Runtime only
//
// Embedded dependencies (Jar-in-Jar):
// include(modImplementation("group:artifact:version")) // Mod
// include(implementation("group:artifact:version"))    // Library
//
// Local JAR files:
// modImplementation(files("path/to/mod.jar"))
// implementation(files("path/to/library.jar"))
//
// Repository examples:
// modImplementation("maven.modrinth:PROJECT:VERSION")
// modImplementation("curse.maven:NAME-PROJECT_ID:FILE_ID")
//
// Fabric API:
// fapi("fabric-module-name")
// modImplementation("net.fabricmc.fabric-api:fabric-api:${sc.properties["deps.fabric_api"]}")
//
// Annotation processors:
// annotationProcessor("group:artifact:version")

dependencies {
    /**
     * Fetches only the required Fabric API modules to not waste time downloading all of them for each version.
     * @see <a href="https://github.com/FabricMC/fabric">List of Fabric API modules</a>
     */
    fun fapi(vararg modules: String) {
        for (it in modules) modImplementation(fabricApi.module(it, sc.properties["deps.fabric_api"]))
    }

    minecraft("com.mojang:minecraft:${sc.current.version}")
    // Applies Mojang Mappings on obfuscated versions
    loomx.applyMojangMappings()

    // Use `mod{dependency type}` even on 26.1+ - loom-back-compat converts them
    modImplementation("net.fabricmc:fabric-loader:${sc.properties["deps.fabric_loader"]}")
    fapi("fabric-lifecycle-events-v1", "fabric-resource-loader-v0", "fabric-content-registries-v0", "fabric-registry-sync-v0")
    }

loom {
    fabricModJsonPath = rootProject.file("src/main/resources/fabric.mod.json") // Useful for interface injection
    accessWidenerPath = sc.process(
        rootProject.file("src/main/resources/template.ct"),
        "build/processed.ct"
    )

    decompilerOptions.named("vineflower") {
        options.put("mark-corresponding-synthetics", "1") // Adds names to lambdas - useful for mixins
    }

    runConfigs.all {
        preferGradleTask = true
        generateRunConfig = true
        runDirectory = rootProject.file("run/${sc.current.project}/${name}")
        jvmArguments.add("-Dmixin.debug.export=true")
    }
}


tasks {
    processResources {
        @Suppress("UNCHECKED_CAST")
        val props = (project.extra["modMetadata"] as Map<String, String>) + mapOf(
            "minecraft" to sc.properties["mod.mc_compat"],
            "loader" to Regex("\\d+\\.\\d+")
                .find(sc.properties["deps.fabric_loader"])!!.value
        )

        inputs.properties(props)

        filesMatching("fabric.mod.json") {
            expand(props)
        }

        exclude(
            "META-INF/neoforge.mods.toml",
            "META-INF/forge.mods.toml",
            "META-INF/neoforge.accesstransformer.cfg",
            "META-INF/forge.accesstransformer.cfg",
            "pack.legacy.mcmeta",
            "pack.modern.mcmeta"
        )
    }

}
// Register artifacts for the central collector
val collectArtifacts =
    extra["collectArtifacts"] as ConfigurableFileCollection

collectArtifacts.from(
    loomx.modJar.flatMap { it.archiveFile },
    loomx.modSourcesJar.flatMap { it.archiveFile }
)