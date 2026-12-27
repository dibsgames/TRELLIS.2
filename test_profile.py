"""Run from a patched checkout with python test_profile.py."""
import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path
import pinned as p


def container(changes=None):
    info = {"asset":{"version":"2.0"},"buffers":[{"byteLength":4}],
            "images":[{"mimeType":"image/png","bufferView":0}],
            "scenes":[{}],"meshes":[{}]}
    info.update(changes or {})
    body = json.dumps(info).encode()
    body += b" " * (-len(body) % 4)
    return (struct.pack("<4sIII4s", b"glTF",2,32+len(body),len(body),b"JSON") +
            body + struct.pack("<I4s",4,b"BIN\0") + bytes(4))


class GateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = self.root / "item"
        self.model.write_bytes(b"good")
        sha = hashlib.sha256(b"good").hexdigest()
        self.record = dict(size=4,published=sha,reviewed_sha256=sha)
        self.items = {"item":self.record}

    def verify(self):
        return p.verify(self.root,self.items)

    def test_digest(self):
        self.assertEqual(self.verify(),1)
        self.model.write_bytes(b"evil")
        self.assertRaises(ValueError,self.verify)

    def test_git_blob(self):
        self.record.update(published="",blob=hashlib.sha1(b"blob 4\0good",usedforsecurity=False).hexdigest())
        self.assertEqual(self.verify(),1)
        self.record.update(blob="1"*40)
        self.assertRaises(ValueError,self.verify)

    def test_pending(self):
        self.record.update(reviewed_sha256=None)
        self.assertRaisesRegex(ValueError,"independent review",self.verify)

    def test_review_changed(self):
        self.record.update(reviewed_sha256="0"*64)
        self.assertRaises(ValueError,self.verify)

    def test_incomplete(self):
        self.model.unlink()
        self.assertRaises(ValueError,self.verify)

    def test_unexpected(self):
        (self.root/"extra.py").write_text("")
        self.assertRaises(ValueError,self.verify)

    def test_link(self):
        self.model.unlink()
        self.model.symlink_to(Path(__file__).absolute())
        self.assertRaises(ValueError,self.verify)

    def test_no_overwrite(self):
        self.assertRaises(FileExistsError,p.publish,self.model,b"evil")
        self.assertEqual(self.model.read_bytes(),b"good")

    def test_glb_structure(self):
        p.check_glb(container())
        self.assertRaises(ValueError,p.check_glb,container()[:-1])
        for unsafe in ({"nested":{"uri":"../file"}},{"script":"code"},{"extensionsRequired":["E"]}):
            self.assertRaises(ValueError,p.check_glb,container(unsafe))

    def test_rig_required(self):
        self.assertRaises(ValueError,p.check_glb,container(),True)
        p.check_glb(container({"skins":[{}],"nodes":[{"skin":0}]}), True)

    def test_manifest(self):
        for name, r in p.FILES.items():
            self.assertNotIn("..",Path(name).parts)
            self.assertFalse(Path(name).is_absolute())
            self.assertRegex(r["revision"],"^[a-f0-9]{40}$")
            self.assertRegex(r["blob"],"^[a-f0-9]{40}$")
            if r["reviewed_sha256"] and r["published"]:
                self.assertEqual(r["reviewed_sha256"],r["published"])
        self.assertRaises(ValueError,p.local,"../other")


if __name__ == "__main__":
    unittest.main()
