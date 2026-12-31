using RaceImport;
using StructureImport;

namespace RaceImport.Tests;

/// <summary>
/// The limb import's spec and the metal it marks in the colour texture's alpha (docs/limbs.md).
/// </summary>
public sealed class LimbImportTests
{
    static string Spec(string extra = "")
    {
        string path = Path.Combine(Path.GetTempPath(), $"blendshi-arm-{Guid.NewGuid():N}.json");
        File.WriteAllText(path, $$"""
            {"name": "mymod_arm", "shoulder": [0, 1.7, 0], "elbow": [0, 1.1, 0], "wrist": [0, 0.5, 0], "scale": 5,
             "sleeve": {"from": 1.55, "below": 1.3, "scale": 6.5}{{extra}}}
            """);
        return path;
    }

    [Fact]
    public void A_spec_loads_with_its_defaults()
    {
        var spec = ArmSpec.Load(Spec());
        Assert.Equal("mymod_arm", spec.Name);
        Assert.Equal(["R"], spec.Sides);
        Assert.Equal(1024, spec.TextureSize);
        Assert.Equal(1.1f, spec.Elbow[1]);
    }

    [Fact]
    public void An_unknown_field_is_refused() => Assert.ThrowsAny<Exception>(() => ArmSpec.Load(Spec(", \"elbows\": [0, 1, 0]")));

    [Fact]
    public void Metal_becomes_the_alpha_the_game_reads_as_metal_and_the_rest_stays_under_it()
    {
        var diffuse = new Rgba(2, 1, (200, 100, 50, 255));
        var metal = new Rgba(2, 1);
        metal.Pixels[0] = 0;      // none
        metal.Pixels[4] = 255;    // all metal
        LimbImport.MarkMetal(new BakedTextures(diffuse, new Rgba(2, 1), metal, false));
        Assert.True(diffuse.Pixels[3] / 255f < 0.04f, $"bare: {diffuse.Pixels[3]}");
        Assert.True(diffuse.Pixels[7] / 255f > 0.14f, $"metal: {diffuse.Pixels[7]}");
        Assert.Equal(200, diffuse.Pixels[4]);
    }
}
