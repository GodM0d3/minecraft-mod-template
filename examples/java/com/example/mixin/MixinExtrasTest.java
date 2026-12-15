package com.example.mixin;

import com.example.TemplateModCommon;
import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(MinecraftServer.class)
public class MixinExtrasTest {

    @ModifyReturnValue(
        method = "getTickCount",
        at = @At("RETURN")
    )
    private int template$testMixinExtras(int original) {
        if (original == 0) {
            TemplateModCommon.LOGGER.debug(
                "MixinExtras test successful!"
            );
        }

        return original;
    }
}