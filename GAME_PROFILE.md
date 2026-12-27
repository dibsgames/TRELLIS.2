# Local character tooling · security staging

Base [microsoft/TRELLIS.2 at 75fbf018](https://github.com/microsoft/TRELLIS.2/tree/75fbf0183001ed9876c8dbb35de6b68552ee08bd). This profile is for isolated testing. No GPU acceptance test has been completed.

Use a bounded transparent PNG. The profile omits BRIA and the preview renderer. DINOv3 remains access-gated. Review the separate CuBVH NVIDIA licensing question before commercial use. Native component revisions in native-review.json are evidence only. Do not run upstream training scripts, build scripts or the data toolkit.

## Before use

1. Keep this tool outside the Godot project. Use a disposable Linux worker with no secrets, blocked egress, read-only verified code and weights, a private scratch directory and trusted inputs. Offline library flags do not replace OS isolation.
2. Resolve and retest the package versions in audit/advisory-hold.json before deployment. The audit pylock is a hash inventory from the security review, **not an approved production install**. It does not cover every compiled extension. Use separate reviewed environments, including CUDA and native builds. Do not follow upstream installation or demo instructions on this branch.
3. Run `python pinned.py --list` for the expected source repositories, revisions, names and locations. On an authorized staging machine obtain only those files. Place them as regular files under `_reviewed/` using the relative manifest keys. Keep tokens out of this checkout. Reject extra files and symbolic links. Never commit the model directory.
4. Run `python pinned.py`. There are 2 files pending independent review at this revision. A null reviewed digest blocks inference. For gated files, confirm rights, compare against the pinned source, scan the complete bytes and inspect configurations before adding the reviewed SHA-256 through code review. Do not fill the fields merely to pass the check.
5. After clearance use `python example.py cutout.png output.glb` from the repository root. Run one job per process. A failed check is a stop condition. Run the existing independent Godot import and motion tests before accepting assets.

The security changes cover this entry point only. Training code and alternate libraries are outside scope. Do not use this as a service for untrusted uploads.
