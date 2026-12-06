package com.example.mixin;

import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import com.example.TemplateModCommon;

@Mixin(MinecraftServer.class)
public class ExampleMixin {
    @Inject(method = "loadLevel", at = @At("HEAD"))
    private void init(CallbackInfo info) {
        TemplateModCommon.LOGGER.info("ExampleMixin executed!");
    }
}