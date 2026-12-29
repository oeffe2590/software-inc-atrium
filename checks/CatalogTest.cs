using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using RealRack.Catalog;

internal static class CatalogTest
{
    internal static string Run()
    {
        string pack = Environment.GetEnvironmentVariable("PACK");
        var expectedIds = new HashSet<string>(File.ReadAllLines(
            Path.Combine(Environment.GetEnvironmentVariable("CHECKS"), "catalog-ids.txt")), StringComparer.Ordinal);
        var groups = new HashSet<string>(StringComparer.Ordinal);
        int objectCount = 0;
        int segmentCount = 0;
        foreach (string file in Directory.GetFiles(pack, "*.tyd"))
        {
            string definition = File.ReadAllText(file);
            Match id = Regex.Match(definition, @"(?m)^    Name ""([^""]+)""");
            if (!id.Success) continue;
            if (!expectedIds.Remove(id.Groups[1].Value)) return "Unexpected or duplicate ID " + id.Groups[1].Value;
            ++objectCount;
            string group;
            if (definition.StartsWith("RoomSegment", StringComparison.Ordinal))
            {
                ++segmentCount;
                group = BuildCatalog.SegmentGroup("BuildButton" + id.Groups[1].Value);
            }
            else
            {
                group = Regex.Match(definition, @"(?m)^        FunctionCategory ""([^""]+)""").Groups[1].Value;
            }
            if (!BuildCatalog.IsAtriumGroup(group)) return "No Atrium category for " + id.Groups[1].Value;
            var descriptor = new BuildDescriptor(BuildDescriptor.BuildType.Construction, null, group, null, new string[0]);
            if (descriptor.SearchString.IndexOf(group, StringComparison.OrdinalIgnoreCase) < 0)
                return "Category lost from native search";
            groups.Add(group);
        }

        if (expectedIds.Count != 0 || objectCount != 130 || segmentCount != 13 || groups.Count != 15)
            return "Unexpected catalog coverage";
        if (BuildCatalog.SegmentGroup("BuildButtonRealRackAulaSecuritySpeedGate") != "Atrium Sicherheit" ||
            BuildCatalog.SegmentGroup("BuildButtonRealRackAulaStairwellDoor") != "Atrium Türen" ||
            BuildCatalog.SegmentGroup("BuildButtonRealRackAulaWindowCorner") != "Atrium Fenster" ||
            BuildCatalog.IsAtriumGroup(BuildCatalog.SegmentGroup("BuildButtonRealRackAccessDoor")) ||
            BuildCatalog.IsAtriumGroup(BuildCatalog.SegmentGroup("BuildButtonRealRackAulaElevatorGlass")) ||
            BuildCatalog.IsAtriumGroup("Atrium Andere") || BuildCatalog.IsAtriumGroup("RealAula Empfang"))
            return "Segment or mod routed to the wrong catalog";
        string search = BuildCatalog.SegmentSearch("fensterrealrackaulawindowcorner zusatz",
            "RealRackAulaWindowCorner", "Atrium - Eckfenster");
        if (search != "fensteratrium - eckfenster zusatz" ||
            BuildCatalog.SegmentSearch("realrack aula - tür", "Unused", "Unused") != "atrium - tür")
            return "Legacy segment name leaked into search";
        return "Passed 130 stable IDs, 13 wall segments and 15 catalog categories";
    }
}
