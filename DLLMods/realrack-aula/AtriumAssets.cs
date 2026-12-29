using System;

namespace RealRack.Aula
{
    internal enum AtriumFurnitureKind
    {
        Other,
        Waterfall,
        Lift
    }

    internal static class AtriumAssets
    {
        internal static AtriumFurnitureKind ClassifyFurniture(string name)
        {
            if (string.IsNullOrEmpty(name))
                return AtriumFurnitureKind.Other;
            if (name.StartsWith("RealRackAulaWaterfall", StringComparison.Ordinal))
                return AtriumFurnitureKind.Waterfall;
            if (name.StartsWith("RealRackAulaElevator1", StringComparison.Ordinal) ||
                name.StartsWith("RealRackAulaElevator2", StringComparison.Ordinal))
                return AtriumFurnitureKind.Lift;
            return AtriumFurnitureKind.Other;
        }

        internal static bool IsAtriumDoor(string name)
        {
            return !string.IsNullOrEmpty(name) &&
                (name.StartsWith("RealRackAulaSecurityGate", StringComparison.Ordinal) ||
                 name.StartsWith("RealRackAulaSecuritySpeedGate", StringComparison.Ordinal) ||
                 name.StartsWith("RealRackAulaStairwellDoor", StringComparison.Ordinal));
        }
    }

    internal struct WaterPhase
    {
        private float offset;

        internal bool HasApplied { get; private set; }

        internal bool Advance(float nextOffset)
        {
            if (HasApplied && offset == nextOffset)
                return false;
            offset = nextOffset;
            HasApplied = true;
            return true;
        }

        internal void Reset()
        {
            HasApplied = false;
        }
    }
}
