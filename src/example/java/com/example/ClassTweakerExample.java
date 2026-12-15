package com.example;

import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;

/** Optional Fabric example. The main entrypoint only needs Fabric Loader. */
public class ClassTweakerExample implements ModInitializer {
    @Override
    public void onInitialize() {
        ServerLifecycleEvents.SERVER_STARTED.register(server ->
            TemplateModCommon.LOGGER.debug("Class Tweaker test: tickCount = {}", server.tickCount)
        );
    }
}
