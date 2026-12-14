package com.example;

//? if neoforge {
/*import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.server.ServerStartedEvent;

import static com.example.TemplateModCommon.*;

@Mod(TemplateModCommon.MOD_ID)
public class TemplateModNeoForge {
    public TemplateModNeoForge(IEventBus modEventBus, ModContainer modContainer) {
        TemplateModCommon.init();

        //? if access_test {
        // Test access transformation
        NeoForge.EVENT_BUS.addListener((ServerStartedEvent event) -> {
            LOGGER.info(
                "Access Transformer test: tickCount = {}",
                event.getServer().tickCount
            );
        });
        //?}
    }
}
*///?}