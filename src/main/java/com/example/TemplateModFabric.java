package com.example;

//? if fabric {
import net.fabricmc.api.ModInitializer;

public class TemplateModFabric implements ModInitializer {
    @Override
    public void onInitialize() {
        TemplateModCommon.init();
    }
}
//?}