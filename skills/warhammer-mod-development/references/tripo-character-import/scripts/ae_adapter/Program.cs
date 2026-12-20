using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.Xna.Framework;
using Shared.ByteParsing;
using Shared.Core.Services;
using Shared.GameFormats.Animation;
using Shared.GameFormats.RigidModel;
using Shared.GameFormats.RigidModel.MaterialHeaders;
using Shared.GameFormats.RigidModel.Types;

// Uses only the user's installed AE libraries. No window/game/Pack is opened.
internal static partial class Program
{
    static string Ae = "", SkeletonName = "", BindSet = "", SourceRoot = "", ValidationRoot = "", ConfigRoot = "";
    static JsonElement Config;
    static readonly JsonSerializerOptions Json = new() { WriteIndented = true };
    [DllImport("kernel32", CharSet = CharSet.Unicode)] static extern bool SetDllDirectory(string directory);

    [STAThread] static int Main(string[] args)
    {
        try
        {
            if (args.Length != 2 || (args[1] != "--bridge" && args[1] != "--build"))
                throw new ArgumentException("Usage: PortAdapter <port.json> --bridge | --build");
            string configPath = Path.GetFullPath(args[0]);
            ConfigRoot = Path.GetDirectoryName(configPath)!;
            using var document = JsonDocument.Parse(File.ReadAllBytes(configPath));
            Config = document.RootElement.Clone();
            Ae = Resolve(Config.GetProperty("ae_directory").GetString()!);
            SkeletonName = Config.GetProperty("skeleton").GetString()!;
            if (Path.GetFileName(SkeletonName) != SkeletonName || SkeletonName.Contains(':') || SkeletonName.Contains('\\'))
                throw new InvalidDataException("skeleton must be a bone-set name");
            SourceRoot = Resolve(Config.GetProperty("source_root").GetString()!);
            ValidationRoot = Resolve(Config.GetProperty("validation_dir").GetString()!);
            AssemblyLoadContext.Default.Resolving += (_, name) =>
            {
                string path = Path.Combine(Ae, name.Name + ".dll");
                return File.Exists(path) ? AssemblyLoadContext.Default.LoadFromAssemblyPath(path) : null;
            };
            if (!SetDllDirectory(Ae)) throw new InvalidOperationException("Could not configure AE native library directory");
            return Run(args[1]);
        }
        catch (Exception e) { Console.Error.WriteLine("FAILED: " + e); return 1; }
    }

    [MethodImpl(MethodImplOptions.NoInlining)] static int Run(string operation)
    {
        new LocalizationManager().LoadLanguage();
        if (operation == "--bridge")
        {
            BindSet = Config.GetProperty("animation_set").GetString()!;
            ClipPlan = Config.GetProperty("clips").EnumerateObject()
                .Select(p => (p.Name, p.Value.EnumerateArray().Select(x => x.GetString()!).ToArray())).ToArray();
            if (ClipPlan.Length == 0 || ClipPlan.Any(p => p.slots.Length == 0))
                throw new InvalidDataException("nonempty clips plan with candidate slots required");
            return Bridge(ConfigRoot, ConfigRoot);
        }
        return Build(ConfigRoot, ConfigRoot, Resolve(Config.GetProperty("manifest").GetString()!),
            Resolve(Config.GetProperty("out_root").GetString()!), ValidationRoot);
    }

    static string Resolve(string path) => Path.GetFullPath(Path.IsPathRooted(path) ? path : Path.Combine(ConfigRoot, path));
    static string? OptionalPath(JsonElement value, string key) =>
        value.TryGetProperty(key, out var path) && path.ValueKind == JsonValueKind.String ? Resolve(path.GetString()!) : null;
    static string Template(bool alpha) => Resolve(Config.GetProperty(alpha ? "alpha_template" : "opaque_template").GetString()!);
    static AnimationFile ReadAnim(string path) => AnimationFile.Create(new ByteChunk(File.ReadAllBytes(path)));
    static float[] Flat(Matrix m) => new[] { m.M11,m.M12,m.M13,m.M14,m.M21,m.M22,m.M23,m.M24,m.M31,m.M32,m.M33,m.M34,m.M41,m.M42,m.M43,m.M44 };
    static string Hash(byte[] bytes) => Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
    static string HashFile(string path) => Hash(File.ReadAllBytes(path));
    static object? Invoke(Type type, string name, params object?[] args) =>
        type.GetMethod(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static)!.Invoke(null, args);
    static string PackPath(string path)
    {
        string value = path.Replace('\\', '/').ToLowerInvariant();
        if (string.IsNullOrWhiteSpace(value) || value.StartsWith('/') || value.Contains(':') ||
            value.Split('/').Any(x => x == ".." || x == "."))
            throw new InvalidDataException("Invalid relative asset path: " + path);
        return value;
    }
    static void WriteJson(string path, object value)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllText(path, JsonSerializer.Serialize(value, Json));
    }
    static bool IsOpaque(IRmvMaterial material) => material is WeightedMaterial w &&
        w.IntParams.TryGet(WeightedParamterIds.IntParams_Alpha_index, out int alpha) ? alpha == 0 : true;
    static object GeometryJson(RmvFile file, string? source = null) => new
    {
        source, skeleton = file.Header.SkeletonName, lod = 0,
        meshes = file.ModelList[0].Select(m =>
        {
            string? colour = (m.Material as WeightedMaterial)?.GetTexture(TextureType.BaseColour)?.Path;
            return new
            {
                name = m.Material.ModelName, baseColour = colour == null ? null : PackPath(colour), opaque = IsOpaque(m.Material),
                vertices = m.Mesh.VertexList.Select(v => new
                {
                    p = new[] { v.Position.X, v.Position.Y, v.Position.Z }, n = new[] { v.Normal.X, v.Normal.Y, v.Normal.Z },
                    uv = new[] { v.Uv.X, v.Uv.Y }, j = v.BoneIndex.Select(j => (int)j).ToArray(), w = v.BoneWeight
                }).ToArray(), indices = m.Mesh.IndexList
            };
        }).ToArray()
    };
}
