package runtimetest;

import java.lang.instrument.Instrumentation;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

/** Read the running loader's registry without linking the mod or transforming classes. */
public final class ModProbe {
    public static void premain(String loader, Instrumentation instrumentation) {
        Thread probe = new Thread(() -> {
            try {
                // Python requests the check only after the server reports readiness.
                while (!Files.exists(Path.of("probe.request"))) {
                    Thread.sleep(100);
                }
                String id = Files.readString(Path.of("probe.request"));
                String version = lookup(instrumentation, loader, id);
                report("version " + version);
            } catch (Exception | LinkageError error) {
                error.printStackTrace();
                try {
                    report("error " + error);
                } catch (java.io.IOException writeError) {
                    writeError.printStackTrace();
                }
            }
        }, "runtime-mod-probe");
        probe.setDaemon(true);
        probe.start();
    }

    private static void report(String text) throws java.io.IOException {
        Path temp = Files.writeString(Path.of("probe.tmp"), text);
        Files.move(temp, Path.of("probe.result"));
    }

    private static String lookup(Instrumentation instrumentation, String loader, String id)
            throws ReflectiveOperationException {
        String registry = switch (loader) {
            case "fabric" -> "net.fabricmc.loader.api.FabricLoader";
            case "forge" -> "net.minecraftforge.fml.ModList";
            case "neoforge" -> "net.neoforged.fml.ModList";
            default -> throw new IllegalArgumentException(loader);
        };
        // The game uses its own class loader. Query the already loaded registry.
        for (Class<?> type : instrumentation.getAllLoadedClasses()) {
            if (!type.getName().equals(registry)) continue;
            boolean fabric = loader.equals("fabric");
            Method find = type.getMethod(fabric ? "getModContainer" : "getModContainerById", String.class);
            Object instance = Modifier.isStatic(find.getModifiers()) ? null
                    : type.getMethod(fabric ? "getInstance" : "get").invoke(null);
            Optional<?> entry = (Optional<?>) find.invoke(instance, id);
            if (entry.isEmpty()) continue;

            Class<?> container = Class.forName(type.getPackageName() + ".ModContainer",
                    false, type.getClassLoader());
            Method metadata = container.getMethod(fabric ? "getMetadata" : "getModInfo");
            Method version = metadata.getReturnType().getMethod("getVersion");
            Object value = version.invoke(metadata.invoke(entry.get()));
            return fabric ? (String) version.getReturnType().getMethod("getFriendlyString").invoke(value)
                    : value.toString();
        }
        throw new IllegalStateException(id + " not registered in " + registry);
    }
}
