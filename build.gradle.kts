plugins {
    id("dev.kikugie.loom-back-compat")
    id("maven-publish")
}

version = "${sc.properties["mod.version"]}+${sc.current.version}"
group = sc.properties["mod.group"]
base.archivesName = sc.properties["mod.id"]

val requiredJava: JavaVersion = when {
    sc.current.parsed >= "26.1" -> JavaVersion.VERSION_25
    sc.current.parsed >= "1.20.5" -> JavaVersion.VERSION_21
    else -> JavaVersion.VERSION_17
}
val javaVersion = requiredJava.majorVersion.toInt()

repositories {
    mavenLocal()
    exclusiveContent {
        forRepository {
            maven {
                name = "Modrinth"
                url = uri("https://api.modrinth.com/maven")
            }
        }
        filter {
            includeGroup("maven.modrinth")
        }
    }
    maven {
        name = "Terraformers"
        url = uri("https://maven.terraformersmc.com/releases/")
    }
}

loom {
    splitEnvironmentSourceSets()

    mods {
        create("pvp-essentials") {
            sourceSet(sourceSets["main"])
            sourceSet(sourceSets["client"])
        }
    }

    runConfigs.all {
        runDirectory = rootProject.file("run")
    }
}

dependencies {
    // Minecraft
    minecraft("com.mojang:minecraft:${sc.current.version}")
    loomx.applyMojangMappings()

    // Fabric Loader
    modImplementation("net.fabricmc:fabric-loader:${sc.properties["deps.fabric_loader"]}")

    // Fabric API (only the modules used by the mod)
    modImplementation(fabricApi.module("fabric-lifecycle-events-v1", sc.properties["deps.fabric_api"]))
    modImplementation(fabricApi.module("fabric-rendering-v1", sc.properties["deps.fabric_api"]))

    // Mod Menu (optional integration; only the API itself is needed at compile time)
    modCompileOnly("com.terraformersmc:modmenu:${sc.properties["deps.modmenu"]}") {
        isTransitive = false
    }

    // DLib
    modImplementation("com.drypted:dlib:${sc.properties["deps.dlib_version"]}+${sc.current.version}")
}

tasks.withType<ProcessResources>().configureEach {
    val version = project.version
    val minecraftCompat = sc.properties["mod.mc_compat"]
    inputs.property("version", version)
    inputs.property("minecraftCompat", minecraftCompat)
    inputs.property("javaVersion", javaVersion)

    filesMatching("fabric.mod.json") {
        expand(
            "version" to version,
            "minecraft_compat" to minecraftCompat,
            "java_version" to javaVersion
        )
    }
    filesMatching("*.mixins.json") {
        filter { it.replace("JAVA_25", "JAVA_$javaVersion") }
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = javaVersion
}

java {
    sourceCompatibility = requiredJava
    targetCompatibility = requiredJava
}

tasks.jar {
    val projectName = sc.properties["mod.id"]
    inputs.property("projectName", projectName)

    from(rootProject.file("LICENSE")) {
        rename { "${it}_$projectName" }
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            artifactId = sc.properties["mod.id"]
            from(components["java"])
        }
    }

    repositories {
    }
}
