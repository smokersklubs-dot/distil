"""Append only the guest profile helper and lifecycle changes to a private RAM copy."""
from pathlib import Path
import shutil
import subprocess
import tempfile
from scripts.vps_campaign import require


def lifecycle(source):
    for old, new in (
        ("deadline=time.monotonic()+45", "deadline=time.monotonic()+180"),
        ("    with tempfile.TemporaryDirectory() as profile:",
         "    from scripts.vm_profile import private_profile\n    with private_profile() as profile:"),
        ("        return exercise(call)",
         '        result=exercise(call)\n        session=None\n        call("Browser.close")\n        return result'),
        ("            for _ in range(30):", "            for _ in range(400):"),
    ):
        require(source.count(old) == 1, "Unrecognized Chrome lifecycle")
        source = source.replace(old, new)
    compile(source, "business_artifacts.py", "exec")
    return source


def initrd():
    original = Path("/work/scripts/business_artifacts.py")
    require(original.is_file() and not original.is_symlink(), "Missing image source")
    output = Path("/tmp/guest.cpio")
    with tempfile.TemporaryDirectory() as folder, output.open("xb") as stream:
        with Path("/vm/root.cpio").open("rb") as source:
            shutil.copyfileobj(source, stream)
        stream.flush()
        target = Path(folder) / "work/scripts"
        target.mkdir(parents=True)
        (target / original.name).write_text(lifecycle(original.read_text()))
        shutil.copyfile(Path(__file__).with_name("profile.py"), target / "vm_profile.py")
        subprocess.run(["cpio", "--quiet", "-o", "-H", "newc", "--owner=0:0", "--reproducible"],
                       cwd=folder, input=b"work/scripts/vm_profile.py\nwork/scripts/business_artifacts.py\n",
                       stdout=stream, check=True, timeout=15)
    return str(output)
