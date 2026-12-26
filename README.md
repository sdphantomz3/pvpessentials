![Banner](https://cdn.modrinth.com/data/cached_images/114171063369d3d5bb2e4c825a280e958865ebf3_0.webp)
**Essential client-side PvP features, including armor, potion, and arrow HUDs, damage indicators, and much more!**

Version Compatability: 
- 1.20 – 26.4.1 (Fabric, all stable releases in between) -- **[WILL NOT WORK WITHOUT DLIB]**
- Mod Menu is supported on all versions (optional)
- Requires DLib 1.6.0+

---

<p align="">
  <a href="https://modrinth.com/mod/dmRZ3797">
    <img src="https://img.shields.io/modrinth/dt/dmRZ3797?style=for-the-badge&logo=modrinth&label=Downloads&color=00AF5C">
  </a>

  <a href="https://www.curseforge.com/minecraft/mc-mods/pvp-essentials">
    <img src="https://img.shields.io/curseforge/dt/1073016?style=for-the-badge&logo=curseforge&label=Downloads&color=F16436">
  </a>

  <a href="https://discord.gg/HEcjJbCYEJ">
    <img src="https://img.shields.io/badge/Join-Discord-5865F2?style=for-the-badge&logo=discord">
  </a>
</p>

---
![Showcases all the features of the mod.](https://cdn.modrinth.com/data/cached_images/1289ab10e5ddb311ee2c1d815d9c698079f9eabf_0.webp)
| Feature | Description |
|----------|-------------|
| **Armor HUD** | Displays equipped armor and it's durability |
| **Arrow HUD** | Shows your remaining arrows. |
| **Potion HUD** | Displays all the potions available in your inventory. |
| **Misc HUD** | Displays total number of golden apples, ender pearls, cobwebs, and **any** item you want to be tracked from your inventory. |
| **Damage Indicator** | Shows how much damage you took, or gave to the enemy. |
| **Low Fire** | Change the Y position of fire overlay  |
| **No Potion Particles** | Disable potion particles from your screen.  |
| **No Explosion Particles** | Disable explosion particles, making playing crystal pvp less obstructive.|
| **Shield Controls** | Change the Y position of idle shield & blocking shield, rotate shield (side shield). |

---
![Shows the config screen](https://cdn.modrinth.com/data/cached_images/7392ec64f4ff552626b9233aeab375eccb9a1b2f_0.webp)

---

**Building:** All supported Minecraft versions are built from this single branch using
[Stonecutter](https://stonecutter.kikugie.dev/). Run `./gradlew build` to build every
version, or target one with `./gradlew :26.4.1:build`. Each jar is written to
`versions/<minecraft-version>/build/libs/`. Version-specific code changes are written
with Stonecutter comments, e.g. `//? if >=26.4 { ... }`.

Version differences are kept mostly in `ClientCompat` and `RenderUtil` so HUD/gameplay
code stays shared. DLib must be built and published to Maven Local first
(`dlib/gradlew publishToMavenLocal`), since each version consumes the matching DLib build.

---

**Planned Features for future releases:**
- Totem counter
- Client-side kit system (will include the ability to share your kits with other players)
