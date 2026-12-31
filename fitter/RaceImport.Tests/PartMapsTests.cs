using System.Numerics;
using RaceImport;

namespace RaceImport.Tests;

/// <summary>
/// <see cref="PartMaps.Region"/>: which region a body vertex's heaviest bone puts it in, for armour over a hidden body (docs/part-maps.md).
/// </summary>
public sealed class PartMapsTests
{
    /// <summary>
    /// A skeleton's joints where the regions are measured: the pelvis at 10, Spine1 at 12, a forearm from 0 to 4 and its hand at 4.
    /// </summary>
    static readonly Dictionary<string, Vector3> Bones = new()
    {
        ["Bip01 Pelvis"] = new(0, 10, 0), ["Bip01 Spine"] = new(0, 11, 0), ["Bip01 Spine1"] = new(0, 12, 0),
        ["Bip01 L Forearm"] = new(0, 0, 0), ["Bip01 L Hand"] = new(4, 0, 0),
    };

    static int Of(string bone, Vector3 at) => PartMaps.Region(bone, at, Bones);

    [Theory]
    [InlineData("Bip01 Head")]
    [InlineData("Bip01 Neck")]
    [InlineData("Bip01 L Hand")]
    [InlineData("Bip01 L Finger0")]
    [InlineData("Bip01 L Thigh")]
    [InlineData("Bip01 L Calf")]
    [InlineData("Bip01 L Foot")]
    [InlineData("Bip01 L Toe0")]
    public void Head_hands_legs_and_feet_stay_unmarked(string bone) => Assert.Equal(0, Of(bone, Vector3.Zero));

    [Fact]
    public void The_forearm_is_upper_until_the_wrist_then_wrists()
    {
        Assert.Equal(PartMaps.Upper, Of("Bip01 L Forearm", new(2, 0, 0)));
        Assert.Equal(PartMaps.Wrists, Of("Bip01 L Forearm", new(3, 0, 0)));
    }

    [Fact]
    public void The_trunk_below_the_waist_counts_as_hips()
    {
        Assert.Equal(PartMaps.Hips, Of("Bip01 Pelvis", new(0, 10, 0)));
        Assert.Equal(PartMaps.Hips, Of("Bip01 Spine", new(0, 11.5f, 0)));
        Assert.Equal(PartMaps.Upper, Of("Bip01 Spine", new(0, 11.95f, 0)));
        Assert.Equal(PartMaps.Upper, Of("Bip01 Spine2", new(0, 14, 0)));
        Assert.Equal(PartMaps.Upper, Of("Bip01 L UpperArm", new(0, 14, 0)));
    }

    [Fact]
    public void The_added_regions_are_bits_the_game_map_and_Kenshi_Races_leave_free()
    {
        int[] added = [PartMaps.Hips, PartMaps.Wrists, PartMaps.Upper];
        Assert.All(added, bit => Assert.Equal(1, System.Numerics.BitOperations.PopCount((uint)bit)));
        Assert.DoesNotContain(0x200, added);
        Assert.Equal(added.Length, added.Distinct().Count());
    }
}
