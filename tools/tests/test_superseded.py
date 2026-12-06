"""The stock Cemu loses to our cemu-am when both are in the root emulators folder (catalog supersededBy)."""
import importlib.util
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
spec = importlib.util.spec_from_file_location("ndl", os.path.join(TOOLS, "New-DirectLaunchers.py"))
ndl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ndl)


def test_stock_cemu_superseded_when_cemu_am_beside_it():
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "cemu"))
        assert not ndl.superseded(os.path.join(root, "cemu", "Cemu.exe"))
        os.makedirs(os.path.join(root, "cemu-am"))
        assert ndl.superseded(os.path.join(root, "cemu", "Cemu.exe"))
        assert not ndl.superseded(os.path.join(root, "cemu-am", "Cemu.exe"))


def test_pick_prefers_cemu_am():
    with tempfile.TemporaryDirectory() as root:
        exes = []
        for d in ("cemu", "cemu-am"):
            os.makedirs(os.path.join(root, d))
            exe = os.path.join(root, d, "Cemu.exe")
            open(exe, "w").close()
            exes.append(exe)

        class C:
            disc = {"emulators": [{"emulator": "cemu", "exe": x} for x in exes]}
            pref = staticmethod(lambda exe: 0)
        pick = ndl.pick_standalone(C, "wiiu")
        assert pick and os.path.basename(os.path.dirname(pick[0])) == "cemu-am"
