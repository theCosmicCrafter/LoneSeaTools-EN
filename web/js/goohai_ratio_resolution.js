import { app } from "../../../scripts/app.js";

// Aspect ratio and resolution: controls dynamically show/hide based on current selection, and display estimated dimensions before output socket names.
// Calculation logic is consistent with nodes/比例与分辨率.py.

const RATIO_VALUES = {
    "1:1": [1, 1], "2:3": [2, 3], "3:2": [3, 2], "3:4": [3, 4],
    "4:3": [4, 3], "5:7": [5, 7], "9:16": [9, 16], "16:9": [16, 9],
    "21:9": [21, 9], "1:2": [1, 2], "2:1": [2, 1],
};

const MODE_VALUES = [
    "fix_long_edge", "fix_short_edge", "fixed_width", "fixed_height", "total_pixels", "Long Edge (Range)",
];

function getWidget(node, name) {
    return node.widgets?.find((w) => w.name === name);
}

function widgetValue(node, name, fallback) {
    const w = getWidget(node, name);
    return w && w.value !== undefined ? w.value : fallback;
}

function connectedImageInfo(node) {
    const input = node.inputs?.find((slot) => slot.name === "image" || slot.label === "image");
    if (!input || input.link == null || !node.graph?.links) {
        return { connected: false, size: null };
    }
    const link = node.graph.links[input.link];
    const origin = link && node.graph.getNodeById?.(link.origin_id);
    const image = origin?.imgs?.[origin.imageIndex ?? 0] || origin?.imgs?.[0];
    const width = Number(image?.naturalWidth || image?.width || 0);
    const height = Number(image?.naturalHeight || image?.height || 0);
    return { connected: true, size: width > 0 && height > 0 ? [width, height] : null };
}

function roundToMultiple(value, multiple) {
    value = Math.max(1, Number(value) || 1);
    multiple = Math.trunc(Number(multiple) || 0);
    if (multiple <= 0) return Math.max(1, Math.round(value));
    return Math.max(multiple, Math.round(value / multiple) * multiple);
}

function estimateSize(node) {
    const ratioName = String(widgetValue(node, "aspect_ratio", "original_ratio"));
    const mode = String(widgetValue(node, "mode", "fix_long_edge"));
    const fixed = Number(widgetValue(node, "fixed_edge_pixels", 1024));
    const mp = Math.max(0.2, Number(widgetValue(node, "megapixels", 2.0)) || 2.0);
    const minLong = Math.max(8, Math.trunc(Number(widgetValue(node, "min_long_edge", 512)) || 512));
    const maxLong = Math.max(8, Math.trunc(Number(widgetValue(node, "max_long_edge", 2048)) || 2048));
    const customW = Number(widgetValue(node, "custom_width", 1024));
    const customH = Number(widgetValue(node, "custom_height", 1024));
    const multiple = Number(widgetValue(node, "round_up_by_multiple", 16));

    // For “original_ratio”, distinguish three states: no image connected, connected with readable dimensions,
    // Connected but frontend cannot penetrate intermediate nodes to read dimensions. The third case cannot pseudo-display 1:1.
    const imageInfo = (ratioName === "original_ratio" || mode === "Long Edge (Range)")
        ? connectedImageInfo(node)
        : null;
    if (mode === "Long Edge (Range)" && !imageInfo?.connected) {
        return { width: null, height: null, ratio: null, unknown: true };
    }
    if (ratioName === "original_ratio" && imageInfo.connected && !imageInfo.size) {
        if (mode !== "Long Edge (Range)") {
            if (node._ghRatioResolutionExecutedSize) {
                return { ...node._ghRatioResolutionExecutedSize };
            }
            return { width: null, height: null, ratio: null, unknown: true };
        }
    }

    let w, h;
    if (ratioName === "custom_w_h") {
        w = customW;
        h = customH;
    } else {
        // Try to read original image dimensions from upstream previews; if unreadable, preview 1:1 according to backend no-image fallback rules.
        const pair = ratioName === "original_ratio"
            ? (imageInfo.size || [1, 1])
            : (RATIO_VALUES[ratioName] || [1, 1]);
        const rw = pair[0];
        const rh = pair[1];
        if (mode === "Long Edge (Range)") {
            const originalLong = imageInfo.size
                ? Math.max(imageInfo.size[0], imageInfo.size[1])
                : 1536;
            const lower = Math.min(minLong, maxLong);
            const upper = Math.max(minLong, maxLong);
            const targetLong = Math.min(Math.max(originalLong, lower), upper);
            const scale = targetLong / Math.max(rw, rh);
            w = rw * scale; h = rh * scale;
        } else if (mode === "fix_long_edge") {
            const scale = fixed / Math.max(rw, rh);
            w = rw * scale; h = rh * scale;
        } else if (mode === "fix_short_edge") {
            const scale = fixed / Math.min(rw, rh);
            w = rw * scale; h = rh * scale;
        } else if (mode === "fixed_width") {
            w = fixed; h = fixed * rh / rw;
        } else if (mode === "fixed_height") {
            h = fixed; w = fixed * rw / rh;
        } else if (mode === "total_pixels") {
            // Consistent with ComfyUI official Resolution Selector: MP uses 1024²
            // Calculate target area, then round each edge to nearest multiple.
            const area = mp * 1024 * 1024;
            const scale = Math.sqrt(area / (rw * rh));
            w = rw * scale;
            h = rh * scale;
        } else {
            const scale = fixed / Math.max(rw, rh);
            w = rw * scale; h = rh * scale;
        }
    }

    if (mode === "total_pixels" && ratioName !== "custom_w_h") {
        w = roundToMultiple(w, multiple);
        h = roundToMultiple(h, multiple);
    } else {
        w = roundToMultiple(w, multiple);
        h = roundToMultiple(h, multiple);
    }
    return { width: w, height: h, ratio: h ? w / h : 0 };
}

function displaySize(node) {
    const estimated = estimateSize(node);
    // Only when the frontend truly cannot penetrate intermediate nodes to read image dimensions, temporarily use the last known
    // Backend execution results; parameters that can be calculated in real-time always use current control values.
    if (estimated?.unknown && node._ghRatioResolutionExecutedSize) {
        return { ...node._ghRatioResolutionExecutedSize };
    }
    return estimated;
}

function setWidgetVisible(widget, visible) {
    if (!widget) return;
    if (!widget._ghRatioResolutionOriginals) {
        widget._ghRatioResolutionOriginals = {
            computeSize: widget.computeSize,
            draw: widget.draw,
            mouse: widget.mouse,
        };
    }
    widget.hidden = !visible;
    if (visible) {
        widget.computeSize = widget._ghRatioResolutionOriginals.computeSize;
        widget.draw = widget._ghRatioResolutionOriginals.draw;
        widget.mouse = widget._ghRatioResolutionOriginals.mouse;
    } else {
        widget.computeSize = () => [0, 0];
        widget.draw = () => {};
        widget.mouse = () => false;
    }
}

function updateNodeView(node) {
    const ratioName = String(widgetValue(node, "aspect_ratio", "original_ratio"));
    const mode = String(widgetValue(node, "mode", "fix_long_edge"));
    const isCustom = ratioName === "custom_w_h";
    const isTotalPixels = mode === "total_pixels";
    const imageInfo = connectedImageInfo(node);
    const canUseRange = imageInfo.connected && !isCustom;
    const modeWidget = getWidget(node, "mode");

    // "long_side (range)" is only displayed when an image input is connected and the aspect ratio is not custom width/height.
    // Preserve the original options array to prevent dropdown options from being permanently overwritten after switching workflows.
    if (modeWidget) {
        if (!modeWidget._ghRatioResolutionAllModeValues) {
            modeWidget._ghRatioResolutionAllModeValues = [...MODE_VALUES];
        }
        const values = canUseRange
            ? modeWidget._ghRatioResolutionAllModeValues
            : modeWidget._ghRatioResolutionAllModeValues.filter((value) => value !== "Long Edge (Range)");
        modeWidget.options = modeWidget.options || {};
        modeWidget.options.values = [...values];
        if (!canUseRange && modeWidget.value === "Long Edge (Range)") {
            modeWidget.value = "fix_long_edge";
        }
    }

    // Custom width/height does not need mode, fixed edge pixels, or megapixels;
    // Total pixels only need megapixels.
    setWidgetVisible(getWidget(node, "mode"), !isCustom);
    const isLongRange = canUseRange && mode === "Long Edge (Range)";
    setWidgetVisible(getWidget(node, "fixed_edge_pixels"), !isCustom && !isTotalPixels && !isLongRange);
    setWidgetVisible(getWidget(node, "megapixels"), !isCustom && isTotalPixels && !isLongRange);
    setWidgetVisible(getWidget(node, "min_long_edge"), isLongRange);
    setWidgetVisible(getWidget(node, "max_long_edge"), isLongRange);
    setWidgetVisible(getWidget(node, "custom_width"), isCustom);
    setWidgetVisible(getWidget(node, "custom_height"), isCustom);

    const size = displaySize(node);
    updateOutputNames(node, size);
    node._ghRatioResolutionSize = size;
    scheduleNodes2DomRefresh();
    // LiteGraph legacy versions do not always automatically recalculate node height after hidden changes.
    // Recalculate dimensions to avoid blank areas left by hidden items.
    if (typeof node.computeSize === "function" && Array.isArray(node.size)) {
        const nextSize = node.computeSize();
        if (Array.isArray(nextSize) && nextSize.length >= 2) {
            node.size[1] = nextSize[1];
        }
    }
    node.setDirtyCanvas?.(true, true);
}

function refreshNode(node) {
    invalidateExecutedSize(node);
    updateNodeView(node);
}

function asNumber(value) {
    if (Array.isArray(value)) value = value[0];
    const number = Number(value);
    return Number.isFinite(number) ? number : null;
}

function applyExecutedSize(node, message) {
    const output = message?.output || message;
    if (!output) return;
    const metadata = Array.isArray(output.ratio_resolution)
        ? output.ratio_resolution[0]
        : output.ratio_resolution;
    const width = asNumber(metadata?.width ?? output.width ?? output.width ?? output[2]);
    const height = asNumber(metadata?.height ?? output.height ?? output.height ?? output[3]);
    if (width === null || height === null || width <= 0 || height <= 0) return;

    const size = { width: Math.round(width), height: Math.round(height), ratio: width / height, unknown: false, executed: true };
    node._ghRatioResolutionExecutedSize = size;
    node._ghRatioResolutionSize = size;
    updateOutputNames(node, size);
    scheduleNodes2DomRefresh();
    node.setDirtyCanvas?.(true, true);
}

function invalidateExecutedSize(node) {
    if (!node?._ghRatioResolutionExecutedSize) return;
    delete node._ghRatioResolutionExecutedSize;
}

function updateOutputNames(node, size) {
    const outputs = node.outputs || [];
    if (outputs[0]) {
        outputs[0].name = "aspect_ratio";
        outputs[0].label = "aspect_ratio";
    }
    if (outputs[1]) {
        outputs[1].name = "width";
        outputs[1].label = "width";
        outputs[1].color = outputs[1].color_on = outputs[1].color_off = "#2aa6c2";
    }
    if (outputs[2]) {
        outputs[2].name = "height";
        outputs[2].label = "height";
        outputs[2].color = outputs[2].color_on = outputs[2].color_off = "#2aa6c2";
    }
}

// LiteGraph legacy and Nodes 2.0 use two completely different output label renderers:
// Legacy uses canvas, Nodes 2.0 uses Vue DOM. Output names remain stable, values are drawn by their respective rendering layers.
function setLegacyOutputLabels(node, labelsOnly) {
    const outputs = node.outputs || [];
    for (const [index, label] of [[1, "width"], [2, "height"]]) {
        const output = outputs[index];
        if (!output) continue;
        output.name = label;
        output.label = label;
    }
}

function outputLocalY(node, index) {
    const output = node.outputs?.[index];
    const direct = Number(output?.pos?.[1]);
    if (Number.isFinite(direct)) return direct;
    if (typeof node.getConnectionPos === "function") {
        const point = node.getConnectionPos(false, index, [0, 0]);
        const y = Number(point?.[1]) - Number(node.pos?.[1] || 0);
        if (Number.isFinite(y)) return y;
    }
    return null;
}

function installGlobalOutputRenderer() {
    if (globalThis.__ghRatioResolutionDrawHooked) return;
    if (typeof LGraphCanvas === "undefined" || !LGraphCanvas.prototype?.drawNode) {
        // Some frontend versions have not completed LiteGraph initialization when extensions register.
        // Delayed retry to prevent color override hooks from failing due to loading timing.
        if (!globalThis.__ghRatioResolutionDrawRetry) {
            globalThis.__ghRatioResolutionDrawRetry = true;
            let attempts = 0;
            const retry = () => {
                globalThis.__ghRatioResolutionDrawRetry = false;
                if (!globalThis.__ghRatioResolutionDrawHooked && attempts++ < 30) {
                    installGlobalOutputRenderer();
                }
            };
            setTimeout(retry, 100);
        }
        return;
    }
    globalThis.__ghRatioResolutionDrawHooked = true;
    const originalDrawNode = LGraphCanvas.prototype.drawNode;
    LGraphCanvas.prototype.drawNode = function (node, ctx, ...args) {
        if (node?.type !== "GoohaiRatioAndResolution") {
            return originalDrawNode.call(this, node, ctx, ...args);
        }

        const size = displaySize(node);
        node._ghRatioResolutionSize = size;
        updateOutputNames(node, size);
        // During default canvas drawing, only display gray label once, then overlay values.
        setLegacyOutputLabels(node, true);
        const result = originalDrawNode.call(this, node, ctx, ...args);
        setLegacyOutputLabels(node, false);
        const cyan = "#2aa6c2";
        const fontFamily = (typeof LiteGraph !== "undefined" && LiteGraph.NODE_FONT)
            ? LiteGraph.NODE_FONT
            : "sans-serif";

        ctx.save();
        ctx.textBaseline = "alphabetic";
        ctx.textAlign = "right";
        for (const [index, value, label] of [[1, size.width, "width"], [2, size.height, "height"]]) {
            const y = outputLocalY(node, index);
            if (!Number.isFinite(y)) continue;

            if (!size.unknown && Number.isFinite(value)) {
                const fontSize = (typeof LiteGraph !== "undefined" && Number.isFinite(Number(LiteGraph.NODE_TEXT_SIZE)))
                    ? Math.max(8, Number(LiteGraph.NODE_TEXT_SIZE) - 2)
                    : 12;
                ctx.font = `${fontSize}px ${fontFamily}`;
                const right = node.size[0] - 10;
                const labelWidth = ctx.measureText(label).width;
                ctx.fillStyle = cyan;
                ctx.fillText(String(value), right - labelWidth - 12, y + 5);
            }
        }
        ctx.restore();
        return result;
    };
}

const OUTPUT_VALUE_CYAN = "#2aa6c2";

function installNodes2LabelStyles() {
    if (typeof document === "undefined" || document.getElementById("gh-ratio-resolution-label-styles")) return;
    const style = document.createElement("style");
    style.id = "gh-ratio-resolution-label-styles";
    style.textContent = `
      [data-gh-ratio-resolution-label="1"] {
        color: transparent !important;
        font-size: 0 !important;
        white-space: nowrap !important;
      }
      [data-gh-ratio-resolution-label="1"]::before {
        content: attr(data-gh-ratio-value);
        display: inline-block;
        color: ${OUTPUT_VALUE_CYAN} !important;
        font-family: inherit !important;
        font-size: var(--gh-ratio-value-size, 12px) !important;
        font-weight: inherit !important;
      }
      [data-gh-ratio-resolution-label="1"]::after {
        content: attr(data-gh-ratio-name);
        display: inline-block;
        color: #cfd3dc !important;
        font-family: inherit !important;
        font-size: var(--gh-ratio-label-size, 14px) !important;
        font-weight: inherit !important;
        margin-left: 10px;
      }
    `;
    document.head.appendChild(style);
}

function refreshNodes2OutputLabels() {
    if (typeof document === "undefined" || typeof NodeFilter === "undefined") return;
    installNodes2LabelStyles();
    const roots = document.querySelectorAll("[data-node-id]");
    for (const root of roots) {
        const id = root.getAttribute("data-node-id");
        const node = app.graph?.getNodeById?.(Number(id)) || app.graph?.getNodeById?.(id);
        if (node?.type !== "GoohaiRatioAndResolution") continue;
        const size = displaySize(node);
        const labels = root.querySelectorAll(".lg-slot--output .text-node-component-slot-text");
        for (const labelElement of labels) {
            const label = labelElement.textContent.trim();
            if (label !== "width" && label !== "height") continue;
            const value = label === "width" ? size?.width : size?.height;
            const nativeSize = Number.parseFloat(getComputedStyle(labelElement).fontSize) || 14;
            labelElement.dataset.ghRatioResolutionLabel = "1";
            labelElement.dataset.ghRatioValue = size?.unknown ? "" : String(value ?? "");
            labelElement.dataset.ghRatioName = label;
            labelElement.style.setProperty("--gh-ratio-label-size", `${nativeSize}px`);
            labelElement.style.setProperty("--gh-ratio-value-size", `${Math.max(8, nativeSize - 2)}px`);
            tintNodes2OutputDot(labelElement);
        }
    }
}

function tintNodes2OutputDot(labelElement) {
    const row = labelElement.closest?.(".lg-slot--output");
    const dot = row?.querySelector?.('[data-testid="slot-dot"]');
    if (!dot) return;
    dot.style.setProperty("background-color", OUTPUT_VALUE_CYAN, "important");
    dot.querySelectorAll?.("circle, path").forEach((shape) => {
        shape.style.setProperty("fill", OUTPUT_VALUE_CYAN, "important");
    });
}

function scheduleNodes2DomRefresh() {
    if (typeof document === "undefined" || globalThis.__ghRatioResolutionDomRefreshQueued) return;
    globalThis.__ghRatioResolutionDomRefreshQueued = true;
    requestAnimationFrame(() => {
        requestAnimationFrame(() => {
            globalThis.__ghRatioResolutionDomRefreshQueued = false;
            refreshNodes2OutputLabels();
        });
    });
}

function installNodes2DomRenderer() {
    if (globalThis.__ghRatioResolutionDomRendererInstalled || typeof document === "undefined") return;
    globalThis.__ghRatioResolutionDomRendererInstalled = true;
    installNodes2LabelStyles();
    scheduleNodes2DomRefresh();
}

function hookWidgetCallbacks(node) {
    if (node._ghRatioResolutionHooked) return;
    node._ghRatioResolutionHooked = true;
    for (const widget of node.widgets || []) {
        if (widget._ghRatioResolutionCallback) continue;
        const original = widget.callback;
        widget.callback = function (value) {
            const result = original?.apply(this, arguments);
            refreshNode(node);
            return result;
        };
        widget._ghRatioResolutionCallback = true;
    }
    const originalWidgetChanged = node.onWidgetChanged;
    node.onWidgetChanged = function (name, value, widget) {
        const result = originalWidgetChanged?.apply(this, arguments);
        refreshNode(this);
        return result;
    };
}

app.registerExtension({
    name: "goohaitools.ratio_resolution",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "GoohaiRatioAndResolution") return;

        installGlobalOutputRenderer();
        installNodes2DomRenderer();

        const originalCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const result = originalCreated?.apply(this, arguments);
            requestAnimationFrame(() => {
                hookWidgetCallbacks(this);
                updateNodeView(this);
            });
            return result;
        };

        const originalConfigured = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function () {
            const result = originalConfigured?.apply(this, arguments);
            requestAnimationFrame(() => {
                hookWidgetCallbacks(this);
                updateNodeView(this);
            });
            return result;
        };

        const originalConnections = nodeType.prototype.onConnectionsChange;
        nodeType.prototype.onConnectionsChange = function () {
            const result = originalConnections?.apply(this, arguments);
            refreshNode(this);
            return result;
        };

        const originalExecuted = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (message) {
            const result = originalExecuted?.apply(this, arguments);
            applyExecutedSize(this, message);
            return result;
        };

        // New frontend usually dispatches results via API executed event, compatible with inability to trigger
        // The case of nodeType.onExecuted.
        const api = globalThis.api;
        if (api?.addEventListener && !globalThis.__ghRatioResolutionExecutedListener) {
            globalThis.__ghRatioResolutionExecutedListener = true;
            api.addEventListener("executed", ({ detail }) => {
                const nodeId = String(detail?.node ?? detail?.display_node ?? "");
                const node = app.graph?.getNodeById?.(Number(nodeId)) || app.graph?.getNodeById?.(nodeId);
                if (node?.type === "GoohaiRatioAndResolution") applyExecutedSize(node, detail);
            });
        }
    },
});
