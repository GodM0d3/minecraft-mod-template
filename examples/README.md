# Reference examples

See [Gradle dependencies](dependencies.md) for loader-specific dependency declarations.

Gradle ignores this directory. You can remove it from an initialized mod.
To use an example, copy only the relevant code into `src/main`, adapt the
package and class names, and enable its features in `stonecutter.properties.toml`.
The examples use the template's original packages and Stonecutter directives.

| Example | How to use it |
| --- | --- |
| `ModLoaderAccess` | Copy the loader abstraction into the main Java package. |
| `ExampleMixin` and `MinecraftServerAccessor` | Copy both classes, enable `mixins` and register both in the mod's Mixin JSON. |
| `MixinExtrasTest` | Enable `mixins` and `mixinextras` and register the class in the Mixin JSON. |
| `ClassTweakerExample` | Enable `class_tweaker` and `fabric_entrypoint`, add `fabric-lifecycle-events-v1` to `fabric_api_modules`, and copy the access rule from `resources/template.ct`. Register the initializer in the Fabric main entrypoints. Guard the Java source with Stonecutter's Fabric condition if it is in the shared source tree. |
| Forge and NeoForge event handlers | Merge the relevant imports and listener into the existing loader class. Enable `access_transformer` and copy the matching rule from `resources/META-INF`. |

The Mixin JSON in this folder shows the complete set of three example classes.
Only register classes you actually copied. Keep the namespace header of your
own class tweaker file when copying access rules.
