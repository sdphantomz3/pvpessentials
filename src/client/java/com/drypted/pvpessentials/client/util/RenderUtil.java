package com.drypted.pvpessentials.client.util;

//? if >=26.4 {
import net.minecraft.client.gui.GuiPipeline;
//?} else if >=1.21.6 {
/*import net.minecraft.client.renderer.RenderPipelines;
*///?} else if >=1.21.2 {
/*import net.minecraft.client.renderer.RenderType;
*///?}
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;

public class RenderUtil {

    public static void push(GuiGraphicsExtractor g) {
        //? if >=1.21.6 {
        g.pose().pushMatrix();
        //?} else {
        /*g.pose().pushPose();
        *///?}
    }

    public static void pop(GuiGraphicsExtractor g) {
        //? if >=1.21.6 {
        g.pose().popMatrix();
        //?} else {
        /*g.pose().popPose();
        *///?}
    }

    public static void translate(GuiGraphicsExtractor g, float x, float y) {
        //? if >=1.21.6 {
        g.pose().translate(x, y);
        //?} else {
        /*g.pose().translate(x, y, 0.0f);
        *///?}
    }

    public static void scale(GuiGraphicsExtractor g, float x, float y) {
        //? if >=1.21.6 {
        g.pose().scale(x, y);
        //?} else {
        /*g.pose().scale(x, y, 1.0f);
        *///?}
    }

    public static void rotate(GuiGraphicsExtractor g, float radians) {
        //? if >=1.21.6 {
        g.pose().rotate(radians);
        //?} else {
        /*g.pose().mulPose(new org.joml.Quaternionf().rotateZ(radians));
        *///?}
    }

    public static void drawItem(GuiGraphicsExtractor g, ItemStack stack, int x, int y) {
        //? if >=26.1 {
        g.item(stack, x, y);
        //?} else {
        /*g.renderItem(stack, x, y);
        *///?}
    }

    public static void drawItemDecorations(GuiGraphicsExtractor g, ItemStack stack, int x, int y) {
        //? if >=26.1 {
        g.itemDecorations(Minecraft.getInstance().font, stack, x, y);
        //?} else {
        /*g.renderItemDecorations(Minecraft.getInstance().font, stack, x, y);
        *///?}
    }

    public static void drawText(GuiGraphicsExtractor g, String text, int x, int y, int color, boolean shadow) {
        Font font = Minecraft.getInstance().font;
        //? if >=26.1 {
        g.text(font, text, x, y, color, shadow);
        //?} else {
        /*g.drawString(font, text, x, y, color, shadow);
        *///?}
    }

    public static void drawCenteredText(GuiGraphicsExtractor g, Font font, String text, int x, int y, int color) {
        //? if >=26.1 {
        g.centeredText(font, text, x, y, color);
        //?} else {
        /*g.drawCenteredString(font, text, x, y, color);
        *///?}
    }

    public static void drawTexture(GuiGraphicsExtractor g, Identifier texture, int x, int y, int u, int v,
                                   int width, int height, int texWidth, int texHeight) {
        //? if >=26.4 {
        g.blit(GuiPipeline.TEXTURED, texture, x, y, u, v, width, height, texWidth, texHeight);
        //?} else if >=1.21.6 {
        /*g.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, u, v, width, height, texWidth, texHeight);
        *///?} else if >=1.21.2 {
        /*g.blit(RenderType::guiTextured, texture, x, y, u, v, width, height, texWidth, texHeight);
        *///?} else {
        /*g.blit(texture, x, y, u, v, width, height, texWidth, texHeight);
        *///?}
    }

    public static void drawScaledItemFactor(GuiGraphicsExtractor g, ItemStack stack, int x, int y, float scaleFactor) {
        push(g);
        translate(g, x, y);
        scale(g, scaleFactor, scaleFactor);
        drawItem(g, stack, 0, 0);
        drawItemDecorations(g, stack, 0, 0);
        pop(g);
    }

    /**
     * Draws text that scales accurately and calculates precise alpha shifts using the documented text engine.
     */
    public static void drawScaledText(GuiGraphicsExtractor g, String text, float scale, int x, int y, int colorInt, float alpha, boolean drawShadow) {
        int r = (colorInt >> 16) & 0xFF;
        int gChan = (colorInt >> 8) & 0xFF;
        int b = colorInt & 0xFF;
        int a = (int) (((colorInt >> 24) & 0xFF) * alpha);

        // Default to maximum alpha base if none is embedded inside the hex color
        if (((colorInt >> 24) & 0xFF) == 0) {
            a = (int) (255 * alpha);
        }

        int finalColor = (a << 24) | (r << 16) | (gChan << 8) | b;

        push(g);
        translate(g, x, y);
        scale(g, scale, scale);
        drawText(g, text, 0, 0, finalColor, drawShadow);
        pop(g);
    }
}
