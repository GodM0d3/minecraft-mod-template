package com.example.mixin;

import com.example.TemplateModCommon;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MinecraftServer.class)
public class ExampleMixin {

    @Inject(method = "loadLevel", at = @At("HEAD"))
    private void init(CallbackInfo info) {
        if (!TemplateModCommon.LOGGER.isDebugEnabled()) return;

        TemplateModCommon.LOGGER.debug("ExampleMixin executed!");

        MinecraftServerAccessor accessor =
            (MinecraftServerAccessor) (Object) this;

        TemplateModCommon.LOGGER.debug(
            "Mixin Accessor test: tickCount = {}",
            accessor.template$getTickCount()
        );

        TemplateModCommon.LOGGER.debug(
            "Mixin Invoker test: tickCount = {}",
            accessor.template$invokeGetTickCount()
        );
    }
}