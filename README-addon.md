# Install only the Blendshi add-on

This page installs Blendshi's add-on in Blender and nothing else. It skips building the scene from your Kenshi install. Use it to:

- Use Blendshi on models that aren't on the game's man. Tattoos work on any mesh with a UV map and a colour texture.
- Open a Blendshi scene someone else made.
- Build the scene later with the Kenshi tab's **Build the rig** button.

For the full setup, see [README.md](README.md).

You need Blender 4.2 or newer, from <https://www.blender.org/download/>.

## 1. Get the add-on's zip

Download the zip for your system from the [releases](https://github.com/Meitou-Modding-Ecosystem/Blendshi/releases):
`blendshi-<version>-windows-x64.zip`, `-linux-x64`, `-macos-arm64` (Apple silicon) or `-macos-x64` (Intel Macs). Don't unzip it. Each holds
the race fitter built for that system, so Fit as a race needs nothing else.

To build them yourself, see [README.md](README.md#build-the-add-on-from-source). GitHub's *Code > Download ZIP* is not the add-on: Blender
refuses it.

## 2. Install it in Blender

1. Edit > Preferences > Get Extensions.
2. Open the menu at the top right (v) and pick **Install from Disk**.
3. Pick the zip.

Blendshi is now in Edit > Preferences > Add-ons, and its **Kenshi** tab is in the 3D view's sidebar (N).

To update it, install the newer zip the same way, or get updates inside Blender (below). To remove it, use Edit > Preferences > Add-ons >
Blendshi > Uninstall.

### Get updates inside Blender

Instead of downloading zips, add Blendshi's releases as a repository; Blender then installs the build for your system and offers each new
version:

1. Edit > Preferences > Get Extensions, open **Repositories** at the top right and pick **+ > Add Remote Repository**.
2. URL: `https://github.com/Meitou-Modding-Ecosystem/Blendshi/releases/latest/download/index.json`. Tick **Check for Updates on Startup**.
3. Search for Blendshi in Get Extensions and click **Install**. New versions show there as updates.

## 3. Optional settings

Edit > Preferences > Add-ons > Blendshi. They also say whether Blendshi found Kenshi, Motion Lab and its race fitter.

| Setting | Needed for |
| --- | --- |
| *Kenshi folder* | Build the rig, Export to Kenshi and Import from Kenshi read the game's files. Blendshi looks in `KENSHI_PATH`, Steam's libraries and the usual GOG folders on its own. Set this only if it finds nothing. |
| *Extra clip files* | Other animation files whose clips come with each rig built, split by `;` ([guide](docs/guide.md#import-clips-from-a-skeleton)). |
| *Motion Lab folder* | Export clip to Kenshi only ([guide](docs/guide.md#export-clip-to-kenshi)). |

Leave a setting empty if you don't use its feature.

## Tattoos without the rest

1. Open any file with a mesh that has a UV map and a colour image texture.
2. Kenshi tab > **Tattoos**: drag a PNG onto the mesh, slide it into place, and set **Curve** to wrap it round.
3. **Apply to texture** paints it in. **Export for Meitoos** writes it for [Meitoos](https://github.com/Meitou-Modding-Ecosystem/Meitoos),
   a Meitou mod that lays tattoos on characters in the game. Its page says where to put the files.

[docs/guide.md#tattoos](docs/guide.md#tattoos) has the details.
