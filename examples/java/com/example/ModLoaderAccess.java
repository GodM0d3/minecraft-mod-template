
package com.example;

// Similar to this you can implement loader-specific functionality
// in a way that works on any supported mod loader.
public sealed interface ModLoaderAccess {

    //? if fabric {
    ModLoaderAccess INSTANCE = new FabricLoaderAccess();
    //?}

    //? if neoforge {
    /*ModLoaderAccess INSTANCE = new NeoForgeLoaderAccess();
    *///?}

    //? if forge {
    /*ModLoaderAccess INSTANCE = new ForgeLoaderAccess();
    *///?}

    boolean isClient();
    boolean isServer();

    boolean isModLoaded(String id);

    //? if fabric {
    final class FabricLoaderAccess implements ModLoaderAccess {
        private net.fabricmc.loader.api.FabricLoader loader = net.fabricmc.loader.api.FabricLoader.getInstance();

        @Override
        public boolean isClient() {
            return loader.getEnvironmentType().equals(net.fabricmc.api.EnvType.CLIENT);
        }

        @Override
        public boolean isServer() {
            return loader.getEnvironmentType().equals(net.fabricmc.api.EnvType.SERVER);
        }

        @Override
        public boolean isModLoaded(String id) {
            return loader.isModLoaded(id);
        }
    }
    //?}

    //? if neoforge {
    /*final class NeoForgeLoaderAccess implements ModLoaderAccess {
        private net.neoforged.api.distmarker.Dist dist =
            /^? if >=1.21.9 {^/net.neoforged.fml.loading.FMLEnvironment.getDist();
            /^?} else^///net.neoforged.fml.loading.FMLEnvironment.dist;
        private net.neoforged.fml.loading.LoadingModList mods =
            /^? if >=1.21.9 {^/net.neoforged.fml.loading.FMLLoader.getCurrent().getLoadingModList();
            /^?} else^///net.neoforged.fml.loading.FMLLoader.getLoadingModList();

        @Override
        public boolean isClient() {
            return dist.isClient();
        }

        @Override
        public boolean isServer() {
            return dist.isDedicatedServer();
        }

        @Override
        public boolean isModLoaded(String id) {
            return mods.getModFileById(id) != null;
        }
    }
    *///?}

    //? if forge {
    /*final class ForgeLoaderAccess implements ModLoaderAccess {

        @Override
        public boolean isClient() {
            return net.minecraftforge.fml.loading.FMLEnvironment.dist.isClient();
        }

        @Override
        public boolean isServer() {
            return net.minecraftforge.fml.loading.FMLEnvironment.dist.isDedicatedServer();
        }

        @Override
        public boolean isModLoaded(String id) {
            /^? if >=26.1 {^/return net.minecraftforge.fml.ModList.isLoaded(id);
            /^?} else^///return net.minecraftforge.fml.ModList.get().isLoaded(id);
        }
    }
    *///?}
}
