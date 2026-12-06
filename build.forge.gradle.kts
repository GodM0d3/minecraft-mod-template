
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

    runs {
        configureEach {
            workingDir.convention(
                layout.projectDirectory.dir("run")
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

    val mixinJava = "JAVA_${requiredJava.majorVersion}"

    filesMatching("*.mixins.json") {
        expand("java" to mixinJava)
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
        "*.ct",
        "*.classtweaker"
    )
}


    withType<Jar> {
        val name = sc.properties["mod.id"]

        inputs.property("mod_id", name)
        from("../../LICENSE") {
            rename { "$it-$name" }
        }
    }
}


if (sc.current.parsed < "1.20.5") {
    renamer.classes(tasks.named<Jar>("jar")) {
        map.from(minecraft.dependency.toSrgFile)
        archiveClassifier = "srg"
    }

    tasks.named("build") {
        dependsOn("renameJar")
    }
}