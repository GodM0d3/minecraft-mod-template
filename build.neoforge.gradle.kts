import dev.kikugie.stonecutter.controller.task.StonecutterTaskMutexService

plugins {
    id("net.neoforged.moddev") version "2.0.148"
}

version = "${sc.properties["mod.version"]}+${sc.current.version}"
base.archivesName = "${sc.properties["mod.id"]}-neoforge"

val requiredJava = when {
    sc.current.parsed >= "26.1" -> JavaVersion.VERSION_25
    sc.current.parsed >= "1.20.5" -> JavaVersion.VERSION_21
    sc.current.parsed >= "1.18" -> JavaVersion.VERSION_17
    sc.current.parsed >= "1.17" -> JavaVersion.VERSION_16
    else -> JavaVersion.VERSION_1_8
}

repositories {
    /**
     * Restricts dependency search of the given [groups] to the [maven URL][url],
     * improving the setup speed.
     */
    fun strictMaven(url: String, alias: String, vararg groups: String) = exclusiveContent {
        forRepository { maven(url) { name = alias } }
        filter { groups.forEach(::includeGroup) }
    }
    strictMaven("https://www.cursemaven.com", "CurseForge", "curse.maven")
    strictMaven("https://api.modrinth.com/maven", "Modrinth", "maven.modrinth")
}

dependencies {

}

neoForge {
    version = sc.properties["deps.neo_loader"]

    accessTransformers.from(
        sc.process(
            rootProject.file("src/main/resources/META-INF/neoforge.accesstransformer.cfg"),
            "build/processed-at.cfg"
        )
    )

    mods {
        register("template") {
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

java {
    withSourcesJar()
    targetCompatibility = requiredJava
    sourceCompatibility = requiredJava

    toolchain {
        vendor = JvmVendorSpec.ADOPTIUM
        languageVersion = JavaLanguageVersion.of(requiredJava.majorVersion)
    }
}

tasks {
    processResources {
        fun MutableMap<String, String>.register(key: String, value: String) {
            inputs.property(key, value)
            set(key, value)
        }

        val props = buildMap {
            register("id", sc.properties["mod.id"])
            register("name", sc.properties["mod.name"])
            register("version", sc.properties["mod.version"])
            register("minecraft", sc.properties["mod.mc_compat"])
            register(
                "icon_property",
                if (sc.current.parsed >= "26.2") "iconFile" else "logoFile"
            )
        }

        filesMatching("META-INF/neoforge.mods.toml") { expand(props) }
        
        filesMatching("META-INF/neoforge.accesstransformer.cfg") {
            name = "accesstransformer.cfg"
        }

        val mixinJava = "JAVA_${requiredJava.majorVersion}"
                filesMatching("*.mixins.json") {
            expand(
                "java" to mixinJava,
                "refmap" to ""
            )

            filter { line: String ->
                if (line.trim() == "\"refmap\": \"\",") {
                    null
                } else {
                    line
                }
            }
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

    // Includes the license file in the built mod
    withType<Jar> {
        val name = sc.properties["mod.id"]
        inputs.property("mod_id", name)
        from("../../LICENSE") { rename { "$it-$name" } }
    }

    register<Copy>("buildAndCollect") {
        group = "build"
        description = "Builds mod jars and copies results to `build/libs/{mod version}/`"

        inputs.property("version", sc.properties["mod.version"])
        from(jar.flatMap { it.archiveFile }, named<Jar>("sourcesJar").flatMap { it.archiveFile })
        into(rootProject.layout.buildDirectory.file("libs/${sc.properties["mod.version"]}"))
    }
}
