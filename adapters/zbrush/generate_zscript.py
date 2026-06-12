"""Generate a ZScript palette with machine-specific bridge paths."""

from __future__ import annotations

import argparse
from pathlib import Path


TEMPLATE = r"""
[IConfig,2024]
[VarDef,coopObj,"{obj}"]
[VarDef,coopBridge,"{bridge}"]
[VarDef,coopPython,"{python}"]
[VarDef,coopRoot,"{root}"]
[VarDef,coopRoom,"{room}"]
[VarDef,coopToken,"{token}"]

[ISubPalette,"ZPlugin:Cross-DCC Live Coop"]

[IButton,"ZPlugin:Cross-DCC Live Coop:Push Current Tool",
 "Export the current tool as OBJ and push it to the room",
 [FileNameSetNext,coopObj]
 [IPress,Tool:Export]
 [ShellExecute,coopPython,
  [StrMerge,"\"",coopBridge,"\" push --root \"",coopRoot,
   "\" --obj \"",coopObj,"\" --room \"",coopRoom,
   "\" --token \"",coopToken,"\""]]
]

[IButton,"ZPlugin:Cross-DCC Live Coop:Pull Latest Mesh",
 "Pull the latest portable mesh from the room and import it",
 [ShellExecute,coopPython,
  [StrMerge,"\"",coopBridge,"\" pull --root \"",coopRoot,
   "\" --obj \"",coopObj,"\" --room \"",coopRoom,
   "\" --token \"",coopToken,"\""]]
 [FileNameSetNext,coopObj]
 [IPress,Tool:Import]
]
"""


def zpath(value):
    return str(Path(value).resolve()).replace("\\", "\\\\")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--room", required=True)
    parser.add_argument("--token", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--obj",
        default=str(Path.home() / "Documents/CrossCoop/zbrush_exchange.obj"),
    )
    args = parser.parse_args()
    Path(args.obj).parent.mkdir(parents=True, exist_ok=True)
    bridge = Path(__file__).resolve().with_name("crosscoop_zbrush_bridge.py")
    content = TEMPLATE.format(
        python=zpath(args.python),
        root=zpath(args.root),
        room=args.room.replace('"', ""),
        token=args.token.replace('"', ""),
        obj=zpath(args.obj),
        bridge=zpath(bridge),
    )
    Path(args.output).write_text(content.strip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
