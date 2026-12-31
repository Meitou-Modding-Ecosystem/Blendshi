using StructureImport;

namespace RaceImport;

/// <summary>
/// <c>RaceImport limb</c>: a <c>.glb</c> of a right arm as prosthetic arms for the game's men and women, right and left (docs/limbs.md).
/// </summary>
public static class LimbImport
{
    /// <summary>
    /// Writes <c>&lt;name&gt;_&lt;R|L&gt;_&lt;male|female&gt;.mesh</c>, <c>&lt;name&gt;_d.dds</c> and <c>&lt;name&gt;_n.dds</c> into the output
    /// folder, and a line for each mesh.
    /// </summary>
    public static string Import(string specPath, string modelPath, string game, string outFolder)
    {
        var spec = ArmSpec.Load(specPath);
        var model = GlbScene.Load(modelPath).Single();
        Directory.CreateDirectory(outFolder);
        var lines = new List<string>();
        foreach (string side in spec.Sides)
        {
            foreach (var (skeletonName, sex) in new[] { (WornItem.MaleSkeleton, "male"), (WornItem.FemaleSkeleton, "female") })
            {
                string skeleton = WornItem.FindFile(game, skeletonName) ?? throw new FileNotFoundException($"{game}: no {skeletonName}");
                var body = new BodySkin(Path.Combine(game, "data", "character", "meshes", "human", $"human_{sex}.mesh"));
                var (mesh, skin) = ArmFitter.Fit(model, spec, side, skeleton, body);
                string file = $"{spec.Name}_{side}_{sex}.mesh";
                OgreMeshWriter.Write(mesh, MeshMath.Tangents(mesh), Path.Combine(outFolder, file), skin);
                var (min, max) = MeshMath.Bounds([mesh]);
                lines.Add($"{file}: {mesh.Vertices.Count} vertices, {mesh.Indices.Count / 3} triangles, {min:0.00} to {max:0.00}");
            }
        }

        var baked = TextureBaker.Bake(model.Look, spec.TextureSize);
        MarkMetal(baked);
        var textures = TextureBaker.Write(baked, outFolder, spec.Name);
        File.Delete(Path.Combine(outFolder, textures.Metal)); // a limb's material has no metalness map
        return string.Join(Environment.NewLine, lines);
    }

    /// <summary>
    /// The game takes a limb for metal where its diffuse alpha is above 0.04, fully from 0.14 (engine surfaceMetal): the alpha says where the
    /// model's is.
    /// </summary>
    public static void MarkMetal(BakedTextures textures)
    {
        const float None = 0.02f, All = 0.16f, Least = 0.12f, Full = 0.4f;
        var metal = textures.Metal.Resized(textures.Diffuse.Width, textures.Diffuse.Height);
        for (int i = 0; i < metal.Pixels.Length; i += 4)
        {
            float share = Math.Clamp((metal.Pixels[i] / 255f - Least) / (Full - Least), 0, 1);
            textures.Diffuse.Pixels[i + 3] = (byte)MathF.Round(255 * (None + share * (All - None)));
        }
    }
}
