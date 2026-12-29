#!/bin/sh
# Rebuild every guide from the newest QuestieDB and Questie data.
# Usage: tools/update.sh [WORKDIR]   (default: ./build)
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
work=${1:-"$here/build"}
mkdir -p "$work"
for repo in QuestieDB Questie; do
	if [ -d "$work/$repo/.git" ]; then
		git -C "$work/$repo" fetch -q --depth 1 origin
		git -C "$work/$repo" reset -q --hard FETCH_HEAD
	else
		git clone -q --depth 1 "https://github.com/Questie/$repo" "$work/$repo"
	fi
done
if [ -d "$work/polestar/.git" ]; then
	git -C "$work/polestar" fetch -q --depth 1 origin && git -C "$work/polestar" reset -q --hard FETCH_HEAD
else
	git clone -q --depth 1 https://github.com/Polestar-Guides/polestar "$work/polestar"
fi
python3 -I "$here/tools/extract.py" "$work/QuestieDB" "$work/Questie" "$work/data.json"
python3 -I "$here/tools/generate.py" "$work/data.json" "$work/polestar"
echo "QuestieDB $(git -C "$work/QuestieDB" log -1 --format='%h %cs'), Questie $(git -C "$work/Questie" log -1 --format='%h %cs')"
