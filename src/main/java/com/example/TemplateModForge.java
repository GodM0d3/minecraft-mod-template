package com.example;

//? if forge {
/*import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.event.server.ServerStartedEvent;

import static com.example.TemplateModCommon.*;

@Mod(TemplateModCommon.MOD_ID)
public class TemplateModForge {
    public TemplateModForge() {
        LOGGER.info("Hello Forge world!");

        //? if !release
        LOGGER.warn("I'm still a template!");

        /^? if >=1.21.6 {^/ServerStartedEvent.BUS.addListener(this::onServerStarted);
        /^?} else^///MinecraftForge.EVENT_BUS.addListener(this::onServerStarted);
    }

    private void onServerStarted(ServerStartedEvent event) {
        LOGGER.info(
            "Access Transformer test: tickCount = {}",
            event.getServer().tickCount
        );
    }
}
*///?}