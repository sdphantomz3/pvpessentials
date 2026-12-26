stonecutter active "26.4.1"

stonecutter parameters {
    replacements {
        string(current.parsed < "26.1") {
            replace("GuiGraphicsExtractor", "GuiGraphics")
        }

        string(current.parsed < "1.21.11") {
            replace("Identifier", "ResourceLocation")
        }
    }
}
