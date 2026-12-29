#!/bin/sh
# Take the pages of the Windows installer in the four languages, on Linux with Wine.
#
#     xvfb-run -a -s "-screen 0 1300x950x24" sh docs/pictures/shoot_installer.sh <folder>
#
# Needs makensis, wine64, openbox, xdotool and ImageMagick. The installer is the real one; it
# holds an empty program in place of JobMarmot. For letters like those of Windows, install the
# font Selawik and set it in Wine as the replacement of "MS Shell Dlg", "Tahoma" and "Segoe UI".
set -e
out=$(realpath "$1")
root=$(realpath "$(dirname "$0")/../..")
work=$(mktemp -d)
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$root/jobmarmot/__init__.py")
mkdir -p "$work/src/_internal/jobmarmot/data"
cd "$work"
printf 'Unicode true\nTarget amd64-unicode\nSilentInstall silent\nRequestExecutionLevel user\nOutFile "src/JobMarmot.exe"\nSection\nSectionEnd\n' > empty.nsi
makensis -V1 empty.nsi
cp src/JobMarmot.exe src/jobmarmot-host.exe
echo > src/_internal/jobmarmot/data/jobmarmot.xpi
head -c 88000000 /dev/zero > src/_internal/size.bin  # about what the real one needs
makensis -V1 -INPUTCHARSET UTF8 -DVERSION="$version" -DARCH=x64 -DSOURCE="$work/src" \
  -DOUTFILE="$work/setup.exe" "$root/packaging/installer.nsi"

export WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml="
key='HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\JobMarmot'
wine reg add 'HKCU\Control Panel\Desktop' /v LogPixels /t REG_DWORD /d 168 /f
openbox &
# The window without the bar that openbox draws; annotate.cjs draws one like Windows.
take() { import -window root shot.png; convert shot.png -trim +repage -gravity north -chop 0x20 -strip "$1"; }

wine reg delete "$key" /f || true
wine setup.exe & sleep 4
for l in fr de it en; do mkdir -p "$out/$l"; take "$out/$l/installer_language.png"; done
xdotool key Escape; sleep 1
for l in fr:1036 de:1031 it:1040 en:1033; do
  wine reg delete "$key" /f || true
  wine reg add "$key" /v InstallerLanguage /d "${l#*:}" /f  # the question is not asked again
  wine setup.exe '/D=C:\Users\Anna\AppData\Local\Programs\JobMarmot' & sleep 3
  take "$out/${l%:*}/installer_folder.png"
  xdotool key Return; sleep 4
  take "$out/${l%:*}/installer_end.png"
  wineserver -k; sleep 1
done
rm -r "$work"
