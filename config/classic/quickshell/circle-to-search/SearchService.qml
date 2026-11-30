// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import Quickshell
import Quickshell.Io

Item {
    id: root

    property bool busy: false
    property string statusMessage: ""

    signal finished(bool success)
    signal errorOccurred(string message)

    readonly property string pyScript: Settings.scriptsDir + "/cts.py"
    property var pendingCallback: null

    function cropPayloadArgs(framePath, rect, imgW, imgH, stageW, stageH, mode, points, dstPath, flattenWhite) {
        const pts = JSON.stringify(points || []);
        const args = [
            "python3", pyScript, "crop",
            "--src", framePath,
            "--dst", dstPath,
            "--rx", String(rect.x),
            "--ry", String(rect.y),
            "--rw", String(rect.width),
            "--rh", String(rect.height),
            "--img-w", String(imgW),
            "--img-h", String(imgH),
            "--stage-w", String(stageW),
            "--stage-h", String(stageH),
            "--mode", mode || "rectangle",
            "--points", pts
        ];
        if (flattenWhite) args.push("--flatten-white");
        return args;
    }

    function runStep(cmdArgs, onOk) {
        if (busy) return;
        busy = true;
        pendingCallback = onOk;
        worker.command = cmdArgs;
        worker.running = true;
    }

    function searchImage(framePath, rect, imgW, imgH, stageW, stageH, mode, points) {
        const sdir = Settings.sessionDir;
        if (!sdir) {
            errorOccurred("No Circle to Search session directory");
            return;
        }
        const cropped = sdir + "/selection.png";
        const args = cropPayloadArgs(framePath, rect, imgW, imgH, stageW, stageH, mode, points, cropped, false);
        statusMessage = "Submitting selection...";
        runStep(args, () => {
            busy = true;
            statusMessage = "Opening Google Lens...";
            pendingCallback = () => { finished(true); };
            worker.command = ["python3", pyScript, "visual-search", "--image", cropped, "--session-dir", sdir];
            worker.running = true;
        });
    }

    function extractText(framePath, rect, imgW, imgH, stageW, stageH, mode, points, postMode) {
        const sdir = Settings.sessionDir;
        if (!sdir) return;
        const cropped = sdir + "/ocr-crop.png";
        const cropArgs = cropPayloadArgs(framePath, rect, imgW, imgH, stageW, stageH, mode, points, cropped, true);
        statusMessage = "Extracting text...";
        runStep(cropArgs, () => {
            busy = true;
            pendingCallback = stdoutText => {
                let parsed = null;
                try { parsed = JSON.parse(stdoutText); } catch (e) {}
                if (!parsed || !parsed.ok || !parsed.text) {
                    const msg = (parsed && parsed.error) ? parsed.error : "No text detected in selected area";
                    Quickshell.execDetached(["notify-send", "-a", "Circle to Search", "OCR", msg]);
                    finished(false);
                    return;
                }
                if (postMode === "copy") {
                    Quickshell.execDetached(["notify-send", "-a", "Circle to Search", "Text copied", "Extracted text copied to clipboard."]);
                    finished(true);
                    return;
                }
                const kind = postMode === "translate" ? "translate" : "search";
                busy = true;
                pendingCallback = urlOut => {
                    const target = urlOut.trim();
                    if (target) Quickshell.execDetached(["xdg-open", target]);
                    finished(!!target);
                };
                worker.command = ["python3", pyScript, "text-url", "--kind", kind, "--text", parsed.text];
                worker.running = true;
            };
            worker.command = ["python3", pyScript, "ocr", "--image", cropped];
            worker.running = true;
        });
    }

    function copyImage(framePath, rect, imgW, imgH, stageW, stageH, mode, points) {
        const sdir = Settings.sessionDir;
        if (!sdir) return;
        const cropped = sdir + "/copy-crop.png";
        const cropArgs = cropPayloadArgs(framePath, rect, imgW, imgH, stageW, stageH, mode, points, cropped, false);
        statusMessage = "Copying image...";
        runStep(cropArgs, () => {
            busy = true;
            pendingCallback = () => {
                Quickshell.execDetached(["notify-send", "-a", "Circle to Search", "Copied", "Selection copied to clipboard."]);
                finished(true);
            };
            worker.command = ["sh", "-c", 'wl-copy --type image/png < "$1"', "sh", cropped];
            worker.running = true;
        });
    }

    function saveImage(framePath, rect, imgW, imgH, stageW, stageH, mode, points) {
        const sdir = Settings.sessionDir;
        if (!sdir) return;
        const tmpOut = sdir + "/save-tmp.png";
        const cropArgs = cropPayloadArgs(framePath, rect, imgW, imgH, stageW, stageH, mode, points, tmpOut, false);
        statusMessage = "Saving image...";
        runStep(cropArgs, () => {
            const rawDir = Settings.saveDirectory || "~/Pictures/Screenshots/CircleToSearch";
            const destDir = rawDir.startsWith("~/") ? (Quickshell.env("HOME") + rawDir.slice(1)) : rawDir;
            busy = true;
            pendingCallback = savedOut => {
                const saved = savedOut.trim();
                Quickshell.execDetached(["notify-send", "-a", "Circle to Search", "Saved & copied", saved || destDir]);
                finished(true);
            };
            worker.command = [
                "sh", "-c",
                'd="$1"; mkdir -p "$d" && f="$d/CTS_$(date +%F_%H-%M-%S).png" && mv -f "$2" "$f" && (wl-copy --type image/png < "$f" || true) && printf "%s" "$f"',
                "sh", destDir, tmpOut
            ];
            worker.running = true;
        });
    }

    function cleanupSession() {
        const sdir = Settings.sessionDir;
        if (sdir) Quickshell.execDetached(["python3", pyScript, "cleanup", sdir]);
    }

    Process {
        id: worker
        stdout: StdioCollector { id: outBuf }
        stderr: StdioCollector { id: errBuf }
        onExited: code => {
            const cb = root.pendingCallback;
            root.pendingCallback = null;
            root.busy = false;
            if (code !== 0) {
                const msg = (errBuf.text || "").trim().split("\n").pop() || "Action failed";
                // visual-search exit 1 means fallback ran gracefully
                if (worker.command.indexOf("visual-search") >= 0) {
                    root.finished(false);
                    return;
                }
                root.errorOccurred(msg);
                root.finished(false);
                return;
            }
            if (cb) cb(outBuf.text);
        }
    }
}
