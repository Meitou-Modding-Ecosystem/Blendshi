using System.Numerics;
using RaceImport;

namespace RaceImport.Tests;
/// <summary>
/// Tails: the bake's bend poses and the import's tail options.
/// </summary>
public sealed class TailTests
{
    [Theory]
    [InlineData(0, 9, -1f)]
    [InlineData(4, 9, 0f)]
    [InlineData(8, 9, 1f)]
    [InlineData(0, 1, 0f)]
    public void The_poses_bend_from_one_side_to_the_other(int step, int steps, float bend) =>
        Assert.Equal(bend, TailBake.Bend(step, steps), 5);

    [Fact]
    public void A_positive_bend_curls_the_tip_to_plus_x_and_leaves_the_root()
    {
        var tail = Chain();
        var chain = TailBake.Chain(tail);

        Assert.Equal([0, 1, 2], chain);
        var left = TailBake.Skinning(tail, chain, 0.5f);
        var right = TailBake.Skinning(tail, chain, -0.5f);
        var tip = new Vector3(0, -3, 0);
        Assert.Equal(Matrix4x4.Identity, left[0]);
        Assert.True(Vector3.Transform(tip, left[2]).X > 0.5f);
        Assert.True(Vector3.Transform(tip, right[2]).X < -0.5f);
        Assert.Equal(0, Vector3.Transform(new Vector3(0, -1, 0), left[1]).X, 5);
    }

    [Theory]
    [InlineData(new string[0], 6.5f, 9, 30f)]
    [InlineData(new[] { "length=4", "steps=5", "bend=20" }, 4f, 5, 20f)]
    public void The_bake_takes_length_steps_and_bend(string[] arguments, float length, int steps, float bend) =>
        Assert.Equal(new TailOptions(length, steps, bend), TailOptions.Parse(arguments));

    [Theory]
    [InlineData("steps=1")]
    [InlineData("steps=2.5")]
    [InlineData("length=0")]
    [InlineData("wag=3")]
    [InlineData("bend")]
    public void The_bake_refuses_anything_else(string argument) => Assert.Null(TailOptions.Parse([argument]));

    [Fact]
    public void The_fit_takes_lift_and_inset()
    {
        Assert.Equal(new TailFitOptions(0.6f, 0.2f), TailFitOptions.Parse([]));
        Assert.Equal(new TailFitOptions(-0.2f, 0.5f), TailFitOptions.Parse(["lift=-0.2", "inset=0.5"]));
        Assert.Null(TailFitOptions.Parse(["inset=-1"]));
        Assert.Null(TailFitOptions.Parse(["tail=1"]));
    }

    /// <summary>
    /// A tail of three joints hanging straight down a unit apart from the origin.
    /// </summary>
    static SourceBody Chain()
    {
        Vector3[] positions = [new(0, -0.5f, 0), new(0, -1.5f, 0), new(0, -3, 0)];
        return new SourceBody
        {
            Positions = positions,
            Normals = [.. positions.Select(_ => Vector3.UnitZ)],
            Uvs = [.. positions.Select(_ => Vector2.Zero)],
            Indices = [0, 1, 2],
            Influences = [[(0, 1f)], [(1, 1f)], [(2, 1f)]],
            JointNames = ["Bone_000", "Bone_001", "Bone_002"],
            JointParents = [-1, 0, 1],
            JointPositions = [Vector3.Zero, new(0, -1, 0), new(0, -2, 0)],
        };
    }
}
