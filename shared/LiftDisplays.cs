using System.Collections.Generic;
using UnityEngine;

namespace RealRack.Motion
{
    internal sealed class LiftDisplays
    {
        private readonly Dictionary<Furniture, LiftDisplay> displays = new Dictionary<Furniture, LiftDisplay>();

        private readonly List<Furniture> removed = new List<Furniture>();

        internal void BeginScan()
        {
            foreach (Furniture lift in displays.Keys)
                if (lift == null) removed.Add(lift);
            foreach (Furniture lift in removed) displays.Remove(lift);
            removed.Clear();
        }

        internal void RefreshLift(Furniture lift)
        {
            if (lift == null || lift.ElevatorDoors == null || lift.ElevatorDoors.Length == 0)
                return;
            foreach (DoorScript door in lift.ElevatorDoors)
            {
                if (door == null)
                    continue;
                if (door.FOwner != lift) door.FOwner = lift;
                if (door.IsSegment) door.IsSegment = false;
            }
            if (!displays.ContainsKey(lift))
                displays.Add(lift, new LiftDisplay(lift));
        }

        internal void RefreshDisplays()
        {
            foreach (LiftDisplay display in displays.Values)
                display.Refresh();
        }

        internal void Clear()
        {
            foreach (LiftDisplay display in displays.Values)
                display.Reset();
            displays.Clear();
        }

        private sealed class LiftDisplay
        {
            private static readonly int[] DigitMasks = { 63, 6, 91, 79, 102, 109, 125, 7, 127, 111 };
            private const int Minus = 64;
            private readonly Furniture lift;
            private readonly Renderer[,] segments = new Renderer[2, 7];
            private int displayedFloor = int.MinValue;

            internal LiftDisplay(Furniture lift)
            {
                this.lift = lift;
                for (int digit = 0; digit < 2; digit++)
                {
                    for (int segment = 0; segment < 7; segment++)
                    {
                        Transform model = lift.transform.Find("AulaLiftDigit" + digit + "Segment" + segment);
                        if (model != null)
                            segments[digit, segment] = model.GetComponent<Renderer>();
                    }
                }
            }

            internal void Refresh()
            {
                if (lift == null)
                    return;
                int floor = lift.EGroup == null ? lift.Floor : lift.EGroup.CurrentFloor;
                floor = Mathf.Clamp(floor, -9, 99);
                if (floor == displayedFloor)
                    return;

                displayedFloor = floor;
                Show(0, floor < 0 ? Minus : floor >= 10 ? DigitMasks[floor / 10] : 0);
                Show(1, DigitMasks[Mathf.Abs(floor) % 10]);
            }

            internal void Reset()
            {
                Show(0, 0);
                Show(1, DigitMasks[0]);
            }

            private void Show(int digit, int mask)
            {
                for (int segment = 0; segment < 7; segment++)
                {
                    Renderer renderer = segments[digit, segment];
                    if (renderer != null)
                        renderer.enabled = (mask & (1 << segment)) != 0;
                }
            }
        }
    }
}
