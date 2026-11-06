set -u
W=/Users/brian/projects/MMORPG/godot-kotlin-abi-work
cd $W/src
R=$W/build-results.txt; : > $R
for P in double single; do
  start=$(date +%s)
  BUILD_NAME=kotlin_abi_test scons platform=macos arch=arm64 target=editor precision=$P vulkan=no -j14 > $W/scons-$P.log 2>&1
  echo "scons precision=$P EXIT=$? seconds=$(( $(date +%s) - start ))" >> $R
done
ls -la bin >> $R
