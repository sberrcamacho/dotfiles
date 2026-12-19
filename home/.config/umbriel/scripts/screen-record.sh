#!/bin/sh
# Toggle Screen Toolkit recording (Noctalia).
#   no argument -> record a region (wf-recorder) | "full" -> fullscreen (gpu-screen-recorder)
# If a recording is already running, stop it and Noctalia shows Save MP4/GIF/Copy/Discard.
ST="noctalia msg plugin alexander/screen-toolkit:service all"
if pgrep -x 'wf-recorder|gpu-screen-reco' >/dev/null; then
    $ST recordStop
else
    if [ "$1" = full ]; then $ST recordFullscreenMp4; else $ST recordMp4; fi
fi
