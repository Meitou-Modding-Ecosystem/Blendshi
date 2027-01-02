using System.Numerics;
using RaceImport;

namespace RaceImport.Tests;

/// <summary>
/// <see cref="PartMap.AboveTop"/>: which fitted vertices stay shown above, or in a coat's open collar below, the human part's top
/// (docs/races.md "Part map").
/// </summary>
public sealed class PartMapTests
{
    const uint Chest = 0xFF0000;

    /// <summary>
    /// A human chest part whose top is 15 across the front.
    /// </summary>
    static readonly Vector3[] Human = [new(-0.4f, 15, 0.7f), new(0, 15, 0.7f), new(0.4f, 15, 0.7f), new(0, 14, 0.8f)];

    static readonly uint?[] Parts = [Chest, Chest, Chest, Chest];

    [Fact]
    public void A_point_just_above_the_top_is_shown()
    {
        Assert.True(PartMap.AboveTop(new Vector3(0, 15.2f, 0.7f), Chest, Parts, Human));
        Assert.False(PartMap.AboveTop(new Vector3(0, 15.05f, 0.7f), Chest, Parts, Human));
    }

    [Fact]
    public void Without_a_collar_V_the_chest_below_the_top_is_hidden()
    {
        Assert.False(PartMap.AboveTop(new Vector3(0, 14.5f, 0.8f), Chest, Parts, Human));
    }

    [Fact]
    public void A_collar_V_shows_the_front_middle_and_narrows_downward()
    {
        Assert.True(PartMap.AboveTop(new Vector3(0, 14.5f, 0.8f), Chest, Parts, Human, collarV: 1));
        Assert.True(PartMap.AboveTop(new Vector3(0.25f, 14.8f, 0.8f), Chest, Parts, Human, collarV: 1));
        Assert.False(PartMap.AboveTop(new Vector3(0.4f, 14.5f, 0.8f), Chest, Parts, Human, collarV: 1));
        Assert.False(PartMap.AboveTop(new Vector3(0, 13.9f, 0.8f), Chest, Parts, Human, collarV: 1));
    }

    [Fact]
    public void A_collar_V_leaves_the_back_hidden()
    {
        Assert.False(PartMap.AboveTop(new Vector3(0, 14.8f, -0.8f), Chest, Parts, Human, collarV: 1));
    }
}

/// <summary>
/// <see cref="PartMap.BelowBottom"/>: an upper arm's part ends where the human's own does down the bone, so a short sleeve's hem leaves no hole
/// (docs/races.md "Part map").
/// </summary>
public sealed class PartMapBottomTests
{
    const uint Band = 0xFFFFFF;

    const ushort Arm = 12, Chest = 3;

    /// <summary>
    /// A human whose arm band spans 14.3 to 15 on the arm's bone, a vertex below it grown into the band, and a chest vertex lower still.
    /// </summary>
    static readonly HumanBody Human = new()
    {
        Positions = [new(1.6f, 15, 0), new(1.6f, 14.3f, 0), new(1.6f, 13.6f, 0), new(0, 13, 0.8f)],
        Uvs = [new(0.1f, 0.1f), new(0.1f, 0.1f), new(0.9f, 0.9f), new(0.1f, 0.1f)],
        Bones = [Arm, Arm, Arm, Chest],
        Weights = [[], [], [], []],
        Indices = [],
    };

    static readonly uint?[] Own = [Band, Band, null, Band];

    [Fact]
    public void The_bottom_is_the_lowest_own_mark_on_the_limb()
    {
        var bottoms = PartMap.Bottoms(Human, Own, [Arm]);

        Assert.Equal(14.3f, bottoms[(Arm, Band)]);
        Assert.False(bottoms.ContainsKey((Chest, Band)));
    }

    [Fact]
    public void An_arm_below_the_band_is_shown_and_within_it_hidden()
    {
        var bottoms = PartMap.Bottoms(Human, Own, [Arm]);

        Assert.True(PartMap.BelowBottom(new(1.6f, 13.9f, 0), Arm, Band, bottoms));
        Assert.False(PartMap.BelowBottom(new(1.6f, 14.25f, 0), Arm, Band, bottoms));
    }

    [Fact]
    public void Bones_that_are_no_limb_keep_their_grown_part()
    {
        var bottoms = PartMap.Bottoms(Human, Own, [Arm]);

        Assert.False(PartMap.BelowBottom(new(0, 12, 0.8f), Chest, Band, bottoms));
    }
}
