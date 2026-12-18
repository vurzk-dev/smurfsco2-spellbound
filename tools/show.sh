#!/bin/sh
# show.sh Class [regex] : compact view of a disassembled class (optionally only methods matching regex)
cd /c/Projects/Smurfs/disasm/45008; f=$(ls | grep -E "(^|\.)$1\.txt$" | head -1)
sed 's/^ *//' "$f" | grep -vE '^[0-9]+: (pushscope|getlocal0|returnvoid|coerce|convert_|pop|dup|findpropstrict|getlex com.ubisoft.panda.game.common.events.GlobalEventDispatcher|callproperty getInstance)' | awk -v r="$2" '/^(static )?(method|get|set|constructor|static-init|var)/{p=(r==""||$0~r)} /^class/{print} p' | sed -E 's/^[0-9]+: //; s/com\.ubisoft\.(smurf2|panda)\.//g; s/http:\/\/adobe.com\/AS3\/2006\/builtin\.//'
