import org.gradle.api.plugins.BasePluginExtension
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.bundling.Jar
import org.gradle.language.jvm.tasks.ProcessResources

// Shared project properties
val modId = project.extra["modId"].toString()
val modVersion = project.extra["modVersion"].toString()
val minecraftVersion = project.extra["minecraftVersion"].toString()
val modLoader = project.extra["modLoader"].toString()

val requiredJava = JavaVersion.toVersion(
    requireNotNull(project.extra["javaVersion"]) {
        "Missing required property: javaVersion"
    }
)

// Project version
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
tasks.withType<Jar>().configureEach {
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
        "JAVA_${project.extra["mixinJava"] ?: requiredJava.majorVersion}"

    val mixinRefmap =
        project.extra["mixinRefmap"]?.toString() ?: ""

        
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