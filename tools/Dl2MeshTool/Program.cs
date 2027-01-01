using System.Buffers.Binary;
using System.Text;
using Nightrunner.Core.Cast;
using Nightrunner.Core.Mesh;
using Nightrunner.Core.Mesh.ClassReader;
using Nightrunner.Core.Rpack;
using Nightrunner.Core.Texture;
using System.Text.Json;

string packPath = @"E:\SteamLibrary\steamapps\common\Dying Light 2\ph\work\data_platform\pc\assets\common_meshes_pc.rpack";
string stockPackPath = packPath + ".mishty_bak";
if (System.IO.File.Exists(stockPackPath)) packPath = stockPackPath;
string outDir = @"D:\workplace2\DL2\work\dl2_assets\nightrunner";
Directory.CreateDirectory(outDir);

if (args.Length > 0 && (args[0] == "--inject" || args[0] == "--inject-multi"))
{
    string outPack = @"D:\workplace2\DL2\work\output\common_meshes_pc_mishty.rpack";
    var jobs = args[0] == "--inject"
        ? new[] { (target: args.Length > 1 ? args[1] : "player_default_torso_tpp",
                   inter: args.Length > 2 ? args[2] : @"D:\workplace2\DL2\work\dl2_assets\mishty_dl2_interchange.bin",
                   clone: (string?)null) }
        : args.Skip(1).Select(s => { var p = s.Split('|'); return (target: p[0], inter: p[1], clone: p.Length > 2 && p[2].Length > 0 ? p[2] : null); }).ToArray();
    using var pack = RpackFile.Open(packPath);
    var allOverrides = new Dictionary<int, Dictionary<int, byte[]>>();
    var clonedResources = new List<ResourceSpec>();
    foreach (var (targetName, inter, cloneName) in jobs)
    {
    int idx = pack.IndicesOf(RpackFile.EngineFold(Encoding.UTF8.GetBytes(targetName))).Single();
    string outputName = string.IsNullOrEmpty(cloneName) ? targetName : cloneName;
    var parts = MeshDecoder.ReadParts(pack, idx);
    var model = MeshDecoder.Decode(parts);
    Console.WriteLine($"target idx={idx} layout={model.Layout} entities={model.Entities.Length} entries={model.GeometryEntries.Length} mats={model.Materials.Length}");
    var entIdx = model.Entities.ToDictionary(e => MeshModel.Text(e.Name), e => e.Index);
    int fmt = model.GeometryEntries[0].Format;
    Console.WriteLine($"format={fmt} stride={Vertex.Stride(fmt)}");

    var br = new BinaryReader(System.IO.File.OpenRead(inter));
    int nsub = br.ReadInt32();
    var resolved = new List<ResolvedCastMesh>();
    var srcMeshes = new List<CastImportMesh>();
    for (int s = 0; s < nsub; s++)
    {
        int nv = br.ReadInt32(), nf = br.ReadInt32();
        var pos = new float[nv * 3];
        for (int i = 0; i < pos.Length; i++) pos[i] = br.ReadSingle();
        var nrm = new float[nv * 3];
        for (int i = 0; i < nrm.Length; i++) nrm[i] = br.ReadSingle();
        var uv0 = new float[nv * 2];
        for (int i = 0; i < uv0.Length; i++) uv0[i] = br.ReadSingle();
        var bones = new long[nv * 4];
        for (int i = 0; i < bones.Length; i++) bones[i] = br.ReadInt32();
        var weights = new float[nv * 4];
        for (int i = 0; i < weights.Length; i++) weights[i] = br.ReadSingle();
        var faces = new long[nf * 3];
        for (int i = 0; i < faces.Length; i++) faces[i] = br.ReadUInt16();
        var (tan, sign) = Vertex.TangentsFromUv(pos, nrm, uv0, faces);
        string matName = MeshModel.Text(model.Materials[s].Name);
        string mname = $"mishty.e0.s{s}";
        var src = new CastImportMesh
        {
            Name = mname, Positions = pos, Normals = nrm, Tangents = tan, TangentSign = sign,
            Uv0 = uv0, Faces = faces, Weights = weights, Bones = bones, Influences = 4,
            Props = new Dictionary<string, CastProperty>(),
        };
        srcMeshes.Add(src);
        resolved.Add(new ResolvedCastMesh
        {
            Src = src, Entry = 0, Submesh = s, MatchedBy = "name", Format = fmt,
            MaterialName = matName, MaterialSlot = s, MaterialMatchedBy = "bp",
            Positions = pos, Normals = nrm, Tangents = tan, TangentSign = sign,
            Uv0 = uv0, Faces = faces, Weights = weights, Bones = bones,
        });
        Console.WriteLine($"  submesh {s}: verts={nv} faces={nf} mat={matName}");
    }
    br.Close();

    var scene = new CastImportScene
    {
        Path = inter,
        ModelName = targetName,
        Bones = model.Entities.Select(e => new CastImportBone(e.Index, MeshModel.Text(e.Name), e.Parent, null, null, null, e.Index)).ToList(),
        Materials = new Dictionary<ulong, string>(),
        MaterialSlots = new Dictionary<ulong, int>(),
        Meshes = srcMeshes,
    };
    var sidecar = MeshBuild.SidecarFromModel(model);
    var imp = new ResolvedCastImport
    {
        Scene = scene, Sidecar = sidecar, Meshes = resolved,
        EntityMap = Enumerable.Range(0, model.Entities.Length).Select(i => (long)i).ToArray(),
        BonesMatchedBy = "exact",
        BoneChanges = [], NewMaterials = [], Warnings = [],
    };

    var result = MeshRebuild.Rebuild(model, imp, outputName, padIndexPart: true, ignoreBoneChanges: true);
    var problems = MeshRebuild.Verify(result, model, outputName);
    Console.WriteLine("verify problems: " + problems.Count + (problems.Count > 0 ? " -> " + string.Join("; ", problems.Take(5)) : ""));
    Console.WriteLine("report: " + result.Report.ToJsonString());

    var overrides = new Dictionary<int, byte[]>();
    for (int k = 0; k < parts.ByType.Count; k++) { }
    // map part type -> physIndex of this logical resource
    var lg = pack.Logicals[idx];
    for (int k = 0; k < lg.PartCount; k++)
    {
        int pi = (int)lg.FirstPart + k;
        byte t = pack.PartType(pi);
        byte[]? repl = t switch
        {
            MeshDecoder.PartImage => result.Image,
            MeshDecoder.PartFixups => result.Fixups,
            MeshDecoder.PartVertex => result.Vertex,
            MeshDecoder.PartIndex => result.Index,
            MeshDecoder.PartSkin => result.Skin,
            MeshDecoder.PartCloth => result.Cloth,
            _ => null,
        };
        if (repl is not null) overrides[pi] = repl;
        Console.WriteLine($"  phys {pi} type=0x{t:X2} orig={pack.ReadPart(pi).Length} new={repl?.Length.ToString() ?? "keep"}");
    }

        if (!string.IsNullOrEmpty(cloneName))
        {
            var cloneSource = ResourceSpec.FromPack(pack, idx);
            var clonedParts = new List<PartSpec>();
            for (int k = 0; k < cloneSource.Parts.Count; k++)
            {
                int pi = (int)pack.Logicals[idx].FirstPart + k;
                clonedParts.Add(overrides.TryGetValue(pi, out var data)
                    ? cloneSource.Parts[k] with { Data = data }
                    : cloneSource.Parts[k]);
            }
            clonedResources.Add(new ResourceSpec(Encoding.UTF8.GetBytes(cloneName), cloneSource.Type, cloneSource.Flags, clonedParts));
            Console.WriteLine($"cloned rebuilt resource {cloneName} from {targetName}");
        }
        else allOverrides[idx] = overrides;
    }
    var resources = Enumerable.Range(0, pack.Count).Select(i => ResourceSpec.FromPack(pack, i, allOverrides.TryGetValue(i, out var ov) ? ov : null)).ToList();
    resources.AddRange(clonedResources);
    var opts = RpackWriteOptions.FromPack(pack);
    if (clonedResources.Count > 0) opts = opts with { NameBlobOrder = null };
    Console.WriteLine("writing rebuilt pack to " + outPack);
    var rep = RpackWriter.Write(outPack, resources, opts);
    Console.WriteLine("WROTE " + rep.Summary);
    return;
}

if (args.Length > 0 && args[0] == "--sdb")
{
    string sdbPath = @"E:\SteamLibrary\steamapps\common\Dying Light 2\ph\work\data_platform\pc\assets\runtime_dx11.sdb";
    using var sdb = Nightrunner.Core.Sdb.SdbFile.Open(sdbPath);
    var sdbMats = args.Length > 1 ? args.Skip(1).ToArray()
        : new[] { "player_default_torso_tpp.mat", "player_default_torso_detail_tpp.mat", "zipper_a.mat", "player_default_torso_sleeves_tpp.mat" };
    foreach (var name in sdbMats)
    {
        int mi = sdb.MaterialIndex(name);
        Console.WriteLine($"MATERIAL {name} idx={mi}");
        if (mi >= 0)
        {
            var mat = sdb.Material(mi);
            foreach (var t in mat.Textures) Console.WriteLine("   TEX " + t);
            foreach (var r in mat.Routes)
                foreach (var v in r.Variants)
                    foreach (var b in v.Bindings)
                        Console.WriteLine($"   BIND slot={b.Slot} param={b.Parameter} tex={b.Texture} overridden={b.Overridden}");
        }
    }
    return;
}

if (args.Length > 0 && args[0] == "--texinfo")
{
    string texPack = @"E:\SteamLibrary\steamapps\common\Dying Light 2\ph\work\data_platform\pc\assets\common_textures_0_pc.rpack";
    using var tp = RpackFile.Open(texPack);
    string[] names = [
        "player_default_torso_tpp_dif.png", "player_default_torso_tpp_nrm.png",
        "player_default_torso_tpp_ocl.png", "player_default_torso_tpp_rgh.png",
        "player_default_torso_tpp_det.png", "player_default_torso_grf.png",
        "player_default_torso_detail_tpp_dif.png", "player_default_torso_detail_tpp_nrm.png",
        "player_default_torso_detail_tpp_clp.png", "player_default_torso_sleeves_tpp_dif.png",
        "zipper_a_dif.png", "zipper_a_nrm.png", "zipper_a_ocl.png", "zipper_a_clp.png",
    ];
    foreach (var name in names)
    {
        var idxs = tp.IndicesOf(RpackFile.EngineFold(Encoding.UTF8.GetBytes(name)));
        foreach (int idx in idxs)
        {
            var tr = Nightrunner.Core.Texture.TextureResource.Open(tp, idx);
            var h = tr.Header;
            string parts = string.Join(", ", Enumerable.Range(0, tp.Logicals[idx].PartCount).Select(k =>
            {
                int pi = (int)tp.Logicals[idx].FirstPart + k;
                return $"0x{tp.PartType(pi):X2}:off={tp.PartOffset(pi)}:size={tp.Physicals[pi].Size}:direct={tp.PartIsDirect(pi)}:method={tp.Storages[tp.Physicals[pi].StorageIndex].Method}";
            }));
            Console.WriteLine($"{name} idx={idx} {h.Width}x{h.Height} fmt={h.Format}({h.FormatName}) type={h.Type} mips={h.MipCount} pad={tr.LevelPadding} bmp={tr.BitmapSize} problem={tr.PayloadProblem ?? "none"}");
            if (tr.Levels.Count > 0)
            {
                var l0 = tr.Levels[0];
                Console.WriteLine($"   level0: {l0.Width}x{l0.Height} off={l0.Offset} size={l0.Size}");
            }
            Console.WriteLine($"   parts: {parts}");
        }
    }
    return;
}

if (args.Length > 0 && args[0] == "--texdump")
{
    string texPack = @"E:\SteamLibrary\steamapps\common\Dying Light 2\ph\work\data_platform\pc\assets\common_textures_0_pc.rpack";
    string name = args[1], outRaw = args[2];
    using var tp = RpackFile.Open(texPack);
    int idx = tp.IndicesOf(RpackFile.EngineFold(Encoding.UTF8.GetBytes(name))).Single();
    var tr = TextureResource.Open(tp, idx);
    var l0 = tr.Levels[0];
    var img = tr.Decode(l0);
    using (var fs = System.IO.File.Create(outRaw)) fs.Write(img.Bgra);
    Console.WriteLine($"DUMP {name} {img.Width}x{img.Height} fmt={tr.Header.FormatName} bytes={img.Bgra.Length} -> {outRaw}");
    return;
}

if (args.Length > 0 && args[0] == "--texpatch")
{
    string texPack = @"E:\SteamLibrary\steamapps\common\Dying Light 2\ph\work\data_platform\pc\assets\common_textures_0_pc.rpack";
    var job = JsonDocument.Parse(System.IO.File.ReadAllText(args[1])).RootElement;
    bool dry = job.TryGetProperty("dry_run", out var dr) && dr.GetBoolean();
    string backupDir = job.GetProperty("backup_dir").GetString()!;
    Directory.CreateDirectory(backupDir);
    using var tp = RpackFile.Open(texPack);
    using var fs = new FileStream(texPack, FileMode.Open, FileAccess.ReadWrite, FileShare.Read);
    foreach (var p in job.GetProperty("patches").EnumerateArray())
    {
        string name = p.GetProperty("name").GetString()!;
        string rawPath = p.GetProperty("raw").GetString()!;
        int w = p.GetProperty("w").GetInt32(), h = p.GetProperty("h").GetInt32();
        int idx = tp.IndicesOf(RpackFile.EngineFold(Encoding.UTF8.GetBytes(name))).Single();
        var tr = TextureResource.Open(tp, idx);
        var bgra = System.IO.File.ReadAllBytes(rawPath);
        if (bgra.Length < w * h * 4) throw new Exception($"raw too small for {name}");
        byte[] encHeader, encBitmap;
        if (tr.Header.Format == 38u) // RGBA8 uncompressed: raw BGRA payload
        {
            encHeader = tp.ReadPart((int)tp.Logicals[idx].FirstPart);
            encBitmap = bgra;
        }
        else
        {
            var enc = ImgcEncoder.Encode(tr.Header, bgra, w, h);
            encHeader = enc.Header;
            encBitmap = enc.Bitmap;
        }
        int hdrPart = -1, bmpPart = -1;
        var lg = tp.Logicals[idx];
        for (int k = 0; k < lg.PartCount; k++)
        {
            int pi = (int)lg.FirstPart + k;
            byte t = tp.PartType(pi);
            if (t == 0x20) hdrPart = pi;
            else if (t == 0x21) bmpPart = pi;
        }
        long hdrOff = tp.PartOffset(hdrPart), hdrSize = tp.Physicals[hdrPart].Size;
        long bmpOff = tp.PartOffset(bmpPart), bmpSize = tp.Physicals[bmpPart].Size;
        Console.WriteLine($"PATCH {name} {w}x{h} {tr.Header.FormatName} encBitmap={encBitmap.Length} origBitmap={bmpSize} hdrSame={encHeader.SequenceEqual(tp.ReadPart(hdrPart))}");
        if (encBitmap.Length != bmpSize)
        {
            Console.WriteLine($"  SKIP: size mismatch (in-place patch requires identical payload length)");
            continue;
        }
        if (dry) continue;
        string safe = name.Replace('/', '_').Replace('\\', '_');
        fs.Seek(bmpOff, SeekOrigin.Begin);
        var oldBmp = new byte[bmpSize];
        fs.ReadExactly(oldBmp);
        string bk = Path.Combine(backupDir, safe + ".0x21.bin");
        if (!System.IO.File.Exists(bk)) System.IO.File.WriteAllBytes(bk, oldBmp);
        if (!encHeader.SequenceEqual(tp.ReadPart(hdrPart)))
        {
            fs.Seek(hdrOff, SeekOrigin.Begin);
            var oldHdr = new byte[hdrSize];
            fs.ReadExactly(oldHdr);
            System.IO.File.WriteAllBytes(Path.Combine(backupDir, safe + ".0x20.bin"), oldHdr);
            fs.Seek(hdrOff, SeekOrigin.Begin);
            fs.Write(encHeader);
        }
        fs.Seek(bmpOff, SeekOrigin.Begin);
        fs.Write(encBitmap);
        Console.WriteLine($"  WROTE at 0x{bmpOff:X} (+ backup)");
    }
    fs.Flush(true);
    Console.WriteLine("PATCH DONE" + (dry ? " (dry run)" : ""));
    return;
}

string target = args.Length > 0 ? args[0] : "sh_npc_aiden";
using (var pack = RpackFile.Open(packPath))
{
    var idxs = pack.IndicesOf(RpackFile.EngineFold(Encoding.UTF8.GetBytes(target)));
    Console.WriteLine($"target={target} matches={idxs.Length}");
    foreach (int idx in idxs.Take(3))
    {
        Console.WriteLine($"  idx={idx} name={pack.Name(idx)}");
        var parts = MeshDecoder.ReadParts(pack, idx);
        Console.WriteLine("  part types: " + string.Join(", ", parts.ByType.Select(kv => $"0x{kv.Key:X2}:{kv.Value.Length}")));
        var model = MeshDecoder.Decode(parts);
        Console.WriteLine($"  layout={model.Layout} name={model.Name} entities={model.Entities.Length} geomEntries={model.GeometryEntries.Length} materials={model.Materials.Length}");
        foreach (var ge in model.GeometryEntries.Take(6))
            Console.WriteLine($"    geom format={ge.Format} vertexCount={ge.VertexCount} submeshes={ge.Submeshes.Length}");
        Console.WriteLine("  materials: " + string.Join(" | ", model.Materials.Take(12).Select(m => MeshModel.Text(m.Name))));
        string prefix = Path.Combine(outDir, target.Replace('/', '_'));
        var rep = CastExport.WriteFiles(model, target, prefix + ".cast");
        Console.WriteLine($"  wrote {prefix}.cast and .mesh.json; report={rep.Report}");
        if (args.Length > 1 && args[1] == "--roundtrip")
        {
            var built = MeshBuild.Build(parts.ByType, target, prefix + ".cast", System.Text.Json.Nodes.JsonNode.Parse(System.IO.File.ReadAllText(prefix + ".mesh.json"))!.AsObject());
            foreach (var t in new[] { MeshDecoder.PartImage, MeshDecoder.PartFixups, MeshDecoder.PartVertex, MeshDecoder.PartIndex, MeshDecoder.PartSkin })
            {
                var orig = parts.ByType.GetValueOrDefault(t);
                var got = built.Parts.GetValueOrDefault(t);
                Console.WriteLine($"  roundtrip 0x{t:X2}: orig={orig?.Length ?? -1} new={got?.Length ?? -1} identical={(orig is null && got is null) || (orig is not null && got is not null && orig.SequenceEqual(got))}");
            }
            Console.WriteLine("  warnings: " + string.Join("; ", built.Warnings));
        }
    }
}
