import { app } from "../../../scripts/app.js";

/* ═══════════════════════════════════════════════════
   Wedding registration photo clothing Goohai — Gallery Widget
   ═══════════════════════════════════════════════════ */

app.registerExtension({
    name: "goohai.marriage.registration",

    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "marriage_registration_photo_attire_goohai") return;

        const prev = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const r = prev?.apply(this, arguments);
            
            // Lock size immediately to prevent flickering
            this.setSize([660, 920]);
            this.resizable = false;
            this.size = [660, 920]; // Double locked
            
            if (!this._marryInitDone) {
                this._marryInitDone = true;
                _initGallery(this);
            }
            return r;
        };
    },
});

/* ────────────────────────────────────────────────── */
function _initGallery(node) {

    /* Inject scrollbar styles (only once) */
    if (!document.getElementById("_marry_scroll_css")) {
        const st = document.createElement("style");
        st.id = "_marry_scroll_css";
        st.textContent = `
            ._mscroll::-webkit-scrollbar{width:6px}
            ._mscroll::-webkit-scrollbar-track{background:transparent}
            ._mscroll::-webkit-scrollbar-thumb{background:rgba(255,255,255,.18);border-radius:3px}
            ._mscroll::-webkit-scrollbar-thumb:hover{background:rgba(255,255,255,.28)}
        `;
        document.head.appendChild(st);
    }

    /* ── State ── */
    let images = [];       // list of filenames
    let thumbs = [];       // [{w, im, c}, ...]

    /* ── Find / Create hidden cloth_name widget ── */
    let nameW = node.widgets.find(w => w.name === "cloth_name");
    if (!nameW) {
        nameW = node.addWidget("text", "cloth_name", "", () => {});
        nameW.hidden = true;
    }
    nameW.computeSize = () => [0, 0];

    const idxW = node.widgets.find(w => w.name === "clothing_index");

    /* ════════════════ DOM Structure ════════════════ */

    const root = _mk("div", {
        display: "flex",
        flexDirection: "column",
        boxSizing: "border-box",
        padding: "5px",
        overflow: "hidden",
        background: "transparent",
        fontFamily: "'Microsoft YaHei','SimHei',Arial,sans-serif",
        fontSize: "12px",
        color: "#ddd",
        userSelect: "none",
        width: "650px",
        height: "910px",
    });

    /* —— Preview Area (Centered) —— */
    const pvRow = _mk("div", {
        flexShrink: "0",
        display: "flex",
        justifyContent: "center",
        marginBottom: "12px",
        position: "relative",
    });
    const pvBox = _mk("div", {
        width: "600px",
        height: "300px",
        borderRadius: "10px",
        overflow: "hidden",
        border: "2px solid #ffffff",
        background: "#6c1e27", // Change to #6c1e27
        flexShrink: "0",
        position: "relative",
    });
    const pvImg = _mk("img", {
        width: "100%",
        height: "100%",
        objectFit: "cover",
        display: "block",
    });
    pvImg.draggable = false;
    pvBox.appendChild(pvImg);

    // Add “Selected” label
    const selectedLabel = _mk("div", {
        position: "absolute",
        top: "10px",
        left: "10px",
        background: "#00cc00",
        color: "#fff",
        padding: "4px 8px",
        borderRadius: "4px",
        fontSize: "14px",
        fontWeight: "bold",
        zIndex: "10",
    });
    selectedLabel.textContent = "Selected";
    pvBox.appendChild(selectedLabel);

    // Add “None” text display
    const noImageLabel = _mk("div", {
        position: "absolute",
        top: "50%",
        left: "50%",
        transform: "translate(-50%, -50%)",
        color: "#ffffff", // White text, more visible on dark backgrounds
        fontSize: "24px",
        fontWeight: "bold",
        zIndex: "5",
        display: "none", // hidden by default
    });
    noImageLabel.textContent = "none";
    pvBox.appendChild(noImageLabel);

    pvRow.appendChild(pvBox);
    root.appendChild(pvRow);

    /* —— Gallery Scroll Area —— */
    const scroll = _mk("div", {
        flex: "1",
        minHeight: "0",
        overflowY: "auto",
        overflowX: "hidden",
        maxHeight: "540px",  
    });
    scroll.className = "_mscroll";
    scroll.style.scrollbarWidth = "thin";
    scroll.style.scrollbarColor = "rgba(255,255,255,.18) transparent";

    const grid = _mk("div", {
        display: "grid",
        gridTemplateColumns: "repeat(3, 200px)",
        gap: "8px",
        justifyContent: "center",
        padding: "2px 0",
    });
    scroll.appendChild(grid);
    root.appendChild(scroll);

    /* —— DOM Widget —— */
    const dw = node.addDOMWidget(
        "marriage_gallery",
        "marriage_gallery",
        root,
        { hideOnZoom: false, surfaces: { canvas: "shown", vueNode: "shown", panel: "never" } }
    );
    if (dw?.visibility?.surfaces) {
        dw.visibility.surfaces.canvas = "shown";
        dw.visibility.surfaces.panel = "never";
        dw.visibility.surfaces.vueNode = "shown";
    }
    dw.serialize = false;

    /* Fixed height calculation */
    dw.computeSize = function (nodeW) {
        return [660, 920];
    };

    /* ════════════════ Helper Functions ════════════════ */

    function _url(name) {
        return "/marriage_registration/image?name=" + encodeURIComponent(name);
    }

    function _preview(i) {
        if (i >= 0 && i < images.length) {
            pvImg.src = _url(images[i]);
            pvImg.style.display = "block";
            noImageLabel.style.display = "none";
        } else {
            // When index is 0 or invalid, clear preview and display “None”
            pvImg.src = "";
            pvImg.style.display = "none";
            noImageLabel.style.display = "block";
        }
    }

    function _highlight(i) {
        thumbs.forEach((t, j) => {
            const sel = j === i;
            t.w.style.border = sel
                ? "3px solid #00cc00"
                : "1px solid white";
            t.c.style.display = sel ? "flex" : "none";
        });
    }

    function _clearSelection() {
        _highlight(-1);
        _preview(-1);
        nameW.value = "";
    }

    function _pickByMouse(i) {
        if (i < 0 || i >= images.length) return;
        nameW.value = images[i];
        _highlight(i);
        _preview(i);
        if (idxW) idxW.value = i + 1;
    }

    /* ════════════════ Build Gallery ════════════════ */

    function _buildGallery() {
        grid.innerHTML = "";
        thumbs = [];

        if (!images.length) {
            const msg = _mk("div", {
                gridColumn: "1 / -1",
                textAlign: "center",
                color: "#888",
                padding: "40px 0",
                fontSize: "14px",
            });
            msg.textContent = "No clothing images available, please put images in the marriage registration folder";
            grid.appendChild(msg);
            return;
        }

        images.forEach((fname, i) => {
            const wrap = _mk("div", {
                width: "200px",
                height: "100px",
                borderRadius: "10px",
                overflow: "hidden",
                position: "relative",
                cursor: "pointer",
                border: "1px solid white",
                background: "#111",
                boxSizing: "border-box",
                transition: "border-color .15s ease",
            });

            const im = _mk("img", {
                width: "100%",
                height: "100%",
                objectFit: "cover",
                display: "block",
                transition: "transform .2s ease",
                pointerEvents: "none",
            });
            im.src = _url(fname);
            im.loading = "lazy";
            im.draggable = false;

            const ck = _mk("div", {
                position: "absolute",
                top: "5px",
                right: "5px",
                width: "22px",
                height: "22px",
                background: "#00cc00",
                borderRadius: "50%",
                display: "none",
                alignItems: "center",
                justifyContent: "center",
                color: "#fff",
                fontSize: "13px",
                fontWeight: "bold",
                pointerEvents: "none",
                zIndex: "2",
            });
            ck.textContent = "✓";

            const lb = _mk("div", {
                position: "absolute",
                top: "5px",
                left: "5px",
                color: "#fff",
                fontSize: "12px",
                fontWeight: "bold",
                pointerEvents: "none",
                whiteSpace: "nowrap",
                overflow: "hidden",
                textOverflow: "ellipsis",
                background: "transparent",
            });
            lb.textContent = fname.replace(/\.[^/.]+$/, "");

            wrap.append(im, ck, lb);

            wrap.addEventListener("mouseenter", () => im.style.transform = "scale(1.05)");
            wrap.addEventListener("mouseleave", () => im.style.transform = "scale(1)");
            wrap.addEventListener("click", () => _pickByMouse(i));

            grid.appendChild(wrap);
            thumbs.push({ w: wrap, im, c: ck });
        });
    }

    /* ════════════════ Listen for clothing_index changes ════════════════ */

    if (idxW) {
        const origCb = idxW.callback;
        idxW.callback = function (v) {
            if (origCb) origCb.call(this, v);
            if (!images.length) return;
            
            if (v === 0) {
                // When index is 0, clear selection and display “None”
                _clearSelection();
            } else {
                // When index is positive, process normally
                const index = Math.max(0, Math.min(v - 1, images.length - 1));
                _preview(index);
                _highlight(index);
                nameW.value = images[index];
            }
        };
    }

    /* ════════════════ Initialization ════════════════ */

    fetch("/marriage_registration/list")
        .then(r => r.ok ? r.json() : Promise.reject("HTTP " + r.status))
        .then(d => {
            images = d.images || [];
            _buildGallery();
            if (!images.length) return;

            // Get current index
            const currentIdx = idxW ? idxW.value : 0;
            
            if (currentIdx === 0) {
                // When index is 0, clear selection and display “None”
                _clearSelection();
            } else {
                // When index is positive, initialize normally
                const initialIndex = Math.max(0, Math.min(currentIdx - 1, images.length - 1));
                _highlight(initialIndex);
                _preview(initialIndex);
                nameW.value = images[initialIndex];
            }
        })
        .catch(e => console.error("[MarriageGallery]", e));
}

/* ── DOM Quick Creation ── */
function _mk(tag, css) {
    const e = document.createElement(tag);
    if (css) Object.assign(e.style, css);
    return e;
}
