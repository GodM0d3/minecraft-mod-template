import dev.kikugie.stonecutter.controller.task.StonecutterTaskMutexService

plugins {
    id("net.neoforged.moddev") version "2.0.148"
}

// Shared build configuration
extra["modId"] = sc.properties["mod.id"]
extra["modVersion"] = sc.properties["mod.version"]
extra["minecraftVersion"] = sc.current.version
extra["modLoader"] = sc.current.project.substringAfter('-')
extra["javaVersion"] = sc.properties["java.version"]

apply(from = rootProject.file("gradle/common.gradle.kts"))

val requiredJava = JavaVersion.toVersion(sc.properties["java.version"])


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

    register<Copy>("buildAndCollect") {
        group = "build"
        description = "Builds mod jars and copies results to `build/libs/{mod version}/`"

        inputs.property("version", sc.properties["mod.version"])
        from(jar.flatMap { it.archiveFile }, named<Jar>("sourcesJar").flatMap { it.archiveFile })
        into(rootProject.layout.buildDirectory.file("libs/${sc.properties["mod.version"]}"))
    }
}
