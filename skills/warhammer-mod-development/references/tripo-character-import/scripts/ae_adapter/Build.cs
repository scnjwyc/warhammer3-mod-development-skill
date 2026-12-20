using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Xml.Linq;
using Editors.ImportExport.Importing.Importers.GltfToRmv;
using Editors.ImportExport.Importing.Importers.GltfToRmv.Helper;
using Editors.ImportExport.Importing.Importers.PngToDds;
using GameWorld.Core.Animation;
using Microsoft.Xna.Framework;
using Shared.Core.Settings;
using Shared.GameFormats.Animation;
using Shared.GameFormats.RigidModel;
using Shared.GameFormats.RigidModel.MaterialHeaders;
using Shared.GameFormats.RigidModel.Types;
using SharpGLTF.Schema2;
using Color=System.Drawing.Color;
using Rectangle=System.Drawing.Rectangle;

internal static partial class Program {
    sealed record MaterialSpec(string Key,string BaseColour,bool Alpha,string? Normal,string? MaterialMap,string? Mask,bool NonMetalDefaults);

    static int Build(string patch,string root,string manifestPath,string outRoot,string validation){
        var failures=new List<string>();
        void Check(bool ok,string message){if(!ok)failures.Add(message);}
        string Resolve(string p)=>Path.GetFullPath(Path.IsPathRooted(p)?p:Path.Combine(patch,p));

        // ---- manifest ----
        using var doc=JsonDocument.Parse(File.ReadAllBytes(manifestPath));var m=doc.RootElement;
        string glb=Resolve(m.GetProperty("glb").GetString()!);
        string skeletonKey=m.GetProperty("skeleton").GetString()!;
        if(skeletonKey!=SkeletonName)throw new InvalidDataException($"Manifest skeleton {skeletonKey} != {SkeletonName}");
        string asset=PackPath(m.GetProperty("output").GetString()!).TrimEnd('/')+"/";
        string modelName=PackPath(m.GetProperty("model").GetString()!);
        var meshSpecs=m.GetProperty("meshes").EnumerateArray().Select(x=>(name:x.GetProperty("name").GetString()!,material:PackPath(x.GetProperty("material").GetString()!))).ToList();
        var materials=new Dictionary<string,MaterialSpec>();
        foreach(var p in m.GetProperty("materials").EnumerateObject()){
            string key=PackPath(p.Name);
            materials[key]=new(key,Resolve(p.Value.GetProperty("base_colour").GetString()!),p.Value.TryGetProperty("alpha",out var a)&&a.GetBoolean(),
                OptionalPath(p.Value,"normal"),OptionalPath(p.Value,"material_map"),OptionalPath(p.Value,"mask"),
                p.Value.TryGetProperty("nonmetal_defaults",out var nm)&&nm.GetBoolean());
        }
        if(!asset.StartsWith("variantmeshes/")||modelName.Contains('/'))throw new InvalidDataException("output must be under variantmeshes; model must be a filename stem");
        if(meshSpecs.Count==0)throw new InvalidDataException("Manifest has no meshes");
        if(meshSpecs.Select(x=>x.name).Distinct(StringComparer.OrdinalIgnoreCase).Count()!=meshSpecs.Count)throw new InvalidDataException("Duplicate mesh names in manifest");
        foreach(var s in meshSpecs)if(!materials.ContainsKey(s.material))throw new InvalidDataException($"Mesh {s.name} uses undefined material {s.material}");
        foreach(var mat in materials.Values){
            if(!File.Exists(mat.BaseColour))throw new FileNotFoundException("base_colour",mat.BaseColour);
            if(mat.Normal!=null&&!File.Exists(mat.Normal))throw new FileNotFoundException("normal",mat.Normal);
            if(mat.MaterialMap!=null&&!File.Exists(mat.MaterialMap))throw new FileNotFoundException("material_map",mat.MaterialMap);
            if(mat.Mask!=null&&!File.Exists(mat.Mask))throw new FileNotFoundException("mask",mat.Mask);
            if(mat.MaterialMap==null&&!mat.NonMetalDefaults)throw new InvalidDataException("Material "+mat.Key+" needs material_map or explicit nonmetal_defaults=true");
        }
        if(!File.Exists(glb))throw new FileNotFoundException("GLB",glb);

        // ---- skeleton ----
        string src=SourceRoot;
        var skeleton=ReadAnim(Path.Combine(src,"animations/skeletons/"+SkeletonName+".anim"));
        if(skeleton.Header.SkeletonName!=SkeletonName)throw new InvalidDataException("Skeleton header mismatch");
        int boneCount=skeleton.Bones.Length;

        // ---- GLB -> RMV2 on the existing skeleton (Skins.cs campaign pattern) ----
        ModelRoot.Validate(glb);var scene=ModelRoot.Load(glb);
        var sources=RmvMeshBuilder.GetMeshSources(scene);
        var glbNames=sources.Select(s=>s.ModelName).ToList();
        var extra=glbNames.Where(n=>!meshSpecs.Any(s=>string.Equals(s.name,n,StringComparison.OrdinalIgnoreCase))).ToList();
        var absent=meshSpecs.Where(s=>!glbNames.Any(n=>string.Equals(s.name,n,StringComparison.OrdinalIgnoreCase))).Select(s=>s.name).ToList();
        if(extra.Count>0||absent.Count>0)throw new InvalidDataException($"GLB/manifest mesh mismatch. In GLB only: [{string.Join(",",extra)}]; in manifest only: [{string.Join(",",absent)}]");
        foreach(var s in sources){
            if(s.Node.Skin==null)throw new InvalidDataException($"Mesh {s.ModelName} has no skin; every mesh must be skinned to {SkeletonName}");
            for(int j=0;j<s.Node.Skin.JointsCount;j++){
                string jn=s.Node.Skin.GetJoint(j).Joint.Name;
                if(!skeleton.Bones.Any(b=>b.Name==jn))throw new InvalidDataException($"GLB joint {jn} is not a {SkeletonName} bone");
            }
        }
        var settings=new GltfImporterSettings(glb,asset.TrimEnd('/'),null!,GameTypeEnum.Warhammer3,true,false,false,false,false,60,false,SkeletonName,false,GltfSourceForwardDirection.PositiveZ);
        var built=Invoke(typeof(RmvMeshBuilder),"BuildWithSummary",settings,scene,skeleton,SkeletonName,1f,null)!;
        var rmv=(RmvFile)built.GetType().GetProperty("File")!.GetValue(built)!;
        var summary=built.GetType().GetProperty("Summary")?.GetValue(built);
        if(rmv.ModelList[0].Length!=meshSpecs.Count)throw new InvalidDataException($"Builder produced {rmv.ModelList[0].Length} meshes (split over 65535 vertices?), manifest has {meshSpecs.Count}");
        // Order RMV parts by manifest order.
        rmv.ModelList[0]=meshSpecs.Select(s=>rmv.ModelList[0].Single(x=>string.Equals(x.Material.ModelName,s.name,StringComparison.OrdinalIgnoreCase))).ToArray();
        rmv.LodHeaders[0].MeshCount=(uint)rmv.ModelList[0].Length;

        // ---- textures ----
        Assembly.LoadFrom(Path.Combine(Ae,"DirectXTexNet.dll")).GetType("DirectXTexNet.TexHelper")!
            .GetMethod("LoadInstanceFrom")!.Invoke(null,new object[]{Path.Combine(Ae,"DirectXTexNetImpl.dll")});
        var written=new List<object>();
        void Save(string packRel,byte[] bytes){
            string path=Path.Combine(outRoot,packRel.Replace('/',Path.DirectorySeparatorChar));Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            if(File.Exists(path))File.ReadAllBytes(path);
            File.WriteAllBytes(path,bytes);written.Add(new{path=packRel,file=path,bytes=bytes.Length,sha256=Hash(bytes)});
        }
        string tex=asset+"tex/";
        void Texture(string png,string name,TextureType type,bool forceOpaque,bool normal){
            using var stream=new MemoryStream();
            if(forceOpaque){
                using var srcBmp=new Bitmap(png);using var bitmap=srcBmp.Clone(new Rectangle(0,0,srcBmp.Width,srcBmp.Height),PixelFormat.Format32bppArgb);
                var bits=bitmap.LockBits(new Rectangle(0,0,bitmap.Width,bitmap.Height),ImageLockMode.ReadWrite,PixelFormat.Format32bppArgb);
                byte[] px=new byte[bits.Stride*bitmap.Height];Marshal.Copy(bits.Scan0,px,0,px.Length);
                for(int i=3;i<px.Length;i+=4)px[i]=255;
                Marshal.Copy(px,0,bits.Scan0,px.Length);bitmap.UnlockBits(bits);bitmap.Save(stream,ImageFormat.Png);
            }else stream.Write(File.ReadAllBytes(png));
            stream.Position=0;Save(tex+name,PngToDdsImporter.Import(stream,type,GameTypeEnum.Warhammer3,name,normal,.2f).DataSource.ReadData());
        }
        void Solid(string name,TextureType type,Color color,bool normal=false){
            using var bitmap=new Bitmap(4,4);using(var g=Graphics.FromImage(bitmap))g.Clear(color);
            using var stream=new MemoryStream();bitmap.Save(stream,ImageFormat.Png);stream.Position=0;
            Save(tex+name,PngToDdsImporter.Import(stream,type,GameTypeEnum.Warhammer3,name,normal,.2f).DataSource.ReadData());
        }
        foreach(var mat in materials.Values.Where(x=>meshSpecs.Any(s=>s.material==x.Key))){
            Texture(mat.BaseColour,mat.Key+"_base_colour.dds",TextureType.BaseColour,!mat.Alpha,false);
            if(mat.Normal!=null)Texture(mat.Normal,mat.Key+"_normal.dds",TextureType.Normal,false,true);
            if(mat.MaterialMap!=null)Texture(mat.MaterialMap,mat.Key+"_material_map.dds",TextureType.MaterialMap,false,false);
            if(mat.Mask!=null)Texture(mat.Mask,mat.Key+"_mask.dds",TextureType.Mask,false,false);
        }
        Solid("neutral_normal.dds",TextureType.Normal,Color.FromArgb(255,128,128,255),true);
        Solid("neutral_material_map.dds",TextureType.MaterialMap,Color.FromArgb(255,0,255,0));
        Solid("neutral_mask.dds",TextureType.Mask,Color.FromArgb(255,0,0,0));

        // ---- materials ----
        string ColourPath(MaterialSpec s)=>tex+s.Key+"_base_colour.dds";
        string NormalPath(MaterialSpec s)=>s.Normal!=null?tex+s.Key+"_normal.dds":tex+"neutral_normal.dds";
        string MapPath(MaterialSpec s)=>s.MaterialMap!=null?tex+s.Key+"_material_map.dds":tex+"neutral_material_map.dds";
        string MaskPath(MaterialSpec s)=>s.Mask!=null?tex+s.Key+"_mask.dds":tex+"neutral_mask.dds";
        var materialFiles=new Dictionary<string,string>();
        foreach(var mat in materials.Values.Where(x=>meshSpecs.Any(s=>s.material==x.Key))){
            string template=Template(mat.Alpha);
            var xml=XDocument.Parse(File.ReadAllText(template).Replace("utf8","utf-8"));
            xml.Root!.Element("name")!.Value=modelName+"_"+mat.Key;
            foreach(var t in xml.Descendants("texture")){
                string slot=t.Element("slot")!.Value;var source=t.Element("source")!;
                source.Value=slot switch{"t_xml_base_colour"=>ColourPath(mat),"t_xml_normal"=>NormalPath(mat),
                    "t_xml_mask"=>MaskPath(mat),"t_xml_material_map"=>MapPath(mat),_=>source.Value};
            }
            string rel=asset+"materials/"+mat.Key+".xml.material";
            Save(rel,System.Text.Encoding.UTF8.GetBytes(xml.ToString()));materialFiles[mat.Key]=rel;
        }
        var materialReport=new List<object>();
        for(int i=0;i<meshSpecs.Count;i++){
            var part=rmv.ModelList[0][i];var spec=materials[meshSpecs[i].material];var mat=(WeightedMaterial)part.Material;
            mat.ModelName=meshSpecs[i].name;
            mat.IntParams.Set(WeightedParamterIds.IntParams_Alpha_index,spec.Alpha?1:0);
            mat.SetTexture(TextureType.BaseColour,ColourPath(spec));mat.SetTexture(TextureType.Normal,NormalPath(spec));
            mat.SetTexture(TextureType.MaterialMap,MapPath(spec));mat.SetTexture(TextureType.Mask,MaskPath(spec));
            materialReport.Add(new{mesh=mat.ModelName,material=spec.Key,alpha=spec.Alpha,file=materialFiles[spec.Key],textures=mat.GetAllTextures().Select(t=>new{type=t.TexureType.ToString(),path=t.Path})});
        }

        // ---- write RMV2 + wsmodel ----
        rmv.RecalculateOffsets();byte[] rmvBytes=ModelFactory.Create().Save(rmv);
        string rmvRel=asset+modelName+".rigid_model_v2";Save(rmvRel,rmvBytes);
        var ws=new XElement("model",new XAttribute("version","1"),new XElement("geometry",rmvRel),
            new XElement("materials",meshSpecs.Select((s,i)=>new XElement("material",new XAttribute("lod_index","0"),new XAttribute("part_index",i),materialFiles[s.material]))));
        Save(asset+modelName+".wsmodel",System.Text.Encoding.UTF8.GetBytes(ws.ToString()));

        // ---- validation on the readback of the written bytes ----
        var read=ModelFactory.Create().Load(rmvBytes);
        Check(read.Header.SkeletonName==SkeletonName,$"RMV2 skeleton '{read.Header.SkeletonName}' != {SkeletonName}");
        Check(read.Header.LodCount==1,"LOD count "+read.Header.LodCount);
        var meshReport=new List<object>();
        foreach(var part in read.ModelList[0]){
            var verts=part.Mesh.VertexList;string n=part.Material.ModelName;
            Check(verts.Length<=65535,$"{n}: {verts.Length} vertices > 65535");
            int badSum=0,badRange=0,badCount=0;var used=new HashSet<int>();
            foreach(var v in verts){
                Check(float.IsFinite(v.Position.X)&&float.IsFinite(v.Position.Y)&&float.IsFinite(v.Position.Z),n+": non-finite vertex");
                Check(v.BoneWeight.All(float.IsFinite),n+": non-finite weight");
                if(v.WeightCount>4||v.WeightCount==0)badCount++;
                float sum=0;
                for(int k=0;k<v.WeightCount;k++){sum+=v.BoneWeight[k];if(v.BoneWeight[k]>0){if(v.BoneIndex[k]>=boneCount)badRange++;else used.Add(v.BoneIndex[k]);}}
                if(Math.Abs(sum-1)>.01f)badSum++;
            }
            Check(badCount==0,$"{n}: {badCount} vertices with 0 or >4 weights");
            Check(badSum==0,$"{n}: {badSum} vertices with weight sum != 1");
            Check(badRange==0,$"{n}: {badRange} bone indices out of range");
            var lo=new Vector3(float.MaxValue);var hi=new Vector3(float.MinValue);
            foreach(var v in verts){var p=v.GetPosistionAsVec3();lo=Vector3.Min(lo,p);hi=Vector3.Max(hi,p);}
            meshReport.Add(new{name=n,vertices=verts.Length,triangles=part.Mesh.IndexList.Length/3,
                bones=used.OrderBy(x=>x).Select(i=>skeleton.Bones[i].Name).ToArray(),boundsMin=new[]{lo.X,lo.Y,lo.Z},boundsMax=new[]{hi.X,hi.Y,hi.Z},
                badWeightCount=badCount,badWeightSum=badSum,badBoneIndex=badRange});
        }

        // skin test with bridge clips: first / middle / last frame
        var clipChecks=new List<object>();
        string clipsJson=Path.Combine(ValidationRoot,"bridge/clips.json");
        if(!File.Exists(clipsJson))failures.Add("bridge/clips.json missing; run --bridge first");
        else{
            using var cdoc=JsonDocument.Parse(File.ReadAllBytes(clipsJson));
            foreach(var c in cdoc.RootElement.GetProperty("clips").EnumerateArray()){
                if(!c.GetProperty("found").GetBoolean()){failures.Add("Required clip missing: "+c.GetProperty("id").GetString());continue;}
                string id=c.GetProperty("id").GetString()!,source=c.GetProperty("source").GetString()!;
                var anim=ReadAnim(Path.Combine(src,source));
                if(anim.Header.SkeletonName!=SkeletonName){failures.Add($"{id}: clip skeleton {anim.Header.SkeletonName}");continue;}
                var sk=new GameSkeleton(skeleton,new AnimationPlayer());var clip=new AnimationClip(anim,sk);
                int count=clip.DynamicFrames.Count;float maxRadius=0;bool finite=true;
                var frames=new[]{0,(count-1)/2,count-1}.Distinct().ToArray();
                foreach(int f in frames){
                    var frame=AnimationSampler.Sample(f,0,sk,clip);
                    foreach(var part in read.ModelList[0])foreach(var v in part.Mesh.VertexList){
                        var p=Vector3.Zero;for(int k=0;k<v.WeightCount;k++)if(v.BoneWeight[k]>0)p+=Vector3.Transform(v.GetPosistionAsVec3(),frame.BoneTransforms[v.BoneIndex[k]].WorldTransform)*v.BoneWeight[k];
                        if(!float.IsFinite(p.X)||!float.IsFinite(p.Y)||!float.IsFinite(p.Z))finite=false;else maxRadius=Math.Max(maxRadius,p.Length());
                    }
                }
                Check(finite,$"{id}: non-finite skinned vertex");if(Config.TryGetProperty("skin_radius_limit",out var limit))Check(maxRadius<=limit.GetSingle(),$"{id}: skinned radius {maxRadius} exceeds configured limit");
                clipChecks.Add(new{id,source,frames=frames,maxRadius,finite});
            }
        }

        WriteJson(Path.Combine(validation,"readback/geometry.json"),GeometryJson(read,rmvRel));
        var inputs=new List<object>{new{role="glb",path=glb,sha256=HashFile(glb)},new{role="manifest",path=manifestPath,sha256=HashFile(manifestPath)}};
        foreach(var mat in materials.Values){inputs.Add(new{role=mat.Key+".base_colour",path=mat.BaseColour,sha256=HashFile(mat.BaseColour)});if(mat.Normal!=null)inputs.Add(new{role=mat.Key+".normal",path=mat.Normal,sha256=HashFile(mat.Normal)});
            if(mat.MaterialMap!=null)inputs.Add(new{role=mat.Key+".material_map",path=mat.MaterialMap,sha256=HashFile(mat.MaterialMap)});
            if(mat.Mask!=null)inputs.Add(new{role=mat.Key+".mask",path=mat.Mask,sha256=HashFile(mat.Mask)});}
        WriteJson(Path.Combine(validation,"conversion.json"),new{
            passed=failures.Count==0,failures,skeleton=read.Header.SkeletonName,skeletonBones=boneCount,outRoot,assetDirectory=asset,
            inputs,outputs=written,meshes=read.ModelList[0].Length,vertices=read.ModelList[0].Sum(x=>x.Mesh.VertexList.Length),
            triangles=read.ModelList[0].Sum(x=>x.Mesh.IndexList.Length/3),meshDetails=meshReport,materials=materialReport,
            builderSummary=summary==null?(object?)null:JsonSerializer.SerializeToElement(summary,summary.GetType()),clipSkinning=clipChecks,
            aeUiOpened=false,inGameVerified=false});
        foreach(string f in failures)Console.Error.WriteLine("CHECK_FAILED "+f);
        Console.WriteLine($"BUILD {(failures.Count==0?"PASSED":"FAILED")} meshes={read.ModelList[0].Length} vertices={read.ModelList[0].Sum(x=>x.Mesh.VertexList.Length)} out={Path.Combine(outRoot,asset)}");
        return failures.Count==0?0:2;
    }
}
