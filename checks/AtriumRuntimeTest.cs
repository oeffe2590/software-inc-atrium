using System;
using System.IO;
using System.Text.RegularExpressions;
using RealRack.Aula;

internal static class AtriumRuntimeTest
{
    internal static string Run()
    {
        int waterWallCount = 0;
        int liftCount = 0;
        int doorCount = 0;
        string pack = Environment.GetEnvironmentVariable("PACK");
        foreach (string file in Directory.GetFiles(pack, "*.tyd"))
        {
            string definition = File.ReadAllText(file);
            Match id = Regex.Match(definition, @"(?m)^    Name ""([^""]+)""");
            if (!id.Success) continue;
            string name = id.Groups[1].Value + "(Clone)";
            switch (AtriumAssets.ClassifyFurniture(name))
            {
                case AtriumFurnitureKind.Waterfall:
                    if (!definition.StartsWith("Furniture", StringComparison.Ordinal))
                        return "Water wall not in the furniture registry: " + name;
                    ++waterWallCount;
                    break;
                case AtriumFurnitureKind.Lift:
                    if (!definition.StartsWith("Furniture", StringComparison.Ordinal))
                        return "Lift not in the furniture registry: " + name;
                    ++liftCount;
                    break;
            }
            if (AtriumAssets.IsAtriumDoor(name))
            {
                if (!definition.StartsWith("RoomSegment", StringComparison.Ordinal))
                    return "Door not in the segment registry: " + name;
                ++doorCount;
            }
        }

        if (waterWallCount != 16 || liftCount != 6 || doorCount != 3 ||
            !AtriumAssets.IsAtriumDoor("RealRackAulaSecuritySpeedGate") ||
            AtriumAssets.IsAtriumDoor("RealRackAulaSecuritySidelight1") ||
            AtriumAssets.ClassifyFurniture("RealRackAulaElevatorGlassGrand") != AtriumFurnitureKind.Other ||
            AtriumAssets.ClassifyFurniture(null) != AtriumFurnitureKind.Other)
            return "Wrong object routing";

        // Each renderer must initialise even while paused. A reappearing panel
        // samples the current phase, including after the texture offset wraps.
        WaterPhase first = new WaterPhase();
        WaterPhase added = new WaterPhase();
        if (first.HasApplied || !first.Advance(0f) || first.Advance(0f) ||
            !added.Advance(0.25f) || added.Advance(0.25f) || !added.Advance(0f))
            return "Wrong initial, paused or wrapped water phase";
        added.Reset();
        if (added.HasApplied || !added.Advance(0f))
            return "Water phase did not reset";

        const int sheets = 32, frames = 600;
        int animatedWrites = 0, pausedWrites = 0;
        var animation = new WaterPhase[sheets];
        for (int frame = 0; frame < frames; ++frame)
        {
            for (int i = 0; i < sheets; ++i)
                if (animation[i].Advance((frame % 120) / 240f)) ++animatedWrites;
        }
        for (int frame = 0; frame < frames; ++frame)
        {
            for (int i = 0; i < sheets; ++i)
                if (animation[i].Advance((119 % 120) / 240f)) ++pausedWrites;
        }
        if (animatedWrites != sheets * frames || pausedWrites != 0)
            return "Renderer write count changed unexpectedly";
        return "Passed 16 water walls, 6 lift parts, 3 doors; 32 sheets × 600 frames: " +
            "active " + animatedWrites + ", paused " + pausedWrites + " writes (previous paused " + sheets * frames + ")";
    }
}
