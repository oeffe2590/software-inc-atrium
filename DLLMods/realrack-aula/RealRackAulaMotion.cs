using System.Collections.Generic;
using UnityEngine;

namespace RealRack.Aula
{
    public sealed class AulaMeta : ModMeta
    {
        public override string Name { get { return "Atrium – Laufzeitmodul"; } }

        public override void ConstructOptionsScreen(RectTransform parent, bool inGame)
        {
            UnityEngine.UI.Text text = WindowManager.SpawnLabel();
            text.text = "Öffnet den Atrium-Katalog, animiert Wasserwände und Aufzuganzeigen und steuert den Glasboden.";
            WindowManager.AddElementToElement(text.gameObject, parent.gameObject,
                new Rect(0, 0, 390, 52), new Rect(0, 0, 0, 0));
        }
    }

    public sealed class AulaRuntime : ModBehaviour
    {
        private readonly RealRack.Motion.LiftDisplays displays = new RealRack.Motion.LiftDisplays();
        private readonly Dictionary<Furniture, WaterSheet> waterfalls = new Dictionary<Furniture, WaterSheet>();
        private readonly List<Furniture> staleWaterfalls = new List<Furniture>();
        private readonly RealRack.Catalog.BuildCatalog atriumCatalog = new RealRack.Catalog.BuildCatalog("Atrium ");
        // Existing RealRack installations use this assembly for their catalog shortcuts.
        private readonly RealRack.Catalog.BuildCatalog rackCatalog = new RealRack.Catalog.BuildCatalog("RealRack ");
        private readonly GlassFloors glassFloors = new GlassFloors();
        private bool isActive;
        private float nextScan;
        private float nextDisplayRefresh;
        private GameSettings game;

        public override void OnActivate()
        {
            isActive = true;
            nextScan = 0f;
            nextDisplayRefresh = 0f;
        }

        public override void OnDeactivate()
        {
            isActive = false;
            ClearScene();
        }

        private void Update()
        {
            if (!isActive)
                return;

            GameSettings activeGame = GameSettings.Instance;
            if (game != activeGame)
            {
                ClearScene();
                game = activeGame;
                nextScan = 0f;
                nextDisplayRefresh = 0f;
            }

            if (game == null)
                return;

            float now = Time.unscaledTime;
            if (now >= nextScan)
            {
                nextScan = now + 2.5f;
                // Share the panel snapshot only for this scan, never across scene changes.
                BuildButton[] buttons = null;
                atriumCatalog.Refresh(ref buttons);
                rackCatalog.Refresh(ref buttons);
                RefreshObjects(game.sRoomManager);
            }

            if (now >= nextDisplayRefresh)
            {
                nextDisplayRefresh = now + 0.25f;
                atriumCatalog.UpdateVisibility();
                rackCatalog.UpdateVisibility();
                glassFloors.Refresh(game.sRoomManager);
                displays.RefreshDisplays();
            }

            if (waterfalls.Count != 0)
            {
                float offset = Mathf.Repeat(Time.time * 0.205f, 0.5f);
                foreach (WaterSheet sheet in waterfalls.Values)
                    sheet.Flow(offset);
            }
        }

        private void RefreshObjects(RoomManager manager)
        {
            displays.BeginScan();
            foreach (var entry in waterfalls)
                if (entry.Key == null || !entry.Value.IsAlive) staleWaterfalls.Add(entry.Key);
            foreach (Furniture item in staleWaterfalls) waterfalls.Remove(item);
            staleWaterfalls.Clear();

            if (manager == null)
                return;

            // These are the game's registries of placed furniture and wall segments.
            // Reuse them without allocating a Unity scene-wide search result.
            if (manager.AllFurniture != null)
                foreach (Furniture item in manager.AllFurniture.GetUnderlyingList())
                {
                    if (item == null)
                        continue;
                    AtriumFurnitureKind kind = AtriumAssets.ClassifyFurniture(item.name);
                    if (kind == AtriumFurnitureKind.Other || !item.gameObject.activeInHierarchy)
                        continue;
                    if (kind == AtriumFurnitureKind.Waterfall)
                        TrackWaterfall(item);
                    else
                        displays.RefreshLift(item);
                }

            if (manager.RoomSegments != null)
                foreach (RoomSegment segment in manager.RoomSegments)
                    if (segment != null && AtriumAssets.IsAtriumDoor(segment.name) && segment.gameObject.activeInHierarchy)
                        RestoreDoorOwners(segment);
        }

        private void TrackWaterfall(Furniture item)
        {
            if (waterfalls.ContainsKey(item))
                return;
            Transform face = item.transform.Find("AulaWaterSheet");
            Renderer renderer = face == null ? null : face.GetComponent<Renderer>();
            if (renderer != null)
                waterfalls.Add(item, new WaterSheet(renderer));
        }

        private static void RestoreDoorOwners(RoomSegment segment)
        {
            if (segment == null || segment.Hinges == null)
                return;
            foreach (DoorScript door in segment.Hinges)
            {
                if (door == null)
                    continue;
                if (door.Owner != segment) door.Owner = segment;
                if (!door.IsSegment) door.IsSegment = true;
            }
        }

        private void ClearScene()
        {
            atriumCatalog.Reset();
            rackCatalog.Reset();
            displays.Clear();
            glassFloors.Reset();
            foreach (WaterSheet sheet in waterfalls.Values)
                sheet.Reset();
            waterfalls.Clear();
            staleWaterfalls.Clear();
        }

        // Keep the room's floor mesh and navigation intact. Only replace its base material.
        private sealed class GlassFloors
        {
            private const string FloorId = "RealRackAulaGlasboden";
            private readonly Dictionary<Renderer, Material> originals = new Dictionary<Renderer, Material>();
            private readonly HashSet<Renderer> current = new HashSet<Renderer>();
            private readonly List<Renderer> stale = new List<Renderer>();
            private Material glass;
            private Texture2D tiles;
            private bool shaderUnavailable;

            internal void Refresh(RoomManager manager)
            {
                current.Clear();
                if (manager != null && manager.Rooms != null && !shaderUnavailable)
                {
                    foreach (Room room in manager.Rooms)
                    {
                        if (room == null || room.FloorMat != FloorId || room.FloorMesh == null ||
                            room.Destroyed || room.MakeBlack())
                            continue;
                        Renderer floor = room.FloorMesh.GetComponent<Renderer>();
                        if (floor == null)
                            continue;
                        Material baseMaterial = floor.sharedMaterial;
                        if (baseMaterial == null)
                            continue;
                        if (glass == null && !CreateMaterial())
                            break;
                        current.Add(floor);
                        if (baseMaterial != glass)
                        {
                            originals[floor] = baseMaterial;
                            SetBase(floor, glass);
                        }
                    }
                }
                stale.Clear();
                foreach (Renderer floor in originals.Keys)
                    if (floor == null || !current.Contains(floor))
                        stale.Add(floor);
                foreach (Renderer floor in stale)
                {
                    Restore(floor);
                    originals.Remove(floor);
                }
                stale.Clear();
            }

            private static void SetBase(Renderer floor, Material material)
            {
                // Keep any selection overlay in the remaining slots.
                Material[] slots = floor.sharedMaterials;
                if (slots.Length == 0)
                    return;
                slots[0] = material;
                floor.sharedMaterials = slots;
            }

            private void Restore(Renderer floor)
            {
                if (floor != null && glass != null && floor.sharedMaterial == glass && originals[floor] != null)
                    SetBase(floor, originals[floor]);
            }

            private bool CreateMaterial()
            {
                Shader shader = Shader.Find("Unlit/Transparent");
                if (shader == null || !shader.isSupported)
                    shader = Shader.Find("Standard");
                if (shader == null || !shader.isSupported)
                {
                    shaderUnavailable = true;
                    Debug.LogWarning("Atrium: glass floor shader unavailable, keeping the opaque floor.");
                    return false;
                }
                glass = new Material(shader);
                glass.name = FloorId;
                if (shader.name == "Standard")
                {
                    glass.SetOverrideTag("RenderType", "Transparent");
                    glass.SetFloat("_Mode", 2f);
                    glass.SetInt("_SrcBlend", (int)UnityEngine.Rendering.BlendMode.SrcAlpha);
                    glass.SetInt("_DstBlend", (int)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
                    glass.SetInt("_ZWrite", 0);
                    glass.DisableKeyword("_ALPHATEST_ON");
                    glass.DisableKeyword("_ALPHAPREMULTIPLY_ON");
                    glass.EnableKeyword("_ALPHABLEND_ON");
                    glass.SetFloat("_Glossiness", 0.76f);
                }
                glass.renderQueue = 3000;
                const int size = 128;
                tiles = new Texture2D(size, size, TextureFormat.RGBA32, true);
                tiles.wrapMode = TextureWrapMode.Repeat;
                tiles.filterMode = FilterMode.Trilinear;
                Color32[] pixels = new Color32[size * size];
                for (int y = 0; y < size; ++y)
                    for (int x = 0; x < size; ++x)
                    {
                        int dx = Mathf.Min(x, size - x - 1);
                        int dy = Mathf.Min(y, size - y - 1);
                        int edge = Mathf.Min(dx, dy);
                        bool bolt = (dx - 6) * (dx - 6) + (dy - 6) * (dy - 6) <= 3;
                        pixels[y * size + x] = edge == 0 ? new Color32(48, 69, 78, 231) :
                            edge == 1 || bolt ? new Color32(183, 205, 207, 208) :
                            new Color32(129, 193, 205, 72);
                    }
                tiles.SetPixels32(pixels);
                tiles.Apply(true, true);
                glass.mainTexture = tiles;
                return true;
            }

            internal void Reset()
            {
                foreach (Renderer floor in originals.Keys)
                    Restore(floor);
                originals.Clear();
                current.Clear();
                stale.Clear();
                if (glass != null)
                    Object.Destroy(glass);
                if (tiles != null)
                    Object.Destroy(tiles);
                glass = null;
                tiles = null;
                shaderUnavailable = false;
            }
        }

        // A duplicated vertical tile lets the shader scroll even on clamped textures.
        // All floors sample the same phase, including floors discovered after loading.
        private sealed class WaterSheet
        {
            private static readonly int MainTextureTransform = Shader.PropertyToID("_MainTex_ST");
            private readonly MaterialPropertyBlock block = new MaterialPropertyBlock();
            private readonly Renderer renderer;
            private WaterPhase phase;

            internal bool IsAlive { get { return renderer != null; } }

            internal WaterSheet(Renderer renderer)
            {
                this.renderer = renderer;
            }

            internal void Flow(float offset)
            {
                if (renderer == null || !renderer.isVisible || !phase.Advance(offset))
                    return;
                renderer.GetPropertyBlock(block);
                block.SetVector(MainTextureTransform, new Vector4(1f, 0.5f, 0f, offset));
                renderer.SetPropertyBlock(block);
            }

            internal void Reset()
            {
                if (renderer == null || !phase.HasApplied)
                    return;
                renderer.GetPropertyBlock(block);
                block.SetVector(MainTextureTransform, new Vector4(1f, 1f, 0f, 0f));
                renderer.SetPropertyBlock(block);
                phase.Reset();
            }
        }
    }
}
