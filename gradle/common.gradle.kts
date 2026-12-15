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

val flags = listOf("mixins", "mixinextras", "class_tweaker", "access_transformer",
    "fabric_entrypoint", "icon", "sources_jar").associateWith {
    requiredProperty("features.$it").toBooleanStrictOrNull()
        ?: error("features.$it must be true or false")
}
extra["features"] = flags
val mixins = flags.getValue("mixins")
require(mixins || !flags.getValue("mixinextras")) {
    "features.mixinextras requires features.mixins"
}
fun checkResource(path: String) {
    require(rootProject.file("src/main/resources/$path").isFile) { "Missing resource: $path" }
}
if (mixins) checkResource(requiredProperty("mod.mixin_config"))
if (flags.getValue("icon")) checkResource("icon.png")
if (modLoader == "fabric") {
    if (flags.getValue("class_tweaker")) checkResource("$modId.ct")
} else if (flags.getValue("access_transformer")) {
    checkResource("META-INF/$modLoader.accesstransformer.cfg")
}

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
    "issues"
).associateWith { requiredProperty("mod.$it") } + mapOf(
    "minecraft" to requiredProperty("mod.mc_compat"),
    "mixin_config" to if (mixins) requiredProperty("mod.mixin_config") else ""
)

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
    if (flags.getValue("sources_jar")) withSourcesJar()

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
// Fabric supplies its remapped sources via Loom.
if (modLoader != "fabric" && flags.getValue("sources_jar")) {
    collectArtifacts.from(tasks.named<Jar>("sourcesJar").flatMap { it.archiveFile })
}

require(modVersion.matches(Regex("[A-Za-z0-9][A-Za-z0-9._+-]*"))) {
    "Invalid mod.version for the artifact directory: $modVersion"
}
val collectionDirectory = rootProject.layout.buildDirectory.dir("libs/$modVersion")
rootProject.tasks.named<Sync>("buildAndCollect") {
    // Scope Sync to this version so it cannot prune sibling releases.
    into(collectionDirectory)
    from(collectArtifacts) {
        include("*.jar")
    }
}

// Keep disabled features out of compilation and source archives.
val disabledSources = buildList {
    if (!mixins) add("**/mixin/**")
    if (!flags.getValue("fabric_entrypoint")) add("**/TemplateModFabric.java")
}
tasks.named<JavaCompile>("compileJava") { exclude(disabledSources) }
tasks.withType<Jar>().matching { it.name == "sourcesJar" }.configureEach {
    exclude(disabledSources)
}

// Shared Mixin resource processing
tasks.named<ProcessResources>("processResources") {
    inputs.properties(flags)
    if (!flags.getValue("icon")) exclude("icon.png")
    if (!flags.getValue("class_tweaker")) exclude("*.ct", "*.classtweaker", "*.accesswidener")
    if (!flags.getValue("access_transformer")) exclude("META-INF/*.accesstransformer.cfg")
    if (!mixins) {
        exclude("*.mixins.json")
        return@named
    }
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
