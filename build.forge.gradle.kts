
plugins {
    java
    id("net.minecraftforge.gradle") version "7.0.41"
    id("net.minecraftforge.renamer") version "1.1.2"
}

version = "${sc.properties["mod.version"]}+${sc.current.version}"
base.archivesName = "${sc.properties["mod.id"]}-forge"

val requiredJava: JavaVersion = when {
    sc.current.parsed >= "26.1" -> JavaVersion.VERSION_25
    sc.current.parsed >= "1.20.5" -> JavaVersion.VERSION_21
    sc.current.parsed >= "1.18" -> JavaVersion.VERSION_17
    sc.current.parsed >= "1.17" -> JavaVersion.VERSION_16
    else -> JavaVersion.VERSION_1_8
}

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

java {
    withSourcesJar()

    targetCompatibility = requiredJava
    sourceCompatibility = requiredJava

    toolchain {
        vendor = JvmVendorSpec.ADOPTIUM
        languageVersion = JavaLanguageVersion.of(
            requiredJava.majorVersion
        )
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
        register("loader", sc.properties["mod.loader_compat"])
    }

    filesMatching("META-INF/forge.mods.toml") {
        expand(props)
        name = "mods.toml"
    }
    filesMatching("META-INF/forge.accesstransformer.cfg") {
        name = "accesstransformer.cfg"
    }
    val mixinJava = "JAVA_${requiredJava.majorVersion}"

    val mixinRefmap = if (sc.current.parsed < "1.20.5") {
        "main.refmap.json"
    } else {
        ""
    }

    inputs.property("mixinJava", mixinJava)
    inputs.property("mixinRefmap", mixinRefmap)

    filesMatching("*.mixins.json") {
        expand(
            "java" to mixinJava,
            "refmap" to mixinRefmap
        )
    }
    val packFormat = sc.properties["mod.pack_format"]

    inputs.property("pack_format", packFormat)

    filesMatching("pack.mcmeta") {
        expand(
            "name" to props.getValue("name"),
            "pack_format" to packFormat
        )
    }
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
        attributes["MixinConfigs"] = "template.mixins.json"
    }
}

    withType<Jar> {
        val name = sc.properties["mod.id"]

        inputs.property("mod_id", name)
        from("../../LICENSE") {
            rename { "$it-$name" }
        }
    }
    
    register<Copy>("buildAndCollect") {
    group = "build"
    description = "Builds mod jars and copies results to `build/libs/{mod version}/`"

    inputs.property("version", sc.properties["mod.version"])

    if (sc.current.parsed < "1.20.5") {
        dependsOn("renameJar")
        from(named("renameJar").map { it.outputs.files }) {
            include("*.jar")
        }
    } else {
        from(jar.flatMap { it.archiveFile })
    }

    from(named<Jar>("sourcesJar").flatMap { it.archiveFile })

    into(rootProject.layout.buildDirectory.file(
        "libs/${sc.properties["mod.version"]}"
    ))
}
}


if (sc.current.parsed < "1.20.5") {
    renamer.enableMixinRefmaps {
        config("template.mixins.json")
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