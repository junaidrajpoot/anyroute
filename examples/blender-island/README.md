# Build a 3D island in Blender with one prompt

Paste one prompt in Claude Code and it builds this low-poly floating island in your open
Blender file, with trees, rocks, a house, a sun and a turning camera.

![The island in Blender](preview.jpg)

## Before you start

1. Open the AnyRoute CC **Admin UI → Plugins & Tools** and click **Connect** on Blender.
2. In Blender, open **Edit → Preferences → Add-ons** and turn on **MCP for Blender**.
3. Save your work and use a **new, empty Blender file**. The prompt deletes every object in
   the open file before it builds.
4. Keep Blender open and start a **new session** in Claude Code.

## The prompt

Click the copy button in the corner of the box, then paste the prompt in Claude Code:

```text
Use the Blender MCP tools to build a low-poly floating island in my open Blender file. Do not use the look tool or take screenshots. I will check the picture myself. Do not write code in the chat.

Rules: Run everything as one Python script with execute_blender_code. Start the script by deleting every object, so running it again never makes duplicates. Every location needs 3 numbers. Find the Principled BSDF node by its type and set only Base Color and Roughness 0.9. Convert the hex colors from sRGB to linear. Use flat shading.

Build:
1. Island_Grass: cylinder, 16 sides, radius 5, height 0.6, center 0,0,-0.3, color #6BBF3A.
2. Island_Rock: cone, 16 sides, bottom radius 0.8, top radius 4.9, height 4.4, center 0,0,-2.8, color #7A5236.
3. Five trees at x,y: (2.8,2.2) (3.4,-0.8) (1.2,-3.2) (-2.6,-2.6) (0.8,3.4). Trunk: 6-sided cylinder, radius 0.18, height 1, center z 0.5, color #6B4226. Leaves: 7-sided cone, radius 0.9, height 2.2, center z 2.1, color #2E8B3D.
4. Five rocks, ico spheres with 1 subdivision, as x,y,radius: (-3.8,-0.4,0.45) (2,0.6,0.3) (-0.6,-1.6,0.3) (-0.9,-4,0.4) (3.2,-2.7,0.45). Center z = radius x 0.6, color #8C8F94.
5. House_Body: box 2 x 2 x 1.6, center -1.5,1.5,0.8, color #C68642. House_Roof: 4-sided cone, radius 1.8, height 1.2, center -1.5,1.5,2.2, rotated 45 degrees on Z, color #B5402F. House_Door: box 0.5 x 0.08 x 1, center -1.5,0.48,0.5, color #4A2C17.
6. Sun light: strength 4, color 1,0.72,0.45, rotation 50,0,20 degrees. World background: color 0.35,0.62,0.9, strength 0.6. View transform: Standard.
7. Empty named CameraRig at 0,0,-1. Camera at 13,-13,4 with a 35 mm lens, pointing at 0,0,-1. Parent it to CameraRig and keep its position. Make it the active camera. Add a driver to CameraRig's Z rotation with the expression (frame-1)*2*pi/240. Frames 1 to 240.

When it finishes, call get_scene_info and tell me in 3 short lines what is really in the scene.
```

Click **Allow** when Claude asks. To see the colors, switch the Blender view to
**Rendered**. Press **Space** to play the camera turn, and **Numpad 0** to look through
the camera.

## If it says "Connected" but nothing happens

- Check that Blender is open and that the **MCP for Blender** add-on is on.
- Start a new session. Tools only appear in sessions that you start after connecting.

Next: [add your first custom skill](../birthday-card/README.md).
