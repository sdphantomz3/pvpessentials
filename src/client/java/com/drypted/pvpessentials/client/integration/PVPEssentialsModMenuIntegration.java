package com.drypted.pvpessentials.client.integration;

import com.drypted.dlib.client.integration.DLibModMenuIntegration;
import com.drypted.pvpessentials.client.PVPEssentialsClient;
import com.terraformersmc.modmenu.api.ConfigScreenFactory;
import com.terraformersmc.modmenu.api.ModMenuApi;
import net.minecraft.client.gui.screens.Screen;

public class PVPEssentialsModMenuIntegration implements ModMenuApi {

    @Override
    public ConfigScreenFactory<?> getModConfigScreenFactory() {
        return parent -> DLibModMenuIntegration.createConfigScreen(parent, PVPEssentialsClient.MOD_ID);
    }
}
