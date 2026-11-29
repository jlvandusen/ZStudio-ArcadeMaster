r"""What a libretro core says it can plug into each port (retro_set_environment -> SET_CONTROLLER_INFO), read by
loading the core's DLL: the device names and the numbers RetroArch's input_libretro_device_pN takes. Used to put a
light gun on the right port with the right number (the Zapper, Super Scope, Menacer, Justifier ... differ per core).
  python tools/lib/libretro_probe.py <core.dll>          -> prints port: id name
"""
import ctypes
import json
import sys

RETRO_ENVIRONMENT_SET_CONTROLLER_INFO = 35


class Desc(ctypes.Structure):
    _fields_ = [("desc", ctypes.c_char_p), ("id", ctypes.c_uint)]


class Info(ctypes.Structure):
    _fields_ = [("types", ctypes.POINTER(Desc)), ("num_types", ctypes.c_uint)]


def controller_info(dll_path):
    """[[(id, name), ...] per port] - empty when the core does not say"""
    ports = []
    lib = ctypes.CDLL(dll_path)
    ENV = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_uint, ctypes.c_void_p)

    def env(cmd, data):
        cmd &= 0xFFFF                                   # the experimental / private flags
        if cmd == RETRO_ENVIRONMENT_SET_CONTROLLER_INFO and data and not ports:
            arr = ctypes.cast(data, ctypes.POINTER(Info))
            i = 0
            while i < 16 and arr[i].num_types:
                ports.append([(arr[i].types[k].id, (arr[i].types[k].desc or b"").decode("utf-8", "replace"))
                              for k in range(arr[i].num_types)])
                i += 1
            return True
        return False
    cb = ENV(env)
    lib.retro_set_environment(cb)
    return ports


if __name__ == "__main__":
    print(json.dumps(controller_info(sys.argv[1])))
