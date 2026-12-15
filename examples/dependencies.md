# Gradle dependencies

Add the relevant lines to the dependencies block of the matching loader script. Replace placeholders with actual coordinates.

## Fabric

```kotlin

// External Minecraft mods:
modImplementation("group:artifact:version")  // Compile + Runtime
modCompileOnly("group:artifact:version")      // Compile only
modRuntimeOnly("group:artifact:version")      // Runtime only

// Regular Java libraries:
implementation("group:artifact:version")     // Compile + Runtime
compileOnly("group:artifact:version")         // Compile only
runtimeOnly("group:artifact:version")         // Runtime only

// Embedded dependencies (Jar-in-Jar):
include(modImplementation("group:artifact:version")) // Mod
include(implementation("group:artifact:version"))    // Library

// Local JAR files:
modImplementation(files("path/to/mod.jar"))
implementation(files("path/to/library.jar"))

// Repository examples:
modImplementation("maven.modrinth:PROJECT:VERSION")
modImplementation("curse.maven:NAME-PROJECT_ID:FILE_ID")

// Fabric API:
// Set features.fabric_api_modules in stonecutter.properties.toml.
modImplementation("net.fabricmc.fabric-api:fabric-api:${sc.properties["deps.fabric_api"]}")

// Annotation processors:
annotationProcessor("group:artifact:version")

```

## Forge

```kotlin

// External Minecraft mods (Legacy, requires remapping):
implementation(renamer.dependency("group:artifact:version"))
compileOnly(renamer.dependency("group:artifact:version"))
runtimeOnly(renamer.dependency("group:artifact:version"))

// External Minecraft mods (Modern, no remapping):
implementation("group:artifact:version")
compileOnly("group:artifact:version")
runtimeOnly("group:artifact:version")

// Regular Java libraries:
implementation("group:artifact:version")     // Compile + Runtime
compileOnly("group:artifact:version")         // Compile only
runtimeOnly("group:artifact:version")         // Runtime only

// Embedded dependencies (Jar-in-Jar):
implementation("group:artifact:version")
"jarJar"("group:artifact:version")

// Legacy Forge automatically receives JarJar dependencies
// through extraLibraries in the run configurations.

// Local JAR files (no automatic remapping):
implementation(files("path/to/mod.jar"))
implementation(files("path/to/library.jar"))

// Repository examples (Modern):
implementation("maven.modrinth:PROJECT:VERSION")
implementation("curse.maven:NAME-PROJECT_ID:FILE_ID")

// Repository examples (Legacy):
implementation(renamer.dependency("maven.modrinth:PROJECT:VERSION"))
implementation(renamer.dependency("curse.maven:NAME-PROJECT_ID:FILE_ID"))

// Annotation processors:
annotationProcessor("group:artifact:version")

```

## NeoForge

```kotlin

// External Minecraft mods:
implementation("group:artifact:version")     // Compile + Runtime
compileOnly("group:artifact:version")         // Compile only
runtimeOnly("group:artifact:version")         // Runtime only

// Regular Java libraries:
implementation("group:artifact:version")     // Compile + Runtime
compileOnly("group:artifact:version")         // Compile only
runtimeOnly("group:artifact:version")         // Runtime only

// Additional runtime libraries (Minecraft <= 1.21.8):
add("additionalRuntimeClasspath", "group:artifact:version")

// Run-specific runtime libraries (Minecraft <= 1.21.8):
add("clientAdditionalRuntimeClasspath", "group:artifact:version")
add("serverAdditionalRuntimeClasspath", "group:artifact:version")

// Embedded dependencies (Jar-in-Jar):
implementation("group:artifact:version")
jarJar("group:artifact:version")
// Local JAR files:
implementation(files("path/to/mod.jar"))
implementation(files("path/to/library.jar"))

// Repository examples:
implementation("maven.modrinth:PROJECT:VERSION")
implementation("curse.maven:NAME-PROJECT_ID:FILE_ID")

// Annotation processors:
annotationProcessor("group:artifact:version")

```
