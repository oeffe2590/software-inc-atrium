using System;
using System.Collections.Generic;
using UnityEngine.UI;
using UnityEngine;

namespace RealRack.Catalog
{
    internal sealed class BuildCatalog
    {
        // Native HUD search preserves unlock and rent-mode checks.
        private static readonly string[] RackGroups = {
            "Server", "Klima", "Strom", "Batterien", "Sicherheit", "Leitstelle", "Licht",
            "Türen", "Fenster", "Werkstatt", "Wasser", "Wegweiser", "Garage"
        };
        private static readonly string[] AtriumGroups = {
            "Empfang", "Sicherheit", "Lounge", "Galerie", "Fenster", "Türen", "Treppen",
            "Aufzüge", "Schächte", "Licht", "Wegweiser", "Wasserwände", "Pflanzen", "Kunst", "Klima"
        };
        private const string MenuName = "RealRackBuildChoices";
        private GameObject launcher, menu;
        private readonly Dictionary<string, Sprite> icons = new Dictionary<string, Sprite>();
        private readonly string prefix;
        private HUD hud;
        private GameObject panel;
        private int buttonCount = -1;
        private bool unavailable;

        internal BuildCatalog(string prefix)
        {
            this.prefix = prefix;
        }

        // SetAttributes names segment buttons from the original asset ID, even in
        // translated games. Segment descriptors have no associated Furniture.
        internal static string SegmentGroup(string buttonName)
        {
            const string start = "BuildButtonRealRack";
            if (string.IsNullOrEmpty(buttonName) || !buttonName.StartsWith(start, StringComparison.Ordinal))
                return null;
            switch (buttonName.Substring(start.Length))
            {
                case "AulaSecuritySpeedGate":
                case "AulaSecurityGate":
                case "AulaSecuritySidelight1":
                case "AulaSecuritySidelight2":
                case "AulaSecuritySidelight3":
                    return "Atrium Sicherheit";
                case "AulaStairwellDoor":
                    return "Atrium Türen";
                case "AccessDoor":
                case "CheckpointDoor":
                case "SecurityDoor":
                case "EquipmentDoors":
                    return "RealRack Türen";
                case "AulaWindowPanoramic":
                case "AulaWindowSlim":
                case "AulaWindowDouble":
                case "AulaWindowCorner":
                case "AulaGlassWall":
                case "AulaFullGlassWall":
                case "AulaAtriumGlassWall":
                    return "Atrium Fenster";
                case "ControlWindow":
                case "HighWindow":
                case "PanoramaWindow":
                    return "RealRack Fenster";
                default:
                    return null;
            }
        }

        // HUD.AddSegmentButton uses the save ID as the fallback label for wall segments.
        // Replace only that label so native type names and other mods' search tags survive.
        internal static string SegmentSearch(string search, string id, string label)
        {
            return search.Replace(id.ToLowerInvariant(), label.ToLowerInvariant())
                         .Replace("realrack aula", "atrium").Replace("realaula", "atrium");
        }

        private static bool IsLegacySegmentLabel(string label, string id)
        {
            return label == id || (label != null &&
                (label.StartsWith("RealRack Aula ", StringComparison.Ordinal) ||
                 label.StartsWith("RealAula ", StringComparison.Ordinal)));
        }

        private static void RefreshSegmentLabel(BuildButton button, BuildDescriptor original)
        {
            const string start = "BuildButton";
            if (!button.name.StartsWith(start + "RealRackAula", StringComparison.Ordinal)) return;
            string id = button.name.Substring(start.Length);
            ObjectDatabase database = ObjectDatabase.Instance;
            if (database == null) return;
            RoomSegment segment = database.GetSegmentComponent(id);
            if (segment == null || string.IsNullOrEmpty(segment.LocalizedName)) return;
            string label = segment.LocalizedName;
            if (IsLegacySegmentLabel(button.Name, id))
                button.Name = label;
            string search = SegmentSearch(original.SearchString ?? "", id, label);
            if (search != original.SearchString)
                button.Descriptor = new BuildDescriptor(original.Type, original.FunctionalCategory,
                    search, original.Furniture, original.Category);

            GlobalSearchPanel panel = GlobalSearchPanel.Instance;
            GlobalSearchPanel.SearchItem item;
            if (panel != null && panel.TryGetSearchItem(segment, out item) &&
                IsLegacySegmentLabel(item.Title, id))
            {
                item.Title = label;
                item.Query = GlobalSearchPanel.Normalize(label);
            }
        }

        private readonly Dictionary<string, List<Variant>> series = new Dictionary<string, List<Variant>>();

        // Preserve the game's active flags, favourites, inventory and availability.
        // Layout and pointer handling are restored when the user expands a family.
        private sealed class Variant
        {
            internal readonly BuildButton Button;
            private LayoutElement layout;
            private CanvasGroup visibility;
            private bool ownsLayout, folded;
            private RectTransform badge;
            private Text count;
            private int lastCount;

            internal Variant(BuildButton button) { Button = button; }

            internal bool CanGroup()
            {
                return Button != null && Button.gameObject.activeSelf &&
                       (Button.FavoriteToggle == null || !Button.FavoriteToggle.isOn) &&
                       (Button.Counter == null || !Button.Counter.activeSelf);
            }

            internal bool IsFolded { get { return folded; } }

            internal bool Fold(bool hide)
            {
                if (folded == hide || Button == null) return false;
                if (layout == null)
                {
                    layout = Button.GetComponent<LayoutElement>();
                    if (layout != null && layout.ignoreLayout) return false;
                    ownsLayout = layout == null;
                    if (ownsLayout) layout = Button.gameObject.AddComponent<LayoutElement>();
                    visibility = Button.gameObject.AddComponent<CanvasGroup>();
                }
                folded = hide;
                layout.ignoreLayout = hide;
                visibility.alpha = hide ? 0f : 1f;
                visibility.blocksRaycasts = visibility.interactable = !hide;
                return true;
            }

            private void CreateBadge(string query, BuildCatalog owner)
            {
                badge = Tile("RealRackVariants", Button.transform, new Color(0.07f, 0.22f, 0.32f, 1f), null);
                badge.anchorMin = badge.anchorMax = badge.pivot = Vector2.one;
                badge.sizeDelta = new Vector2(30, 21);
                badge.gameObject.AddComponent<LayoutElement>().ignoreLayout = true;
                badge.gameObject.AddComponent<GUIToolTipper>().ToolTipValue = query + " – Varianten anzeigen";
                count = Caption(badge, "", 13, 0);
                Clickable(badge).onClick.AddListener(delegate { owner.Select(query); });
            }

            internal void Badge(int extra, string query, BuildCatalog owner)
            {
                if (extra == 0 && lastCount == 0) return;
                if (extra > 0 && badge == null) CreateBadge(query, owner);
                if (badge == null) return;
                if (extra > 0 && lastCount != extra) count.text = "+" + extra;
                lastCount = extra;
                if (badge.gameObject.activeSelf != (extra > 0)) badge.gameObject.SetActive(extra > 0);
            }

            internal void Reset()
            {
                Fold(false);
                if (visibility != null) UnityEngine.Object.Destroy(visibility);
                if (ownsLayout && layout != null) UnityEngine.Object.Destroy(layout);
                if (badge != null) UnityEngine.Object.Destroy(badge.gameObject);
            }
        }

        internal static string RackSeries(string key)
        {
            if (string.IsNullOrEmpty(key)) return null;
            if (key.StartsWith("RealRackCluster", StringComparison.Ordinal)) return "RealRack Cluster";
            if (key.StartsWith("RealRackBattery", StringComparison.Ordinal)) return "RealRack Batterien";
            switch (key)
            {
                case "RealRackBulletCamera":
                case "RealRackDomeCamera":
                case "RealRackCeilingCamera":
                case "RealRackAisleCamera":
                    return "RealRack Kameras";
                case "RealRackFacadeLouver":
                case "RealRackFacadeLouverWide":
                    return "RealRack Fassadengitter";
                default:
                    return null;
            }
        }

        internal static bool IsOverview(string search)
        {
            return string.IsNullOrEmpty(search) || string.Equals(search, "RealRack", StringComparison.OrdinalIgnoreCase);
        }

        private void FoldVariants()
        {
            bool compact = IsOverview(hud.SearchBar.text);
            bool changed = false;
            foreach (var group in series)
            {
                Variant first = null;
                int extra = 0;
                foreach (Variant item in group.Value)
                {
                    bool eligible = compact && item.CanGroup();
                    if (eligible && first == null) first = item;
                    bool hide = eligible && first != item;
                    changed |= item.Fold(hide);
                    if (hide && item.IsFolded) ++extra;
                    if (first != item) item.Badge(0, group.Key, this);
                }
                if (first != null) first.Badge(extra, group.Key, this);
            }
            if (changed) hud.UpdateBuildButtonVis(false);
        }

        internal void UpdateVisibility()
        {
            if (hud == null || unavailable) return;
            if (launcher == null) return;
            bool show = IsCatalogType(hud.LastType);
            if (series.Count > 0 && panel != null && panel.activeInHierarchy && hud.SearchBar != null)
            {
                try { FoldVariants(); }
                catch (Exception exception)
                {
                    ClearShortcuts();
                    unavailable = true;
                    Debug.LogWarning(prefix + "variant groups unavailable. " + exception.Message);
                    return;
                }
            }
            if (launcher.activeSelf != show) launcher.SetActive(show);
            if ((!show || !launcher.activeInHierarchy) && menu != null) menu.SetActive(false);
        }

        private static RectTransform Tile(string name, Transform parent, Color color, Sprite icon)
        {
            GameObject tile = new GameObject(name, typeof(RectTransform), typeof(Image));
            RectTransform rect = tile.GetComponent<RectTransform>();
            rect.SetParent(parent, false);
            Image image = tile.GetComponent<Image>();
            image.color = color;
            image.sprite = icon;
            image.preserveAspect = icon != null;
            image.raycastTarget = icon == null;
            return rect;
        }

        private static void Fit(RectTransform rect, float left, float bottom, float right, float top)
        {
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = new Vector2(left, bottom);
            rect.offsetMax = new Vector2(-right, -top);
        }

        private static Text Caption(RectTransform parent, string value, int size, int height)
        {
            Text text = WindowManager.SpawnLabel();
            text.transform.SetParent(parent, false);
            text.text = value;
            text.raycastTarget = false;
            text.color = Color.white;
            text.alignment = TextAnchor.MiddleCenter;
            text.fontSize = size;
            RectTransform rect = text.rectTransform;
            Fit(rect, 0, 0, 0, 0);
            if (height > 0)
            {
                rect.anchorMax = Vector2.right;
                rect.offsetMax = new Vector2(0, height);
            }
            return text;
        }

        private static Button Clickable(RectTransform tile)
        {
            Button button = tile.gameObject.AddComponent<Button>();
            button.targetGraphic = tile.GetComponent<Image>();
            return button;
        }

        private void Select(string group)
        {
            if (hud == null || hud.SearchBar == null) return;
            if (menu != null) menu.SetActive(false);
            hud.SearchBar.text = group;
            hud.SearchBuildMode();
            UpdateVisibility();
        }

        private void ToggleMenu()
        {
            if (menu.activeSelf)
            {
                menu.SetActive(false);
                return;
            }
            // Both mods are independent assemblies. Keep only one flyout open.
            Transform parent = menu.transform.parent;
            for (int i = 0; i < parent.childCount; ++i)
            {
                Transform sibling = parent.GetChild(i);
                if (sibling.name == MenuName) sibling.gameObject.SetActive(false);
            }
            RectTransform panelRect = hud.CategoryPanel.GetComponent<RectTransform>();
            menu.transform.position = panelRect.TransformPoint(
                new Vector3(panelRect.rect.xMax + 3f, panelRect.rect.yMin, 0f));
            menu.transform.SetAsLastSibling();
            menu.SetActive(true);
        }

        private void CreateMenu()
        {
            if (icons.Count == 0) return;
            string[] groups = prefix == "RealRack " ? RackGroups : AtriumGroups;
            Color dark = new Color(0.23f, 0.26f, 0.36f);
            RectTransform root = Tile(prefix.Trim(), hud.CategoryPanel.transform, dark, null);
            launcher = root.gameObject;
            Clickable(root).onClick.AddListener(ToggleMenu);
            launcher.AddComponent<GUIToolTipper>().ToolTipValue = prefix.Trim();
            Sprite cover = null;
            foreach (string suffix in groups)
                if (icons.TryGetValue(prefix + suffix, out cover) && cover != null) break;
            if (cover != null)
                Fit(Tile("Icon", root, Color.white, cover), 1, 1, 1, 1);
            else Caption(root, prefix == "Atrium " ? "AT" : "RR", 13, 0);
            RectTransform tray = Tile(MenuName, root.parent.parent, new Color(0.06f, 0.10f, 0.14f, 0.99f), null);
            menu = tray.gameObject;
            menu.SetActive(false);
            tray.gameObject.AddComponent<LayoutElement>().ignoreLayout = true;
            tray.anchorMin = tray.anchorMax = tray.pivot = Vector2.zero;
            int columns = Math.Min(5, icons.Count);
            int rows = (icons.Count + columns - 1) / columns;
            tray.sizeDelta = new Vector2(6 + columns * 89, 5 + rows * 79);
            int index = 0;
            foreach (string suffix in groups)
            {
                string query = prefix + suffix;
                Sprite icon;
                if (!icons.TryGetValue(query, out icon)) continue;
                RectTransform choice = Tile(query, tray, dark, null);
                choice.anchorMin = choice.anchorMax = choice.pivot = Vector2.zero;
                choice.anchoredPosition = new Vector2(5 + 89 * (index % columns), 5 + 79 * (rows - 1 - index / columns));
                ++index;
                choice.sizeDelta = new Vector2(85, 74);
                if (icon != null) Fit(Tile("Icon", choice, Color.white, icon), 4, 21, 4, 3);
                Caption(choice, suffix, 13, icon == null ? 0 : 21);
                Clickable(choice).onClick.AddListener(delegate { Select(query); });
            }
        }

        private static bool IsCatalogType(BuildDescriptor.BuildType type)
        {
            return type == BuildDescriptor.BuildType.Construction || type == BuildDescriptor.BuildType.Furniture;
        }

        internal static bool IsAtriumGroup(string group)
        {
            const string atriumPrefix = "Atrium ";
            return group != null && group.StartsWith(atriumPrefix, StringComparison.Ordinal) &&
                Array.IndexOf(AtriumGroups, group.Substring(atriumPrefix.Length)) >= 0;
        }

        internal void Refresh(ref BuildButton[] buttons)
        {
            if (unavailable)
                return;
            hud = HUD.Instance;
            if (hud == null || hud.BuildButtonPanel == null ||
                hud.CategoryPanel == null || hud.SearchBar == null)
                return;
            GameObject next = hud.BuildButtonPanel;
            if (next == panel && next.transform.childCount == buttonCount)
                return;

            try
            {
                ClearShortcuts();
                if (buttons == null) buttons = next.GetComponentsInChildren<BuildButton>(true);
                foreach (BuildButton button in buttons)
                {
                    BuildDescriptor original = button.Descriptor;
                    Furniture furniture = original.Furniture;
                    if (!IsCatalogType(original.Type)) continue;
                    string group = furniture != null ? furniture.FunctionCategory : SegmentGroup(button.name);
                    if (string.IsNullOrEmpty(group) || !group.StartsWith(prefix, StringComparison.Ordinal)) continue;
                    if (prefix == "Atrium " && !IsAtriumGroup(group)) continue;
                    if (furniture == null && prefix == "Atrium ")
                    {
                        RefreshSegmentLabel(button, original);
                        original = button.Descriptor;
                    }
                    Sprite icon = button.Thumbnail;
                    if (icon == null && furniture != null) icon = furniture.Thumbnail;
                    if (!icons.ContainsKey(group) || icons[group] == null) icons[group] = icon;
                    string search = original.SearchString ?? "";
                    if (search.IndexOf(group, StringComparison.OrdinalIgnoreCase) < 0) search += " " + group;
                    if (prefix == "RealRack " && furniture != null)
                    {
                        string family = RackSeries(furniture.name.Replace("(Clone)", "").TrimEnd());
                        if (family != null)
                        {
                            List<Variant> variants;
                            if (!series.TryGetValue(family, out variants))
                                series[family] = variants = new List<Variant>();
                            variants.Add(new Variant(button));
                            if (search.IndexOf(family, StringComparison.OrdinalIgnoreCase) < 0) search += " " + family;
                        }
                    }
                    if (search != original.SearchString)
                        button.Descriptor = new BuildDescriptor(original.Type, original.FunctionalCategory,
                            search, furniture, original.Category);
                }
                CreateMenu();
                panel = next;
                buttonCount = next.transform.childCount;
                UpdateVisibility();
            }
            catch (Exception exception)
            {
                ClearShortcuts();
                unavailable = true;
                Debug.LogWarning(prefix + "shortcuts unavailable. " + exception.Message);
            }
        }

        private void ClearShortcuts()
        {
            foreach (var variants in series.Values)
                foreach (Variant item in variants) item.Reset();
            series.Clear();
            if (menu != null) UnityEngine.Object.Destroy(menu);
            if (launcher != null) UnityEngine.Object.Destroy(launcher);
            launcher = menu = null;
            icons.Clear();
        }

        internal void Reset()
        {
            ClearShortcuts();
            hud = null;
            panel = null;
            buttonCount = -1;
            unavailable = false;
        }
    }
}
