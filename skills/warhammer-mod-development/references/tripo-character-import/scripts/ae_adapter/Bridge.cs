using System.IO;
using GameWorld.Core.Animation;
using Microsoft.Xna.Framework;
using Shared.GameFormats.Animation;
using Shared.GameFormats.AnimationPack;
using Shared.GameFormats.AnimationPack.AnimPackFileTypes.Wh3;
using Shared.GameFormats.RigidModel;

internal static partial class Program {
    static (string id,string[] slots)[] ClipPlan = [];

    static int Bridge(string patch,string root){
        string output=Path.Combine(ValidationRoot,"bridge"),clipsDir=Path.Combine(output,"clips");
        Directory.CreateDirectory(clipsDir);
        string src=SourceRoot;

        // 1. skeleton
        string skeletonPath=Path.Combine(src,"animations/skeletons/"+SkeletonName+".anim");
        var skeletonFile=ReadAnim(skeletonPath);
        if(skeletonFile.Header.SkeletonName!=SkeletonName)throw new InvalidDataException("Skeleton header "+skeletonFile.Header.SkeletonName);
        var gameSkeleton=new GameSkeleton(skeletonFile,new AnimationPlayer());
        var bind=gameSkeleton.ConvertToAnimationFrame();
        WriteJson(Path.Combine(output,"skeleton.json"),new{
            skeletonName=skeletonFile.Header.SkeletonName,source=PackPath(Path.GetRelativePath(src,skeletonPath)),sha256=HashFile(skeletonPath),
            bones=skeletonFile.Bones.Select((b,i)=>new{index=i,name=b.Name,parent=b.ParentId,world=Flat(bind.BoneTransforms[i].WorldTransform)})});

        // Optional known-good reference; never required for running this tool.
        int referenceMeshes=0;
        if(OptionalPath(Config,"reference_model") is string reference){
            var model=ModelFactory.Create().Load(File.ReadAllBytes(reference));
            if(model.Header.SkeletonName!=SkeletonName)throw new InvalidDataException("Reference skeleton mismatch");
            referenceMeshes=model.ModelList[0].Length;
            WriteJson(Path.Combine(output,"reference_geometry.json"),GeometryJson(model,reference));
        }

        // 3. animation set
        string binRel="animations/database/battle/bin/"+BindSet+".bin";
        var tables=new List<object>();var slots=new List<(string table,uint id,string name,float weight,List<(string anim,string meta,string sound,bool exists)> refs)>();
        var visited=new HashSet<string>();var queue=new Queue<string>();queue.Enqueue(binRel);
        while(queue.Count>0){
            string rel=queue.Dequeue();if(!visited.Add(rel))continue;
            string full=Path.Combine(src,rel);
            if(!File.Exists(full)){tables.Add(new{path=rel,exists=false});continue;}
            var table=new AnimationBinWh3(rel,File.ReadAllBytes(full));
            tables.Add(new{path=rel,exists=true,sha256=HashFile(full),version=table.TableVersion,subVersion=table.TableSubVersion,table.Name,
                mountBin=table.MountBin,unknown=table.Unknown,skeleton=table.SkeletonName,locomotionGraph=table.LocomotionGraph,slots=table.AnimationTableEntries.Count});
            if(table.SkeletonName!=SkeletonName)throw new InvalidDataException($"Bin {rel} skeleton {table.SkeletonName}");
            // MountBin / Unknown are the only reference fields in a v4 table; follow them if set.
            foreach(string link in new[]{table.MountBin,table.Unknown}.Where(s=>!string.IsNullOrWhiteSpace(s))){
                string l=link.EndsWith(".bin")?link:"animations/database/battle/bin/"+link+".bin";queue.Enqueue(l);
            }
            foreach(var e in table.AnimationTableEntries){
                string name=AnimationSlotTypeHelperWh3.GetInstance().TryGetFromId((int)e.AnimationId)?.Value??("UNKNOWN_"+e.AnimationId);
                slots.Add((rel,e.AnimationId,name,e.SelectionWeight,e.AnimationRefs.Select(r=>(r.AnimationFile,r.AnimationMetaFile,r.AnimationSoundMetaFile,
                    !string.IsNullOrEmpty(r.AnimationFile)&&File.Exists(Path.Combine(src,r.AnimationFile)))).ToList()));
            }
        }
        var slotJson=slots.Select(s=>new{table=s.table,id=s.id,slot=s.name,selectionWeight=s.weight,
            instances=s.refs.Select(r=>new{anim=r.anim,meta=r.meta,sound=r.sound,animExists=r.exists,
                metaExists=string.IsNullOrEmpty(r.meta)?(bool?)null:File.Exists(Path.Combine(src,r.meta)),
                soundExists=string.IsNullOrEmpty(r.sound)?(bool?)null:File.Exists(Path.Combine(src,r.sound))})}).ToList();
        int refs=slots.Sum(s=>s.refs.Count),present=slots.Sum(s=>s.refs.Count(r=>r.exists));
        var missing=slots.SelectMany(s=>s.refs.Where(r=>!r.exists).Select(r=>new{slot=s.name,anim=r.anim})).ToList();
        var missingMeta=slots.SelectMany(s=>s.refs.Where(r=>!string.IsNullOrEmpty(r.meta)&&!File.Exists(Path.Combine(src,r.meta))).Select(r=>new{slot=s.name,meta=r.meta})).ToList();
        WriteJson(Path.Combine(output,"animation_set.json"),new{root=binRel,tables,slotCount=slots.Count,distinctSlotNames=slots.Select(s=>s.name).Distinct().Count(),
            instanceCount=refs,instancesWithLocalAnim=present,distinctAnims=slots.SelectMany(s=>s.refs).Select(r=>r.anim).Distinct().Count(),
            missingAnims=missing,missingMeta,slots=slotJson});
        Console.WriteLine($"ANIMSET slots={slots.Count} instances={refs} local={present} missingAnim={missing.Count} missingMeta={missingMeta.Count}");

        // 4. clip selection + sampling
        var clipRecords=new List<object>();
        foreach(var(id,candidates)in ClipPlan){
            (string slot,string anim,float weight)? chosen=null;
            foreach(string want in candidates){
                var entry=slots.Where(s=>s.name==want&&s.refs.Any(r=>r.exists)).OrderByDescending(s=>s.weight).FirstOrDefault();
                if(entry.name==null)continue;
                var r=entry.refs.First(r=>r.exists);chosen=(want,r.anim,entry.weight);break;
            }
            if(chosen==null){Console.WriteLine("CLIP_MISSING "+id+" (no slot among "+string.Join(",",candidates)+")");clipRecords.Add(new{id,found=false,candidates});continue;}
            string animFull=Path.Combine(src,chosen.Value.anim);var anim=ReadAnim(animFull);
            if(anim.Header.SkeletonName!=SkeletonName)throw new InvalidDataException($"Clip {chosen.Value.anim} skeleton {anim.Header.SkeletonName}");
            var sk=new GameSkeleton(skeletonFile,new AnimationPlayer());var clip=new AnimationClip(anim,sk);
            int frames=clip.DynamicFrames.Count,bones=skeletonFile.Bones.Length;
            string skinPath=Path.Combine(clipsDir,id+"_skin.bin"),worldPath=Path.Combine(clipsDir,id+"_world.bin");
            using(var skin=new BinaryWriter(File.Create(skinPath)))using(var world=new BinaryWriter(File.Create(worldPath))){
                skin.Write(frames);skin.Write(bones);world.Write(frames);world.Write(bones);
                for(int f=0;f<frames;f++){
                    var sampled=AnimationSampler.Sample(f,0,sk,clip);
                    for(int b=0;b<bones;b++){
                        Matrix s=sampled.BoneTransforms[b].WorldTransform;
                        Matrix w=sk.GetWorldTransform(b)*s; // bind world * (invBind * animWorld) = animWorld
                        foreach(float v in Flat(s)){if(!float.IsFinite(v))throw new InvalidDataException("Non-finite skin "+id);skin.Write(v);}
                        foreach(float v in Flat(w)){if(!float.IsFinite(v))throw new InvalidDataException("Non-finite world "+id);world.Write(v);}
                    }
                }
            }
            clipRecords.Add(new{id,found=true,slot=chosen.Value.slot,selectionWeight=chosen.Value.weight,source=chosen.Value.anim,sourceSha256=HashFile(animFull),
                animVersion=anim.Header.Version,skeleton=anim.Header.SkeletonName,animBones=anim.Bones.Length,frames,fps=anim.Header.FrameRate,duration=anim.Header.AnimationTotalPlayTimeInSec,bones,
                skin=Path.GetFileName(skinPath),skinSha256=HashFile(skinPath),world=Path.GetFileName(worldPath),worldSha256=HashFile(worldPath)});
            Console.WriteLine($"CLIP {id} {chosen.Value.slot} {chosen.Value.anim} frames={frames}");
        }
        WriteJson(Path.Combine(output,"clips.json"),new{skeleton=SkeletonName,layout="int32 frames, int32 bones, frames*bones*16 float32 (XNA M11..M44, row-vector)",
            skinMeaning="AnimationSampler.Sample WorldTransform = inverseBind * animatedWorld",worldMeaning="animatedWorld (bind world * skin)",clips=clipRecords});
        Console.WriteLine($"BRIDGE bones={skeletonFile.Bones.Length} referenceMeshes={referenceMeshes} clips={clipRecords.Count}");
        return clipRecords.Count==ClipPlan.Length && clipRecords.All(c=>(bool)c.GetType().GetProperty("found")!.GetValue(c)!) ? 0 : 2;
    }
}
