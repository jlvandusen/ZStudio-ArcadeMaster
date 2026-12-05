r"""Builds catalog/staging.json: the systems (live pedestal folders + launchers) and their BIOS, with MD5s taken ONLY
from libretro System.dat and Batocera's batocera-systems list (as shipped in RetroBat). Never invents a hash.
  python gen_staging.py <System.dat> <batocera-bios.json> <collections dir> <out json>
"""
import json, os, re, sys

sysdat, batj, cols, out = sys.argv[1:5]

# ---- hash sources
LR = {}   # path (lower, '/' sep, no 'bios/') -> set(md5)
for line in open(sysdat, encoding="utf-8"):
    m = re.search(r'rom \( name ("([^"]*)"|(\S+)) size (\d+) crc \w+ md5 ([0-9a-f]{32})', line)
    if m:
        name = (m.group(2) or m.group(3)).lower()
        LR.setdefault(name, {})[m.group(5)] = int(m.group(4))
BT = {}
for sysk, v in json.load(open(batj, encoding="utf-8")).items():
    for b in v["biosFiles"]:
        if b["md5"]:
            BT.setdefault(re.sub(r"^bios/", "", b["file"]).lower(), set()).add(b["md5"].lower())

used = {"libretro": 0, "batocera": 0}


def hashes(*names):
    """known-good MD5s for this file under any of these names (System.dat path or Batocera path)"""
    out, size = [], None
    for n in names:
        n = n.lower()
        for md5, sz in LR.get(n, {}).items():
            if md5 not in [o["md5"] for o in out]:
                out.append({"md5": md5, "from": "libretro System.dat"}); used["libretro"] += 1
            size = sz
        for md5 in sorted(BT.get(n, ())):
            if md5 not in [o["md5"] for o in out]:
                out.append({"md5": md5, "from": "Batocera bios list"}); used["batocera"] += 1
    return out, size


def F(path, *alias, strict=True, also=(), to=(), place=None, kind="file", note=None):
    """one file (or folder) the cabinet keeps under <root>\\<path>"""
    path = path.replace("\\", "/")
    names = [path] + list(alias)
    md5, size = hashes(*names) if kind == "file" else ([], None)
    d = {"path": "bios/" + path if not path.startswith("saves/") else path, "kind": kind}
    if md5:
        d["md5"] = md5
    if size:
        d["size"] = size
    if kind == "file" and not md5:
        d["check"] = "present"          # no standard hash exists (keys, firmware, a disk image): only that it is there
    elif not strict:
        d["check"] = "md5-or-present"   # a zip / dump that differs between MAME versions: another hash = "not on the list"
    if also:
        d["also"] = [a if a.startswith(("emulators/", "saves/", "bios/")) else "bios/" + a for a in also]
    if to:
        d["to"] = list(to)
    if place:
        d["place"] = place
    if note:
        d["note"] = note
    return d


def G(gid, title, need, rule, files, note=None):
    g = {"title": title, "need": need, "rule": rule, "files": files}
    if note:
        g["note"] = note
    return gid, g


RA = "RetroArch reads it from <root>\\bios (system_directory, set by New-DirectLaunchers)"
PS1 = ["scph5501.bin", "scph1001.bin", "scph7001.bin", "scph5500.bin", "scph5502.bin", "scph101.bin", "scph1000.bin",
       "scph1002.bin", "scph7002.bin", "scph7003.bin", "scph7502.bin", "scph5552.bin", "scph3000.bin", "scph3500.bin",
       "scph5000.bin", "scph100.bin", "psxonpsp660.bin"]
NEOCD = ["neocd/neocd_z.rom", "neocd/neocd_sz.rom", "neocd/neocd_f.rom", "neocd/neocd_sf.rom", "neocd/neocd_t.rom",
         "neocd/neocd_st.rom", "neocd/front-sp1.bin", "neocd/top-sp1.bin", "neocd/neocd.bin", "neocd/uni-bioscd.rom"]
YUZU = ["yuzu.exe", "eden.exe", "citron.exe", "suyu.exe", "sudachi.exe"]

groups = dict([
    G("3do", "3DO BIOS (one of them)", "required", "any",
      [F(n, to=[RA]) for n in ["panafz10.bin", "panafz1.bin", "goldstar.bin"]],
      "The Opera core needs one 3DO BIOS; panafz10.bin is the usual choice."),
    G("amiga", "Amiga Kickstart 1.3 (A500)", "required", "all", [F("kick34005.A500", to=[RA])],
      "PUAE runs A500 games on Kickstart 1.3."),
    G("amiga-more", "Amiga Kickstart 2.04 / 3.1 (A500+ / A1200 games)", "optional", "all",
      [F("kick37175.A500", to=[RA]), F("kick40068.A1200", to=[RA])]),
    G("atari5200", "Atari 5200 BIOS", "required", "all", [F("5200.rom", to=[RA])]),
    G("atari7800", "Atari 7800 BIOS (shows the boot screen; games run without it)", "optional", "all",
      [F("7800 BIOS (U).rom", to=[RA]), F("7800 BIOS (E).rom", to=[RA])]),
    G("atari800", "Atari 800 / XL OS and BASIC", "required", "all",
      [F(n, to=[RA]) for n in ["ATARIXL.ROM", "ATARIBAS.ROM", "ATARIOSA.ROM", "ATARIOSB.ROM"]]),
    G("lynx", "Atari Lynx boot ROM", "required", "all", [F("lynxboot.img", to=[RA])]),
    G("coleco", "ColecoVision BIOS", "required", "all",
      [F("colecovision.rom", "BIOS.col", also=["emulators/mesen2/Firmware/bios.col"],
         to=[RA, "emulators\\mesen2\\Firmware\\bios.col (Mesen 2, Set-EmulatorBios)"])]),
    G("dc", "Dreamcast boot ROM", "required", "all",
      [F("dc\\dc_boot.bin", "dc/boot.bin", also=["dc_boot.bin", "emulators/flycast/data/dc_boot.bin"],
         to=[RA + " (dc subfolder)", "emulators\\flycast\\data (Flycast, Set-EmulatorBios)"])]),
    G("dc-flash", "Dreamcast flash (region / clock settings)", "optional", "all",
      [F("dc\\dc_flash.bin", "dc/flash.bin", also=["dc_flash.bin", "emulators/flycast/data/dc_flash.bin"],
         to=[RA + " (dc subfolder)", "emulators\\flycast\\data"])]),
    G("naomi", "NAOMI BIOS (MAME set)", "required", "all",
      [F("dc\\naomi.zip", "naomi.zip", strict=False, also=["naomi.zip", "emulators/flycast/data/naomi.zip"],
         to=[RA + " (dc subfolder)", "emulators\\flycast\\data"])]),
    G("atomiswave", "Atomiswave BIOS (MAME set)", "required", "all",
      [F("dc\\awbios.zip", "awbios.zip", strict=False, also=["awbios.zip", "emulators/flycast/data/awbios.zip"],
         to=[RA + " (dc subfolder)", "emulators\\flycast\\data"])]),
    G("neogeo", "Neo Geo BIOS (MAME / FinalBurn Neo set)", "required", "all",
      [F("neogeo.zip", strict=False, also=["fbneo/neogeo.zip"], to=[RA + "; or beside the games"])],
      "neogeo.zip may also sit in the games folder itself."),
    G("neogeo-fbneo", "Neo Geo BIOS for the Neo Geo games in Final Burn", "optional", "all",
      [F("neogeo.zip", strict=False, also=["fbneo/neogeo.zip"], to=[RA + "; or beside the games"])]),
    G("neocd", "Neo Geo CD BIOS (one of them)", "required", "any",
      [F("neocdz.zip", strict=False, to=[RA])] + [F(n, to=[RA + " (neocd subfolder)"]) for n in NEOCD]),
    G("fds", "Famicom Disk System BIOS (only for .fds games)", "optional", "all",
      [F("disksys.rom", also=["emulators/mesen2/Firmware/disksys.rom"], to=[RA, "emulators\\mesen2\\Firmware"])]),
    G("gb", "Game Boy boot ROM (boot logo only)", "optional", "all", [F("gb_bios.bin", to=[RA])]),
    G("gbc", "Game Boy Color boot ROM (boot logo only)", "optional", "all", [F("gbc_bios.bin", to=[RA])]),
    G("gba", "Game Boy Advance BIOS (better accuracy; mGBA runs without it)", "optional", "all",
      [F("gba_bios.bin", also=["emulators/mesen2/Firmware/gba_bios.bin"], to=[RA, "emulators\\mesen2\\Firmware"])]),
    G("gamegear", "Game Gear BIOS (boot screen only)", "optional", "all", [F("bios.gg", to=[RA])]),
    G("sms", "Master System BIOS (boot screen only)", "optional", "all",
      [F("bios_U.sms", to=[RA]), F("bios_E.sms", to=[RA]), F("bios_J.sms", to=[RA])]),
    G("nds", "Nintendo DS BIOS and firmware (melonDS has free built-in ones)", "optional", "all",
      [F("bios7.bin", to=[RA]), F("bios9.bin", to=[RA]), F("firmware.bin", strict=False, to=[RA],
                                                                note="holds the console's own settings, so its hash differs per console")]),
    G("pcecd", "PC Engine CD System Card 3.0", "required", "all",
      [F("syscard3.pce", also=["emulators/mesen2/Firmware/syscard3.pce"], to=[RA, "emulators\\mesen2\\Firmware"])]),
    G("pcecd-ge", "Games Express card (only for Games Express discs)", "optional", "all",
      [F("gexpress.pce", "gecard.pce", also=["emulators/mesen2/Firmware/gecard.pce"],
         to=[RA, "emulators\\mesen2\\Firmware\\gecard.pce"])]),
    G("ps1", "PlayStation BIOS (one of them; scph5501.bin = USA)", "required", "any",
      [F(n, also=["emulators/duckstation/bios/" + n],
         to=[RA, "emulators\\duckstation\\bios (DuckStation, Set-EmulatorBios)"]) for n in PS1]),
    G("saturn", "Saturn BIOS (one of them: mpr-17933.bin = USA / Europe, sega_101.bin = Japan)", "required", "any",
      [F("mpr-17933.bin", to=[RA]), F("sega_101.bin", to=[RA]), F("saturn_bios.bin", "kronos/saturn_bios.bin", to=[RA])]),
    G("saturn-carts", "Saturn ROM carts (King of Fighters '95, Ultraman only)", "optional", "all",
      [F("mpr-18811-mx.ic1", to=[RA]), F("mpr-19367-mx.ic1", to=[RA])]),
    G("segacd", "Sega CD / Mega CD BIOS (one per region; bios_CD_U.bin = USA)", "required", "any",
      [F("bios_CD_U.bin", to=[RA]), F("bios_CD_E.bin", to=[RA]), F("bios_CD_J.bin", to=[RA])]),
    G("32x", "Sega 32X BIOS (PicoDrive runs without them)", "optional", "all",
      [F(n, to=[RA]) for n in ["32X_G_BIOS.BIN", "32X_M_BIOS.BIN", "32X_S_BIOS.BIN"]]),
    G("msx", "blueMSX machine and database folders", "required", "all",
      [F("Machines", kind="folder", to=[RA]), F("Databases", kind="folder", to=[RA])],
      "The blueMSX core needs its Machines and Databases folders in the BIOS folder."),
    G("xbox", "Original Xbox MCPX boot ROM and flash BIOS", "required", "all",
      [F("mcpx_1.0.bin", to=["xemu.toml bootrom_path (Set-EmulatorBios)"]),
       F("Complex_4627.bin", to=["xemu.toml flashrom_path (Set-EmulatorBios)"])]),
    G("xbox-hdd", "Xbox hard disk image", "required", "all",
      [F("saves/xbox/xbox_hdd.qcow2", to=["xemu.toml hdd_path (Set-EmulatorBios)"],
         note="a ready-made, formatted disk image (xemu's site offers a blank one); it also holds the Xbox saves")]),
    G("xbox-eeprom", "Xbox EEPROM (xemu makes one when missing)", "optional", "all",
      [F("saves/xbox/eeprom.bin", to=["xemu.toml eeprom_path"])]),
    G("switch-keys", "Switch keys (prod.keys from your own console)", "required", "all",
      [F("switch\\prod.keys", also=["emulators/*/user/keys/prod.keys"],
         to=["emulators\\<yuzu / Eden / Citron>\\user\\keys (Set-EmulatorBios)"],
         place=[{"exe": YUZU, "dir": "user\\keys"}, {"exe": ["Ryujinx.exe"], "dir": "portable\\system", "ifDir": "portable"}])]),
    G("switch-title", "Switch title keys", "optional", "all",
      [F("switch\\title.keys", also=["emulators/*/user/keys/title.keys"], to=["emulators\\<yuzu>\\user\\keys"],
         place=[{"exe": YUZU, "dir": "user\\keys"}, {"exe": ["Ryujinx.exe"], "dir": "portable\\system", "ifDir": "portable"}])]),
    G("switch-fw", "Switch firmware (the system .nca files from your own console)", "required", "all",
      [F("switch\\firmware", kind="folder", also=["emulators/*/user/nand/system/Contents/registered"],
         to=["emulators\\<yuzu / Eden / Citron>\\user\\nand\\system\\Contents\\registered (Set-EmulatorBios)"],
         place=[{"exe": YUZU, "dir": "user\\nand\\system\\Contents\\registered"}])],
      "Ryujinx installs firmware itself: Tools > Install Firmware, pointed at <root>\\bios\\switch\\firmware."),
    G("wiiu-keys", "Wii U disc keys (only for .wud / .wux disc images)", "optional", "all",
      [F("wiiu\\keys.txt", also=["emulators/*/portable/keys.txt", "emulators/cemu/keys.txt"],
         to=["emulators\\cemu\\portable\\keys.txt (Set-EmulatorBios)"],
         place=[{"exe": ["Cemu.exe"], "dir": "portable", "ifDir": "portable"}, {"exe": ["Cemu.exe"], "dir": "", "ifNotDir": "portable"}])]),
    G("3ds-keys", "3DS AES keys (only for encrypted 3DS dumps)", "optional", "all",
      [F("3ds\\aes_keys.txt", also=["emulators/*/user/sysdata/aes_keys.txt"],
         to=["emulators\\<Azahar / Citra>\\user\\sysdata (Set-EmulatorBios)"],
         place=[{"exe": ["azahar.exe", "citra-qt.exe", "lime3ds-gui.exe"], "dir": "user\\sysdata"}])]),
    G("ps2", "PlayStation 2 BIOS (any real PS2 BIOS dump, 4 MB)", "required", "any",
      [{"path": "bios", "kind": "match", "pattern": "^(scph|ps2-).*\\.bin$", "size": 4194304,
        "also": ["bios/pcsx2/bios", "emulators/pcsx2/bios"],
        "md5": hashes(*[k for k in LR if k.startswith("pcsx2/bios/")])[0],
        "check": "md5-or-present",
        "to": ["emulators\\pcsx2\\bios (PCSX2, Set-EmulatorBios; with its .MEC / .NVM)"]}],
      "Any PS2 BIOS dumped from your own console works; PCSX2 lets you pick one if several are there."),
    G("ps3", "PlayStation 3 system software (PS3UPDAT.PUP)", "required", "all",
      [F("PS3UPDAT.PUP", to=["installed into emulators\\rpcs3\\dev_flash by RPCS3 (Set-EmulatorBios)"],
         note="Sony's official PS3 system software update file")]),
])

# ---- systems: the live pedestal's library folders (do not rename), its lists, launchers and emulators
S = []


def sysd(folder, name, launcher, emulator, exts, bios=(), m3u=False, example="", note="", alt=None, lists=None, maker=""):
    S.append({"folder": folder, "name": name, "maker": maker, "launcher": launcher, "emulator": emulator,
              **({"alternatives": alt} if alt else {}), "extensions": exts, "m3u": m3u, "bios": list(bios),
              "example": example, "note": note, **({"lists": lists} if lists is not None else {})})


# live list -> folder and its extensions (read-only from the frontend's collections)
live = {}
for c in os.listdir(cols):
    p = os.path.join(cols, c, "settings.conf")
    if not os.path.exists(p):
        continue
    t = open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"(?m)^\s*list\.path\s*=\s*(.+)$", t)
    if not m or "library\\roms\\" not in m.group(1):
        continue
    folder = m.group(1).strip().rsplit("\\", 1)[-1]
    e = re.search(r"(?m)^\s*list\.extensions\s*=\s*(.+)$", t)
    exts = []
    for x in (e.group(1) if e else "").split(","):
        x = x.strip().lower()
        if x and x not in exts:
            exts.append(x)
    live.setdefault(folder, {"lists": [], "exts": []})
    live[folder]["lists"].append(c)
    for x in exts:
        if x not in live[folder]["exts"]:
            live[folder]["exts"].append(x)


def L(folder):
    return live.get(folder, {}).get("exts", [])


RAc = lambda core: "RetroArch (%s core)" % core
sysd("3do", "3DO Interactive Multiplayer", "AM_DL_3do", RAc("opera"), L("3do"), ["3do"], True, "Gex (USA).chd", "", maker="Other Systems")
sysd("amiga500", "Commodore Amiga", "AM_DL_amiga500", RAc("puae"), L("amiga500"), ["amiga", "amiga-more"], True, "Turrican II (Europe).adf",
     "WHDLoad .lha games run straight from the archive.", maker="Computers")
sysd("amstradcpc", "Amstrad CPC", "AM_DL_amstradcpc", RAc("cap32"), L("amstradcpc"), [], True, "Gryzor (Europe).dsk", "The CPC ROMs are built into the core.", maker="Computers")
sysd("atari2600", "Atari 2600", "AM_DL_atari2600", RAc("stella"), L("atari2600"), [], False, "Pitfall! (USA).a26", "", maker="Atari")
sysd("atari5200", "Atari 5200", "AM_DL_atari5200", RAc("a5200"), L("atari5200"), ["atari5200"], False, "Pac-Man (USA).a52", "", maker="Atari")
sysd("atari7800", "Atari 7800", "AM_DL_atari7800", RAc("prosystem"), L("atari7800"), ["atari7800"], False, "Food Fight (USA).a78", "", maker="Atari")
sysd("atari800", "Atari 800 / XL / XE", "AM_DL_atari800", RAc("atari800"), L("atari800"), ["atari800"], False, "Star Raiders (USA).atr", "", maker="Atari")
sysd("atomiswave", "Sammy Atomiswave", "AM_DL_atomiswave", RAc("flycast"), L("atomiswave"), ["atomiswave"], False, "dolphin.zip",
     "MAME-style sets (zip, or .bin/.lst); keep the set names as they are.", alt=["Flycast"], maker="Arcade Boards")
sysd("c64", "Commodore 64", "AM_DL_c64", RAc("vice_x64sc"), L("c64"), [], True, "Impossible Mission (USA).d64", "The C64 ROMs are built into VICE.", maker="Computers")
sysd("colecovision", "ColecoVision", "AM_DL_colecovision", RAc("gearcoleco"), L("colecovision"), ["coleco"], False, "Donkey Kong (USA).col", "", alt=["Mesen 2"], maker="Other Systems")
sysd("dreamcast", "Sega Dreamcast", "AM_DL_dreamcast", RAc("flycast"), L("dreamcast"), ["dc", "dc-flash"], True, "Crazy Taxi (USA).chd",
     "One .chd / .gdi / .cdi per disc.", alt=["Flycast"], maker="Sega")
sysd("fbneo", "FinalBurn Neo arcade", "AM_DL_fbneo", RAc("fbneo"), L("fbneo"), ["neogeo-fbneo"], False, "sf2.zip",
     "Romsets must match the FinalBurn Neo core's set list; keep the zip names as they are. Neo Geo games also need neogeo.zip.", maker="Arcade Boards")
sysd("gamecube", "Nintendo GameCube", "AM_DL_gamecube", "Dolphin", L("gamecube"), [], False, "Super Smash Bros. Melee (USA).rvz",
     "Dolphin needs no BIOS. .rvz keeps games small and loads fast.", maker="Nintendo")
sysd("gamegear", "Sega Game Gear", "AM_DL_gamegear", RAc("genesis_plus_gx"), L("gamegear"), ["gamegear"], False, "Sonic the Hedgehog (USA, Europe).gg", "", alt=["Mesen 2"], maker="Sega")
sysd("gb", "Nintendo Game Boy", "AM_DL_gb", RAc("gambatte"), L("gb"), ["gb"], False, "Tetris (World).gb", "", alt=["Mesen 2"], maker="Nintendo")
sysd("gba", "Nintendo Game Boy Advance", "AM_DL_gba", RAc("mgba"), L("gba"), ["gba"], False, "Metroid Fusion (USA).gba", "", alt=["Mesen 2"], maker="Nintendo")
sysd("gbc", "Nintendo Game Boy Color", "AM_DL_gbc", RAc("gambatte"), L("gbc"), ["gbc"], False, "Pokemon - Crystal Version (USA).gbc", "", alt=["Mesen 2"], maker="Nintendo")
sysd("jaguar", "Atari Jaguar", "AM_DL_jaguar", RAc("virtualjaguar"), L("jaguar"), [], False, "Tempest 2000 (World).j64", "", maker="Atari")
sysd("jaguarcd", "Atari Jaguar CD", "AM_DL_jaguarcd", "BigPEmu", L("jaguarcd"), [], False, "Myst (USA).cue", "BigPEmu needs no BIOS file.", maker="Atari")
sysd("lynx", "Atari Lynx", "AM_DL_lynx", RAc("handy"), L("lynx"), ["lynx"], False, "California Games (USA).lnx", "", maker="Atari")
sysd("mame-more", "More Arcade Boards (MAME 0.289)", "AM_DL_morearcade", "MAME 0.289", L("mame-more"), [], False, "outrun.zip",
     "MAME romsets must match MAME 0.289 (split or merged sets for that version); a set's BIOS (neogeo.zip, naomi.zip, pgm.zip ...) goes in this same folder. CHD discs go in a folder named after the set.",
     maker="Arcade Boards")
sysd("mastersystem", "Sega Master System", "AM_DL_mastersystem", RAc("genesis_plus_gx"), L("mastersystem"), ["sms"], False, "Alex Kidd in Miracle World (USA, Europe).sms", "", alt=["Mesen 2"], maker="Sega")
sysd("megadrive", "Sega Genesis / Mega Drive", "AM_DL_megadrive", RAc("genesis_plus_gx"), L("megadrive"), [], False, "Sonic the Hedgehog 2 (World).md", "", maker="Sega")
sysd("model2", "Sega Model 2", "AM_DL_model2", "Model 2 Emulator 1.1a", L("model2"), [], False, "daytona.zip",
     "MAME-style sets named as Model 2 Emulator 1.1a expects (daytona.zip, srallyc.zip ...). No BIOS file.", maker="Arcade Boards")
sysd("model3", "Sega Model 3", "AM_DL_model3", "Supermodel", L("model3"), [], False, "scud.zip",
     "MAME-style sets named as Supermodel's Games.xml expects. No BIOS file.", maker="Arcade Boards")
sysd("msx1", "MSX", "AM_DL_msx1", RAc("bluemsx"), L("msx1"), ["msx"], True, "Knightmare (Japan).rom", "", maker="Computers")
sysd("msx2", "MSX2", "AM_DL_msx2", RAc("bluemsx"), L("msx2"), ["msx"], True, "Metal Gear 2 - Solid Snake (Japan).rom", "", maker="Computers")
sysd("n3ds", "Nintendo 3DS", "AM_DL_3ds", "Azahar / Citra", L("n3ds"), ["3ds-keys"], False, "Super Mario 3D Land (USA).3ds",
     "Decrypted dumps (.3ds / .cci / .cxi) run as they are; encrypted ones need aes_keys.txt.", maker="Nintendo")
sysd("n64", "Nintendo 64", "AM_DL_n64", RAc("mupen64plus_next"), L("n64"), [], False, "Super Mario 64 (USA).z64", "", maker="Nintendo")
sysd("naomi", "Sega NAOMI", "AM_DL_naomi", RAc("flycast"), L("naomi"), ["naomi"], False, "mvsc2.zip",
     "MAME-style sets (zip, or .bin/.lst); GD-ROM games also need the set's .chd in a folder named after the set.", alt=["Flycast"], maker="Arcade Boards")
sysd("nds", "Nintendo DS", "AM_DL_nds", RAc("melonds"), L("nds"), ["nds"], False, "Mario Kart DS (USA).nds", "", maker="Nintendo")
sysd("neogeo", "SNK Neo Geo", "AM_DL_neogeo", RAc("fbneo"), L("neogeo"), ["neogeo"], False, "mslug.zip",
     "FinalBurn Neo romsets; neogeo.zip goes in the BIOS folder (or this folder).", maker="SNK")
sysd("neogeocd", "SNK Neo Geo CD", "AM_DL_neogeocd", RAc("neocd"), L("neogeocd"), ["neocd"], True, "Metal Slug (Japan).chd", "", maker="SNK")
sysd("nes", "Nintendo Entertainment System / Famicom", "AM_DL_nes", RAc("mesen"), L("nes"), ["fds"], False, "Super Mario Bros. (World).nes", "", alt=["Mesen 2"], maker="Nintendo")
sysd("ngp", "SNK Neo Geo Pocket", "AM_DL_ngp", RAc("mednafen_ngp"), L("ngp"), [], False, "King of Fighters R-1 (Europe).ngp", "", maker="SNK")
sysd("ngpc", "SNK Neo Geo Pocket Color", "AM_DL_ngpc", RAc("mednafen_ngp"), L("ngpc"), [], False, "SNK vs. Capcom - The Match of the Millennium (World).ngc", "", maker="SNK")
sysd("pcengine", "NEC PC Engine / TurboGrafx-16", "AM_DL_pcengine", RAc("mednafen_pce_fast"), L("pcengine"), [], False, "Bonk's Adventure (USA).pce", "", alt=["Mesen 2"], maker="NEC")
sysd("pcenginecd", "NEC PC Engine CD / TurboGrafx-CD", "AM_DL_pcenginecd", RAc("mednafen_pce_fast"), L("pcenginecd"), ["pcecd", "pcecd-ge"], True, "Rondo of Blood (Japan).chd",
     "Mesen 2 only opens .cue discs; .chd games use RetroArch.", alt=["Mesen 2"], maker="NEC")
sysd("ports", "Ports (games built as RetroArch cores)", "AM_DL_ports", "RetroArch (one core per game)", L("ports"), [], False, "2048.libretro",
     "Each game is a small .libretro file named after its core.", maker="Other Systems")
sysd("ps2", "Sony PlayStation 2", "AM_DL_ps2", "PCSX2", L("ps2"), ["ps2"], False, "Gran Turismo 4 (USA).chd", "", maker="Sony")
sysd("psp", "Sony PSP", "AM_DL_psp", "PPSSPP", L("psp"), [], False, "Daxter (USA).cso", "PPSSPP needs no BIOS file.", maker="Sony")
sysd("psx", "Sony PlayStation", "AM_DL_psx", RAc("swanstation"), L("psx"), ["ps1"], True, "Final Fantasy VII (USA) (Disc 1).chd",
     "Multi-disc games: one .m3u that lists the discs, so the list shows the game once.", alt=["DuckStation"], maker="Sony")
sysd("saturn", "Sega Saturn", "AM_DL_saturn", RAc("mednafen_saturn"), L("saturn"), ["saturn", "saturn-carts"], True, "Panzer Dragoon Saga (USA) (Disc 1).chd", "", maker="Sega")
sysd("sega32x", "Sega 32X", "AM_DL_sega32x", RAc("picodrive"), L("sega32x"), ["32x"], False, "Knuckles' Chaotix (Japan, USA).32x", "", maker="Sega")
sysd("segacd", "Sega CD / Mega CD", "AM_DL_segacd", RAc("genesis_plus_gx"), L("segacd"), ["segacd"], False, "Sonic CD (USA).chd",
     "The list takes .chd only: convert .cue/.bin with chdman.", maker="Sega")
sysd("sg1000", "Sega SG-1000", "AM_DL_sg1000", RAc("genesis_plus_gx"), L("sg1000"), [], False, "Flicky (Japan).sg", "", alt=["Mesen 2"], maker="Sega")
sysd("snes", "Super Nintendo", "AM_DL_snes", RAc("snes9x"), L("snes"), [], False, "Super Mario World (USA).sfc", "", alt=["Mesen 2"], maker="Nintendo")
sysd("supergrafx", "NEC SuperGrafx", "AM_DL_supergrafx", RAc("mednafen_pce"), L("supergrafx"), [], False, "Daimakaimura (Japan).sgx", "", alt=["Mesen 2"], maker="NEC")
sysd("switch", "Nintendo Switch", "AM_DL_switch", "yuzu / Eden / Citron", L("switch"), ["switch-keys", "switch-title", "switch-fw"], False, "Mario Kart 8 Deluxe.nsp",
     "Switch needs prod.keys and the firmware from your own console. Updates and DLC are installed in the emulator, not kept here.", alt=["Ryujinx"], maker="Nintendo")
sysd("teknoparrot", "TeknoParrot (PC-based arcade)", "AM_TPX_<TeknoParrot folder>", "TeknoParrot", ["xml"], [], False, "<game folder>\\ + UserProfiles\\<game>.xml",
     "Each game is a folder of the arcade PC's files; TeknoParrot's UserProfiles\\<game>.xml points at its exe. Set games up in TeknoParrot, then run Set up this PC.", maker="Arcade Boards")
sysd("wii", "Nintendo Wii", "AM_DL_wii", "Dolphin", L("wii"), [], False, "Mario Kart Wii (USA).rvz", "Dolphin needs no BIOS file.", maker="Nintendo")
sysd("wiiu", "Nintendo Wii U", "AM_DL_wiiu", "Cemu", L("wiiu"), ["wiiu-keys"], False, "Mario Kart 8 (USA).wua",
     ".wua (or a folder with code\\*.rpx) runs as it is; .wud / .wux disc images need keys.txt.", maker="Nintendo")
sysd("wonderswan", "Bandai WonderSwan", "AM_DL_wswan", RAc("mednafen_wswan"), L("wonderswan"), [], False, "Gunpey (Japan).ws", "", alt=["Mesen 2"], maker="Other Systems")
sysd("wonderswancolor", "Bandai WonderSwan Color", "AM_DL_wswanc", RAc("mednafen_wswan"), L("wonderswancolor"), [], False, "Final Fantasy (Japan).wsc", "", alt=["Mesen 2"], maker="Other Systems")
sysd("xbox", "Microsoft Xbox", "AM_DL_xbox", "xemu", L("xbox"), ["xbox", "xbox-hdd", "xbox-eeprom"], False, "Halo - Combat Evolved (USA).iso",
     "xemu plays XISO images (.iso made with extract-xiso), not plain disc dumps.", maker="Microsoft")
sysd("xbox360", "Microsoft Xbox 360", "AM_DL_xbox360", "Xenia-Edge", L("xbox360"), [], False, "Halo 3 (USA).iso", "Xenia needs no BIOS file.", maker="Microsoft")
sysd("zxspectrum", "Sinclair ZX Spectrum", "AM_DL_zxspectrum", RAc("fuse"), L("zxspectrum"), [], False, "Manic Miner (Europe).tzx", "The Spectrum ROMs are built into Fuse.", maker="Computers")
# systems the cabinet runs that have no list on the pedestal yet (made when games arrive)
sysd("ps3", "Sony PlayStation 3", "", "RPCS3", ["iso", "pkg", "m3u"], ["ps3"], False, "Demon's Souls (USA)\\PS3_GAME\\...",
     "A game is a folder (the disc's PS3_GAME folder) or an .iso; RPCS3 installs .pkg games itself. RPCS3 and its firmware are set up, but there is no PS3 list or launcher yet (New-DirectLaunchers has no PS3 recipe).", lists=[], maker="Sony")

for s in S:
    if "lists" not in s:
        s["lists"] = sorted(live.get(s["folder"], {}).get("lists", []))
    if s["folder"] == "teknoparrot":
        s["lists"] = ["TeknoParrot"]
    if s["folder"] not in ("teknoparrot", "ps3") and not live.get(s["folder"]):
        print("WARNING no live list for", s["folder"])
    for g in s["bios"]:
        assert g in groups, g

missing = sorted(set(live) - {s["folder"] for s in S})
if missing:
    print("WARNING live folders without an entry:", missing)

doc = {
    "_comment": "ArcadeMaster's one list of every system the cabinet supports: its games folder under <root>\\library\\roms "
                "(the live pedestal's names: never rename), the file types its list takes, the emulator that runs it, and the "
                "BIOS / firmware / keys it needs under <root>\\bios. Read by tools/New-GameStaging.ps1 (folders, READMEs, the "
                "guide), tools/Test-Bios.ps1 (the BIOS check), tools/Export-BiosKit.ps1 and tools/Set-EmulatorBios.ps1 (place). "
                "docs/25-games-and-bios.md explains it for people.",
    "format": 1,
    "sources": {
        "md5": "Only standard known-good hashes: libretro-database dat/System.dat (v1.19.0, commit ede7f0e) and Batocera's "
               "batocera-systems BIOS list (as shipped in RetroBat's emulationstation\\batocera-systems.exe). A file with "
               "\"check\": \"present\" has no standard hash (keys, firmware, disk images): only that it is there is checked. "
               "\"md5-or-present\": a zip or dump that differs between MAME versions or consoles, so another hash is reported "
               "as \"not on the known-good list\" rather than wrong.",
        "systems": "The live ARCADE-PEDESTAL frontend (frontend\\LEGENDS-am collections, launchers AM_DL_*), 2026-12-04."},
    "fileStates": {"ok": "the hash is on the known-good list (or, for a present-only file, it is there)",
                   "unlisted": "there, but its hash is not on the known-good list (another MAME version or console dump): it may still work",
                   "wrong": "there, but its hash matches none of the known-good dumps: replace it",
                   "missing": "not there"},
    "systems": S,
    "bios": groups,
}
json.dump(doc, open(out, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
open(out, "a", encoding="utf-8").write("\n")
print("systems", len(S), "bios groups", len(groups), "hash refs", used)
