// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick

Item {
    id: root

    property string mode: Settings.selectionMode
    property real reveal: 1.0
    property real glowPhase: 0.0

    property real selX: 0
    property real selY: 0
    property real selW: 0
    property real selH: 0
    property var lassoPoints: []

    property bool drawing: false
    property bool adjusting: false
    property string dragKind: "" // "draw" | "move" | "tl" | "tr" | "bl" | "br"
    property point dragOrigin
    property rect dragBaseRect
    property var dragBasePoints: []

    property real cursorX: width / 2
    property real cursorY: height / 2
    property bool hasCursor: false

    readonly property bool hasSelection: !drawing && selW >= 8 && selH >= 8
    readonly property rect selectionRect: Qt.rect(selX, selY, selW, selH)

    signal selectionFinished(bool shiftHeld)
    signal selectionCleared

    function clearSelection() {
        selX = 0;
        selY = 0;
        selW = 0;
        selH = 0;
        lassoPoints = [];
        drawing = false;
        adjusting = false;
        canvas.requestPaint();
        selectionCleared();
    }

    function clampRect(rx, ry, rw, rh) {
        const x1 = Math.max(0, Math.min(rx, width));
        const y1 = Math.max(0, Math.min(ry, height));
        const x2 = Math.max(0, Math.min(rx + rw, width));
        const y2 = Math.max(0, Math.min(ry + rh, height));
        return Qt.rect(x1, y1, Math.max(0, x2 - x1), Math.max(0, y2 - y1));
    }

    function updateLassoBounds(pts) {
        if (!pts || !pts.length) return;
        let minX = pts[0].x, maxX = pts[0].x, minY = pts[0].y, maxY = pts[0].y;
        for (let i = 1; i < pts.length; i++) {
            if (pts[i].x < minX) minX = pts[i].x;
            if (pts[i].x > maxX) maxX = pts[i].x;
            if (pts[i].y < minY) minY = pts[i].y;
            if (pts[i].y > maxY) maxY = pts[i].y;
        }
        const pad = 4;
        const r = clampRect(minX - pad, minY - pad, (maxX - minX) + pad * 2, (maxY - minY) + pad * 2);
        selX = r.x;
        selY = r.y;
        selW = r.width;
        selH = r.height;
    }

    function hitHandle(px, py) {
        if (!hasSelection) return "";
        const tol = 16;
        const corners = [
            ["tl", selX, selY],
            ["tr", selX + selW, selY],
            ["bl", selX, selY + selH],
            ["br", selX + selW, selY + selH]
        ];
        for (let i = 0; i < corners.length; i++) {
            const [name, cx, cy] = corners[i];
            if (Math.abs(px - cx) <= tol && Math.abs(py - cy) <= tol) return name;
        }
        if (px >= selX && px <= selX + selW && py >= selY && py <= selY + selH) return "move";
        return "";
    }

    onSelXChanged: canvas.requestPaint()
    onSelYChanged: canvas.requestPaint()
    onSelWChanged: canvas.requestPaint()
    onSelHChanged: canvas.requestPaint()
    onModeChanged: canvas.requestPaint()
    onRevealChanged: canvas.requestPaint()
    onGlowPhaseChanged: if (drawing || hasSelection) canvas.requestPaint()

    Canvas {
        id: canvas
        anchors.fill: parent

        onPaint: {
            const ctx = getContext("2d");
            ctx.clearRect(0, 0, width, height);

            // 1. Smooth dimmed background
            ctx.save();
            ctx.fillStyle = Qt.rgba(Settings.surfaceBg.r, Settings.surfaceBg.g, Settings.surfaceBg.b, Settings.backgroundDim * root.reveal);
            ctx.fillRect(0, 0, width, height);

            const active = (root.drawing || root.hasSelection) && root.selW > 2 && root.selH > 2;
            if (active) {
                // 2. Illuminate selected shape cleanly using destination-out
                ctx.globalCompositeOperation = "destination-out";
                ctx.fillStyle = "rgba(0,0,0,1)";
                ctx.beginPath();
                if (root.mode === "circle") {
                    ctx.ellipse(root.selX, root.selY, root.selW, root.selH);
                } else if (root.mode === "freehand" && root.lassoPoints.length >= 3) {
                    ctx.moveTo(root.lassoPoints[0].x, root.lassoPoints[0].y);
                    for (let i = 1; i < root.lassoPoints.length; i++) {
                        ctx.lineTo(root.lassoPoints[i].x, root.lassoPoints[i].y);
                    }
                    if (!root.drawing) ctx.closePath();
                } else {
                    ctx.roundedRect(root.selX, root.selY, root.selW, root.selH, 12, 12);
                }
                if (root.mode !== "freehand" || !root.drawing) {
                    ctx.fill();
                } else {
                    // During live freehand stroke, keep closed fill once loop closes >= 3 points
                    ctx.closePath();
                    ctx.fill();
                }
            }
            ctx.restore();

            // 3. Subtle crosshair guides before drawing
            if (!active && !root.drawing && root.hasCursor) {
                ctx.save();
                ctx.strokeStyle = Qt.rgba(1, 1, 1, 0.25 * root.reveal);
                ctx.lineWidth = 1;
                ctx.setLineDash([4, 6]);
                ctx.beginPath();
                ctx.moveTo(root.cursorX, 0);
                ctx.lineTo(root.cursorX, height);
                ctx.moveTo(0, root.cursorY);
                ctx.lineTo(width, root.cursorY);
                ctx.stroke();
                ctx.restore();
            }

            // 4. Luminous Circle-to-Search outline & glow
            if (active || (root.drawing && root.mode === "freehand" && root.lassoPoints.length > 1)) {
                const outline = Settings.effectiveOutline;
                const pulse = 0.28 + 0.14 * Math.sin(root.glowPhase * Math.PI * 2);

                const traceOutline = () => {
                    ctx.beginPath();
                    if (root.mode === "circle") {
                        ctx.ellipse(root.selX, root.selY, root.selW, root.selH);
                    } else if (root.mode === "freehand" && root.lassoPoints.length > 1) {
                        ctx.moveTo(root.lassoPoints[0].x, root.lassoPoints[0].y);
                        for (let i = 1; i < root.lassoPoints.length; i++) {
                            ctx.lineTo(root.lassoPoints[i].x, root.lassoPoints[i].y);
                        }
                        if (!root.drawing) ctx.closePath();
                    } else {
                        ctx.roundedRect(root.selX, root.selY, root.selW, root.selH, 12, 12);
                    }
                };

                ctx.save();
                ctx.lineJoin = "round";
                ctx.lineCap = "round";

                // Outer glow halo
                ctx.strokeStyle = Qt.rgba(outline.r, outline.g, outline.b, pulse);
                ctx.lineWidth = 12;
                traceOutline();
                ctx.stroke();

                // Sharp luminous core border
                ctx.strokeStyle = outline;
                ctx.lineWidth = 3.5;
                traceOutline();
                ctx.stroke();

                // Adjustment corner dots when selection is settled
                if (root.hasSelection && !root.drawing) {
                    const corners = [
                        [root.selX, root.selY],
                        [root.selX + root.selW, root.selY],
                        [root.selX, root.selY + root.selH],
                        [root.selX + root.selW, root.selY + root.selH]
                    ];
                    ctx.fillStyle = "#FFFFFF";
                    ctx.strokeStyle = outline;
                    ctx.lineWidth = 2;
                    for (let c = 0; c < corners.length; c++) {
                        ctx.beginPath();
                        ctx.arc(corners[c][0], corners[c][1], 5, 0, Math.PI * 2);
                        ctx.fill();
                        ctx.stroke();
                    }
                }
                ctx.restore();
            }
        }
    }

    MouseArea {
        id: pointer
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: {
            const h = root.hitHandle(mouseX, mouseY);
            if (h === "tl" || h === "br") return Qt.SizeFDiagCursor;
            if (h === "tr" || h === "bl") return Qt.SizeBDiagCursor;
            if (h === "move") return Qt.SizeAllCursor;
            return Qt.CrossCursor;
        }

        onPressed: e => {
            if (e.button === Qt.RightButton) {
                root.clearSelection();
                return;
            }
            const hit = root.hitHandle(e.x, e.y);
            root.dragOrigin = Qt.point(e.x, e.y);
            if (hit) {
                root.adjusting = true;
                root.dragKind = hit;
                root.dragBaseRect = Qt.rect(root.selX, root.selY, root.selW, root.selH);
                root.dragBasePoints = root.lassoPoints.map(p => Qt.point(p.x, p.y));
                return;
            }

            root.drawing = true;
            root.adjusting = false;
            root.dragKind = "draw";
            root.selX = e.x;
            root.selY = e.y;
            root.selW = 0;
            root.selH = 0;
            root.lassoPoints = [Qt.point(e.x, e.y)];
            canvas.requestPaint();
        }

        onPositionChanged: e => {
            const bx = Math.max(0, Math.min(root.width, e.x));
            const by = Math.max(0, Math.min(root.height, e.y));
            root.cursorX = bx;
            root.cursorY = by;
            root.hasCursor = true;

            if (!pressed || !(e.buttons & Qt.LeftButton)) {
                if (!root.hasSelection) canvas.requestPaint();
                return;
            }

            if (root.adjusting) {
                const dx = bx - root.dragOrigin.x;
                const dy = by - root.dragOrigin.y;
                const b = root.dragBaseRect;
                let nx = b.x, ny = b.y, nw = b.width, nh = b.height;
                if (root.dragKind === "move") {
                    nx = Math.max(0, Math.min(root.width - nw, b.x + dx));
                    ny = Math.max(0, Math.min(root.height - nh, b.y + dy));
                } else {
                    if (root.dragKind === "tl" || root.dragKind === "bl") {
                        nx = Math.min(b.x + b.width - 12, Math.max(0, b.x + dx));
                        nw = (b.x + b.width) - nx;
                    } else {
                        nw = Math.max(12, Math.min(root.width - b.x, b.width + dx));
                    }
                    if (root.dragKind === "tl" || root.dragKind === "tr") {
                        ny = Math.min(b.y + b.height - 12, Math.max(0, b.y + dy));
                        nh = (b.y + b.height) - ny;
                    } else {
                        nh = Math.max(12, Math.min(root.height - b.y, b.height + dy));
                    }
                }
                root.selX = nx;
                root.selY = ny;
                root.selW = nw;
                root.selH = nh;
                if (root.mode === "freehand" && root.dragBasePoints.length > 0 && b.width > 0 && b.height > 0) {
                    const sx = nw / b.width, sy = nh / b.height;
                    root.lassoPoints = root.dragBasePoints.map(pt => Qt.point(
                        nx + (pt.x - b.x) * sx,
                        ny + (pt.y - b.y) * sy
                    ));
                }
                canvas.requestPaint();
                return;
            }

            if (root.drawing) {
                if (root.mode === "freehand") {
                    const last = root.lassoPoints[root.lassoPoints.length - 1];
                    const d2 = (bx - last.x) * (bx - last.x) + (by - last.y) * (by - last.y);
                    if (d2 >= 16) {
                        root.lassoPoints.push(Qt.point(bx, by));
                        root.updateLassoBounds(root.lassoPoints);
                        canvas.requestPaint();
                    }
                } else {
                    const x0 = root.dragOrigin.x, y0 = root.dragOrigin.y;
                    root.selX = Math.min(x0, bx);
                    root.selY = Math.min(y0, by);
                    root.selW = Math.abs(bx - x0);
                    root.selH = Math.abs(by - y0);
                }
            }
        }

        onReleased: e => {
            if (e.button === Qt.RightButton) return;
            const wasDraw = root.drawing;
            root.drawing = false;
            root.adjusting = false;
            canvas.requestPaint();
            if (root.hasSelection && wasDraw) {
                root.selectionFinished(!!(e.modifiers & Qt.ShiftModifier));
            }
        }
    }
}
