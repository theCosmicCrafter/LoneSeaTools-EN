import { app } from "../../../scripts/app.js";

app.registerExtension({
    name: "goohaitools.any_exists",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "GoohaiAnyExists") return;

        const originalCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            originalCreated?.apply(this, arguments);
            this._ghAnyType = "ANY";
            this.size[0] = Math.max(this.size[0] || 0, 210);
            this._ghEnsureTypeWidget?.();
            requestAnimationFrame(() => this._ghSyncAnyType?.());
        };

        nodeType.prototype._ghEnsureTypeWidget = function () {
            let widget = this.widgets?.find((w) => w.name === "gh_input_type");
            if (!widget) {
                this.addWidget("text", "gh_input_type", this.properties?.gh_input_type || "ANY", () => {});
                widget = this.widgets?.find((w) => w.name === "gh_input_type");
            }
            if (widget) {
                widget.type = "hidden";
                widget.hidden = true;
                widget.computeSize = () => [0, 0];
                widget.draw = () => {};
                widget.mouse = () => false;
            }
            this.serialize_widgets = true;
            return widget;
        };

        const originalConnections = nodeType.prototype.onConnectionsChange;
        nodeType.prototype.onConnectionsChange = function (type, index, connected, linkInfo) {
            originalConnections?.apply(this, arguments);
            // When LiteGraph triggers this event, graph.links may not have finished writing yet.
            requestAnimationFrame(() => this._ghSyncAnyType?.());
        };

        nodeType.prototype._ghSyncAnyType = function () {
            // Legacy scripts modified input.name; after refresh, ComfyUI will add another one based on backend definition
            // “Any” input. Prioritize keeping connected sockets and remove other duplicate sockets.
            const aliases = new Set([
                "Any", "image", "mask", "Audio", "Video", "Model", "CLIP", "VAE",
                "string", "Condition", "Latent", "int", "float", "bool"
            ]);
            const candidates = (this.inputs || [])
                .map((slot, index) => ({ slot, index }))
                .filter(({ slot }) => aliases.has(slot.name) || aliases.has(slot.label));
            let kept = candidates.find(({ slot }) => slot.link != null) || candidates[0];
            for (let i = candidates.length - 1; i >= 0; i--) {
                const candidate = candidates[i];
                if (kept && candidate.slot !== kept.slot && candidate.slot.link == null) {
                    this.removeInput(candidate.index);
                }
            }
            const input = kept?.slot || this.inputs?.[0];
            let detected = "ANY";
            if (input?.link != null && this.graph?.links) {
                const link = this.graph.links[input.link];
                const origin = link && this.graph.getNodeById(link.origin_id);
                const output = origin?.outputs?.[link.origin_slot];
                if (output?.type && output.type !== "*") detected = String(output.type).toUpperCase();
            }
            this._ghAnyType = detected;
            const labelMap = {
                IMAGE: "image", MASK: "mask", AUDIO: "Audio", VIDEO: "Video",
                MODEL: "Model", CLIP: "CLIP", VAE: "VAE", STRING: "string",
                CONDITIONING: "Condition", LATENT: "Latent", INT: "int", FLOAT: "float",
                BOOLEAN: "bool", ANY: "Any"
            };
            const label = labelMap[detected] || detected;
            if (input) {
                input.type = detected === "ANY" ? "*" : detected;
                input.name = "Any";
                input.label = label;
            }
            if (this.outputs) {
                const anyOutput = this.outputs[0];
                if (anyOutput) {
                    anyOutput.type = detected === "ANY" ? "*" : detected;
                    anyOutput.name = "Any";
                    anyOutput.label = label;
                }
            }
            const widget = this._ghEnsureTypeWidget?.();
            if (widget) widget.value = detected;
            this.properties = this.properties || {};
            this.properties.gh_input_type = detected;
            this.size[0] = Math.max(this.size[0] || 0, 210);
            this.setDirtyCanvas?.(true, true);
        };

        const originalConfigure = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function () {
            originalConfigure?.apply(this, arguments);
            this._ghEnsureTypeWidget?.();
            requestAnimationFrame(() => this._ghSyncAnyType?.());
        };
    },
});
