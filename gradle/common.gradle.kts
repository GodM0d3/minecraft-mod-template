import org.gradle.api.plugins.BasePluginExtension
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.bundling.Jar
import org.gradle.language.jvm.tasks.ProcessResources

// Shared project properties
@Suppress("UNCHECKED_CAST")
val getProperty = project.extra["getProperty"] as (String) -> String?

fun requiredProperty(key: String): String =
    requireNotNull(getProperty(key)) {
        "Missing required property: $key"
    }

val modId = requiredProperty("mod.id")
val modVersion = requiredProperty("mod.version")

val minecraftVersion = project.extra["minecraftVersion"].toString()
val modLoader = project.extra["modLoader"].toString()

val requiredJava = JavaVersion.toVersion(
    requiredProperty("java.version")
)

// Shared mod metadata
extra["modMetadata"] = listOf(
    "id",
    "name",
    "version",
    "description",
    "authors",
    "license",
    "homepage",
    "sources",
    "issues",
    "mixin_config"
).associateWith { requiredProperty("mod.$it") }

// Optional Mixin overrides
val mixinJavaOverride = getProperty("mixin.java")
val mixinRefmapOverride = getProperty("mixin.refmap")



// Project version
group = requiredProperty("mod.group")
version = "$modVersion+$minecraftVersion"

// Archive naming
extensions.configure<BasePluginExtension> {
    archivesName.set("$modId-$modLoader")
}

// Java configuration
extensions.configure<JavaPluginExtension> {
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

// Include the license in all JAR files
tasks.withType<Jar>().matching {
    it.name == "jar" || it.name == "sourcesJar"
}.configureEach {
    val licenseModId = modId
    val licenseFile = rootProject.file("LICENSE")

    inputs.property("mod_id", licenseModId)

    from(licenseFile) {
        rename { "$it-$licenseModId" }
    }
}

// Shared artifact collection
val collectArtifacts = project.files()

extra["collectArtifacts"] = collectArtifacts

rootProject.tasks.named<Copy>("buildAndCollect") {
    val versionDirectory = modVersion

    from(collectArtifacts) {
        into(versionDirectory)
        include("*.jar")
    }
}

// Shared Mixin resource processing
tasks.named<ProcessResources>("processResources") {
    val mixinJava =
        "JAVA_${mixinJavaOverride ?: requiredJava.majorVersion}"

    val mixinRefmap =
        mixinRefmapOverride ?: ""

        
    inputs.property("mixinJava", mixinJava)
    inputs.property("mixinRefmap", mixinRefmap)

    filesMatching("*.mixins.json") {
        expand(
            "java" to mixinJava,
            "refmap" to mixinRefmap
        )

        if (mixinRefmap.isEmpty()) {
            filter { line: String ->
                if (line.trim() == "\"refmap\": \"\",") null
                else line
            }
        }
    }
}