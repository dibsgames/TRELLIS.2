"""Image-to-GLB profile without web UI, BRIA or environment renderer."""
import argparse
from pathlib import Path
import pinned

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("target", type=Path)
args = parser.parse_args()
if args.target.suffix != ".glb" or args.target.exists():
    parser.error("Provide a new .glb output")
if args.source.is_symlink() or not args.source.is_file() or args.source.stat().st_size > 16 * 1024**2:
    parser.error("Invalid image file")
from PIL import Image
with Image.open(args.source, formats=["PNG"]) as im:
    if im.mode != "RGBA" or im.n_frames != 1 or max(im.size) > 4096 or min(im.size) < 64:
        parser.error("Use a single 64–4096 pixel RGBA cutout")
    alpha = im.getchannel("A")
    if alpha.getextrema() != (0, 255):
        parser.error("Use a cutout with a transparent background and opaque foreground")
    image = im.copy()
pinned.offline()
from trellis2.pipelines import Trellis2ImageTo3DPipeline
import o_voxel
pipeline = Trellis2ImageTo3DPipeline.from_pretrained(str(pinned.ROOT))
pipeline.cuda()
mesh = pipeline.run(image)[0]
mesh.simplify(16777216)

glb = o_voxel.postprocess.to_glb(
    vertices            =   mesh.vertices,
    faces               =   mesh.faces,
    attr_volume         =   mesh.attrs,
    coords              =   mesh.coords,
    attr_layout         =   mesh.layout,
    voxel_size          =   mesh.voxel_size,
    aabb                =   [[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
    decimation_target   =   12800,
    texture_size        =   2048,
    remesh              =   True,
    remesh_band         =   1,
    remesh_project      =   0,
    verbose             =   True
)
raw = glb.export(file_type="glb", extension_webp=False)
pinned.check_glb(raw)
pinned.publish(args.target, raw)
