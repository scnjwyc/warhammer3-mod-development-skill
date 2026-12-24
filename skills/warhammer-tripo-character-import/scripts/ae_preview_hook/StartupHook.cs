using System.Collections;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Editors.AnimationMeta.SuperView;
using Editors.Shared.Core.Common.BaseControl;
using GameWorld.Core.Components.Rendering;
using GameWorld.Core.WpfWindow;
using Microsoft.Xna.Framework;
using Shared.Core.PackFiles;
using Shared.Core.ToolCreation;
using Shared.GameFormats.AnimationPack;

// Tripo port AE preview control. Loaded only in the AE child that tools/ae_preview.py starts on
// an inactive Windows desktop. File commands only: no SwitchDesktop, mouse or keyboard
// input, game process or Pack write. The folder project has null source/output packs.
public static class StartupHook
{
    static string Root = "", Project = "";
    static SuperViewViewModel? Scene;
    static string Fragment = "", Slot = "", FragmentPath = "";
    static int SlotIndex;
    static IServiceProvider Services = null!;
    static readonly JsonSerializerOptions Json = new() { WriteIndented = true, IncludeFields = true };

    public static void Initialize()
    {
        Root = Environment.GetEnvironmentVariable("PORT_AE_PREVIEW_ROOT") ?? "";
        Project = Environment.GetEnvironmentVariable("PORT_AE_PREVIEW_PROJECT") ?? "";
        if (Root.Length == 0 || Project.Length == 0) return;
        new Thread(Loop) { IsBackground = true, Name = "Tripo port isolated AE preview control" }.Start();
    }

    static void Write(string name, object value) =>
        File.WriteAllText(Path.Combine(Root, name), JsonSerializer.Serialize(value, Json));

    [MethodImpl(MethodImplOptions.NoInlining)]
    static void Loop()
    {
        string last = "";
        while (true)
        {
            Thread.Sleep(200);
            try
            {
                var app = Application.Current;
                if (app == null || app.Dispatcher.HasShutdownStarted) continue;
                bool ready = app.Dispatcher.Invoke(() =>
                    app.MainWindow?.GetType().FullName == "AssetEditor.Views.MainWindow" && app.MainWindow.IsVisible);
                if (!ready) continue;
                if (Services == null)
                {
                    app.Dispatcher.Invoke(() =>
                    {
                        Services = (IServiceProvider)app.GetType().GetProperty("ServiceProvider")!.GetValue(app)!;
                        var w = app.MainWindow;
                        w.ShowActivated = false; w.Left = 0; w.Top = 0; w.Width = 1600; w.Height = 1000;
                        var t = app.GetType().Assembly.GetType("AssetEditor.Services.IFolderProjectOpenService")!;
                        t.GetMethod("Open")!.Invoke(Services.GetService(t)!, new object[] { Project });
                    });
                    Write("background_ready.json", new { pid = Environment.ProcessId, project = Project, desktopIsolated = true, utc = DateTime.UtcNow });
                }
                string path = Path.Combine(Root, "command.json");
                if (!File.Exists(path)) continue;
                using var document = JsonDocument.Parse(File.ReadAllBytes(path));
                var c = document.RootElement;
                string id = c.GetProperty("id").GetString()!;
                if (id == last) continue;
                last = id;
                // Catch on the UI thread: an exception escaping Dispatcher.Invoke reaches AE's
                // unhandled-exception handler, which opens a modal Error box on the hidden desktop.
                var command = c.Clone();
                (object? result, string? error) outcome = (null, null);
                var op = app.Dispatcher.BeginInvoke(() =>
                {
                    try { outcome = (Execute(command), null); }
                    catch (Exception e) { outcome = (null, e.ToString()); }
                });
                var dismissed = new List<object>();
                var started = DateTime.UtcNow;
                bool blocked = false;
                while (op.Wait(TimeSpan.FromMilliseconds(400)) != System.Windows.Threading.DispatcherOperationStatus.Completed)
                {
                    // A modal AE dialog keeps a nested message loop alive; queued work still runs there.
                    var known = app.Dispatcher.BeginInvoke(System.Windows.Threading.DispatcherPriority.Send, DismissKnownDialog);
                    known.Wait(TimeSpan.FromSeconds(5));
                    if (known.Result != null) dismissed.Add(known.Result);
                    if ((DateTime.UtcNow - started).TotalSeconds > 60) { blocked = true; break; }
                }
                if (blocked)
                {
                    var dump = app.Dispatcher.BeginInvoke(System.Windows.Threading.DispatcherPriority.Send, DumpWindows);
                    dump.Wait(TimeSpan.FromSeconds(10));
                    Write("response.json", new { id, ok = false, error = "Command blocked by a modal AE window", windows = dump.Result, dismissed });
                    continue;
                }
                Write("response.json", outcome.error == null ? new { id, ok = true, outcome.result, dismissed } : new { id, ok = false, outcome.error, dismissed });
            }
            catch (Exception e)
            {
                try { Write("response.json", new { id = last, ok = false, error = e.ToString() }); } catch { }
            }
        }
    }

    // Only this exact AE notice is closed automatically. It comes from the vanilla
    // wef_glade_lord_arrow_01 prop (its wsmodel lacks an entry for one rmv2 lod/part); AE's own
    // OK path then uses the arrow's rmv2 material. Any other dialog still blocks and is dumped.
    const string KnownNotice = "Unable to apply wsmodel file. Mismatch between expected mesh and lod counts.";
    static object? DismissKnownDialog()
    {
        foreach (Window w in Application.Current.Windows)
        {
            if (!w.IsVisible || w.GetType().FullName != "Shared.Ui.BaseDialogs.StandardDialog.MessageDialogWindow") continue;
            var texts = new List<string>();
            void Walk(DependencyObject d)
            {
                if (d is System.Windows.Controls.TextBlock tb && !string.IsNullOrWhiteSpace(tb.Text)) texts.Add(tb.Text);
                for (int i = 0; i < VisualTreeHelper.GetChildrenCount(d); i++) Walk(VisualTreeHelper.GetChild(d, i));
            }
            Walk(w);
            if (Environment.GetEnvironmentVariable("PORT_AE_ALLOW_KNOWN_NOTICE") != "1" || !texts.Any(t => t.StartsWith(KnownNotice))) continue;
            w.Close();
            return new { w.Title, texts, utc = DateTime.UtcNow };
        }
        return null;
    }

    // Read-only snapshot of every AE window: title, visible text and a PNG per window.
    static object DumpWindows()
    {
        var list = new List<object>();
        int n = 0;
        foreach (Window w in Application.Current.Windows)
        {
            var texts = new List<string>();
            void Walk(DependencyObject d)
            {
                if (d is System.Windows.Controls.TextBlock tb && !string.IsNullOrWhiteSpace(tb.Text)) texts.Add(tb.Text);
                else if (d is System.Windows.Controls.TextBox tx && !string.IsNullOrWhiteSpace(tx.Text)) texts.Add(tx.Text);
                for (int i = 0; i < VisualTreeHelper.GetChildrenCount(d); i++) Walk(VisualTreeHelper.GetChild(d, i));
            }
            string? png = null;
            try
            {
                Walk(w);
                if (w.IsVisible && w.ActualWidth > 0)
                {
                    var bmp = new RenderTargetBitmap((int)w.ActualWidth, (int)w.ActualHeight, 96, 96, PixelFormats.Pbgra32);
                    bmp.Render(w);
                    var enc = new PngBitmapEncoder(); enc.Frames.Add(BitmapFrame.Create(bmp));
                    png = $"window_dump_{DateTime.UtcNow:HHmmss}_{n++}.png";
                    using var s = File.Create(Path.Combine(Root, png)); enc.Save(s);
                }
            }
            catch (Exception e) { texts.Add("dump failed: " + e.Message); }
            list.Add(new { type = w.GetType().FullName, w.Title, w.IsVisible, texts = texts.Take(60).ToList(), png });
        }
        return list;
    }

    static T Service<T>() => (T)Services.GetService(typeof(T))!;
    static string Str(JsonElement c, string key, string fallback) =>
        c.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString()! : fallback;

    static object? Get(object o, string name) =>
        o.GetType().GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)!.GetValue(o);
    static void Set(object o, string name, object? value) =>
        o.GetType().GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)!.SetValue(o, value);
    static List<object> Items(object? collection) =>
        collection is IEnumerable e ? e.Cast<object>().ToList() : new List<object>();

    static object Asset() =>
        Items(Get(Scene!, "SceneObjects")).FirstOrDefault() ?? throw new InvalidDataException("Scene has no object");

    static object Execute(JsonElement c)
    {
        var manager = Service<IEditorManager>();
        var files = Service<IPackFileService>();
        string action = c.GetProperty("action").GetString()!;
        switch (action)
        {
            case "scene":
            {
                string model = c.GetProperty("model").GetString()!;
                if (model.Contains("..") || Path.IsPathRooted(model) || !model.StartsWith("variantmeshes/"))
                    throw new InvalidDataException("Model must be a project-relative variantmeshes path");
                if (Scene != null) manager.CloseTool(Scene);
                Scene = (SuperViewViewModel)manager.Create(EditorEnums.SuperView_Editor);
                Scene.Load(new AnimationToolInput { Mesh = files.FindFile(model) ?? throw new FileNotFoundException(model) });
                var game = (WpfGame)Scene.GameWorld!;
                game.SuspendWhenHidden = false; game.FocusOnMouseOver = false;
                // Combat-metadata gizmos (splash spheres, fire/target markers) are editor overlays.
                // Metadata itself stays loaded so prop visibility events still drive the weapons.
                Scene.ShowSplashAttacks = false; Scene.ShowImpactPositions = false;
                Scene.ShowTargetPositions = false; Scene.ShowFirePositions = false;
                var camera = game.GetComponent<ArcBallCamera>();
                camera.LookAt = new Vector3(0, 1f, 0); camera.Zoom = 4.5f;
                camera.Yaw = MathHelper.ToRadians(20); camera.Pitch = MathHelper.ToRadians(-10);
                return SelectSlot(c.GetProperty("fragment").GetString()!, Str(c, "slot", "STAND"),
                    c.TryGetProperty("index", out var i0) ? i0.GetInt32() : 0);
            }
            case "slot":
                return SelectSlot(Str(c, "fragment", Fragment), Str(c, "slot", Slot),
                    c.TryGetProperty("index", out var i1) ? i1.GetInt32() : 0);
            case "slots":
            {
                var sel = Get(Asset(), "FragAndSlotSelection")!;
                return Items(Get(Get(sel, "FragmentSlotList")!, "PossibleValues"))
                    .Cast<AnimationBinEntryGenericFormat>().Select(e => new { e.SlotName, e.AnimationFile, e.MetaFile }).ToList();
            }
            case "time":
                if (Scene!.Player.IsPlaying.Value) Scene.Player.ToggleAnimationPausePlay();
                Scene.Player.PlaybackPositionSeconds = c.GetProperty("seconds").GetSingle();
                return Status();
            case "play":
            {
                bool play = c.GetProperty("enabled").GetBoolean();
                if (Scene!.Player.IsPlaying.Value != play) Scene.Player.ToggleAnimationPausePlay();
                return Status();
            }
            case "camera":
            {
                var game = (WpfGame)Scene!.GameWorld!;
                var camera = game.GetComponent<ArcBallCamera>();
                if (c.TryGetProperty("yaw", out var yaw)) camera.Yaw = MathHelper.ToRadians(yaw.GetSingle());
                if (c.TryGetProperty("pitch", out var pitch)) camera.Pitch = MathHelper.ToRadians(pitch.GetSingle());
                if (c.TryGetProperty("zoom", out var zoom)) camera.Zoom = zoom.GetSingle();
                if (c.TryGetProperty("lookAt", out var at))
                    camera.LookAt = new Vector3(at[0].GetSingle(), at[1].GetSingle(), at[2].GetSingle());
                return new { camera.Yaw, camera.Pitch, camera.Zoom, lookAt = new[] { camera.LookAt.X, camera.LookAt.Y, camera.LookAt.Z } };
            }
            case "follow":
            {
                // Keep a root-motion clip in frame: look at the bone's current ground position.
                var data = (Editors.Shared.Core.Common.SceneObject)Get(Asset(), "Data")!;
                string bone = Str(c, "bone", "bn_pelvis");
                int index = data.Skeleton!.GetBoneIndexByName(bone);
                if (index < 0) throw new InvalidDataException("Bone not found: " + bone);
                var p = data.Skeleton.GetAnimatedWorldTranform(index).Translation;
                var camera = ((WpfGame)Scene!.GameWorld!).GetComponent<ArcBallCamera>();
                float height = c.TryGetProperty("height", out var h) ? h.GetSingle() : camera.LookAt.Y;
                camera.LookAt = new Vector3(p.X, height, p.Z);
                return new { bone, position = new[] { p.X, p.Y, p.Z }, lookAt = new[] { camera.LookAt.X, camera.LookAt.Y, camera.LookAt.Z } };
            }
            case "capture":
            {
                string name = Path.GetFileName(c.GetProperty("name").GetString()!);
                if (!name.EndsWith(".png")) throw new InvalidDataException("PNG only");
                string dir = Path.Combine(Root, Str(c, "dir", "captures"));
                if (Path.GetRelativePath(Root, Path.GetFullPath(dir)).Split(Path.DirectorySeparatorChar).First()==".." || Path.IsPathRooted(Path.GetRelativePath(Root, Path.GetFullPath(dir)))) throw new InvalidDataException("Capture dir must stay under root");
                Directory.CreateDirectory(dir);
                string target = Path.Combine(dir, name);
                if (File.Exists(target)) throw new IOException("Refusing to overwrite " + target);
                var window = Application.Current.MainWindow;
                window.UpdateLayout();
                var bitmap = new RenderTargetBitmap((int)window.ActualWidth, (int)window.ActualHeight, 96, 96, PixelFormats.Pbgra32);
                bitmap.Render(window);
                var encoder = new PngBitmapEncoder();
                encoder.Frames.Add(BitmapFrame.Create(bitmap));
                using (var stream = File.Create(target)) encoder.Save(stream);
                return new { name, bitmap.PixelWidth, bitmap.PixelHeight, time = Scene?.Player.PlaybackPositionSeconds };
            }
            case "status":
                return Status();
            case "windows":
                return DumpWindows();
            case "close":
                Application.Current.Dispatcher.BeginInvoke(new Action(() => Application.Current.Shutdown()));
                return new { closing = true };
        }
        throw new InvalidDataException("Unsupported preview action " + action);
    }

    static object SelectSlot(string fragment, string slot, int index)
    {
        var asset = Asset();
        var data = (Editors.Shared.Core.Common.SceneObject)Get(asset, "Data")!;
        var sel = Get(asset, "FragAndSlotSelection")!;
        var fragList = Get(sel, "FragmentList")!;
        string skeleton = Path.GetFileNameWithoutExtension(data.SkeletonName.Value);
        var fragments = Items(Get(fragList, "PossibleValues")).Cast<IAnimationBinGenericFormat>().ToList();
        var frag = fragments.FirstOrDefault(f => Path.GetFileNameWithoutExtension(f.FullPath) == fragment)
            ?? throw new InvalidDataException($"Fragment {fragment} not offered for skeleton '{skeleton}'; {fragments.Count} fragments available");
        // AE shows a modal box on a skeleton mismatch; refuse before selecting instead.
        if (frag.SkeletonName != skeleton)
            throw new InvalidDataException($"Fragment skeleton {frag.SkeletonName} != mesh skeleton {skeleton}");
        if (!ReferenceEquals(Get(fragList, "SelectedItem"), frag)) Set(fragList, "SelectedItem", frag);
        var slotList = Get(sel, "FragmentSlotList")!;
        var matches = Items(Get(slotList, "PossibleValues")).Cast<AnimationBinEntryGenericFormat>()
            .Where(e => e.SlotName == slot).ToList();
        if (index < 0 || index >= matches.Count)
            throw new InvalidDataException($"Slot {slot}[{index}] missing; {matches.Count} entries");
        Set(slotList, "SelectedItem", matches[index]);
        Fragment = fragment; Slot = slot; SlotIndex = index; FragmentPath = frag.FullPath;
        data.ShowSkeleton.Value = false;
        // Selecting a slot sets the clip but, unlike PreviewAnimation, does not enable the player.
        Scene!.Player.IsEnabled.Value = true;
        if (Scene.Player.IsPlaying.Value) Scene.Player.ToggleAnimationPausePlay();
        Scene.Player.PlaybackPositionSeconds = 0;
        return Status();
    }

    static object? Member(object? o, string name)
    {
        for (var t = o?.GetType(); t != null; t = t.BaseType)
        {
            var f = t.GetField(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.DeclaredOnly);
            if (f != null) return f.GetValue(o);
            var p = t.GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.DeclaredOnly);
            if (p != null) return p.GetValue(o);
        }
        return null;
    }

    static object Status()
    {
        var game = Scene?.GameWorld;
        var presenter = Member(game, "_framePresenter");
        object? asset = Scene == null ? null : Items(Get(Scene, "SceneObjects")).FirstOrDefault();
        var data = asset == null ? null : (Editors.Shared.Core.Common.SceneObject)Get(asset, "Data")!;
        var sel = asset == null ? null : Get(asset, "FragAndSlotSelection");
        return new
        {
            scene = Scene?.DisplayName,
            time = Scene?.Player.PlaybackPositionSeconds,
            playing = Scene?.Player.IsPlaying.Value,
            playerEnabled = Scene?.Player.IsEnabled.Value,
            maxTime = Scene?.Player.SelectedAnimationMaxTime.Value,
            mesh = data?.MeshName.Value,
            skeleton = data?.SkeletonName.Value,
            bones = data?.Skeleton?.BoneCount,
            animation = data?.AnimationName.Value,
            animationFile = sel == null ? null : Get(sel, "AnimationFileName"),
            metaData = sel == null ? null : Get(sel, "MetaDataName"),
            persistentMetaData = sel == null ? null : Get(sel, "MetaDataPersistName"),
            fragment = Fragment, fragmentPath = FragmentPath, slot = Slot, slotIndex = SlotIndex,
            metaItems = data?.MetaDataItems.Select(v => v.GetType().Name).ToList(),
            // D3D11Host increments _renderSequence after each Render(); with asynchronous
            // presentation the frame reaches the WPF image once PresentedSequence catches up.
            renderSequence = Member(game, "_renderSequence"),
            presentedSequence = Member(presenter, "PresentedSequence"),
        };
    }
}
