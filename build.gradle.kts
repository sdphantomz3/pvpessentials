plugins {
    id("net.fabricmc.fabric-loom") version "1.20.2"
    id("maven-publish")
}

version = "${sc.properties["mod.version"]}+${sc.current.version}"
group = sc.properties["mod.group"]
base.archivesName = sc.properties["mod.id"]

repositories {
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

    // Fabric Loader
    implementation("net.fabricmc:fabric-loader:${sc.properties["deps.fabric_loader"]}")

    // Fabric API
    implementation("net.fabricmc.fabric-api:fabric-api:${sc.properties["deps.fabric_api"]}")

    // DLib
    implementation("maven.modrinth:Iz8w3MCj:${sc.properties["deps.dlib"]}")
}

tasks.processResources {
    val version = project.version
    val minecraftCompat = sc.properties["mod.mc_compat"]
    inputs.property("version", version)
    inputs.property("minecraftCompat", minecraftCompat)

    filesMatching("fabric.mod.json") {
        expand(
            "version" to version,
            "minecraft_compat" to minecraftCompat
        )
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 25
}

java {
    withSourcesJar()

    sourceCompatibility = JavaVersion.VERSION_25
    targetCompatibility = JavaVersion.VERSION_25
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
            from(components["java"])
        }
    }

    repositories {
    }
}
