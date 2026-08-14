/// <reference lib="webworker" />

import {
    type BoundingBoxInput,
    type MaskInput,
    computeStroke,
    drawBoxesOnContext,
    renderMasks,
    renderMasksScaled
} from './maskRendererUtils';

// Cap for offscreen canvas backing stores: grid tiles display at a few hundred
// CSS pixels, while sample images can be 4K+. Rendering masks at full image
// resolution allocates width*height*4 bytes per tile (~30 MB for a panorama),
// which accumulates faster than the worker GC frees it during scrolling.
const MAX_RENDER_DIM = 1024;

type RenderMessage = {
    type: 'render';
    canvasId: string;
    width: number;
    height: number;
    masks: MaskInput[];
    boxes: BoundingBoxInput[];
    scaleX?: number;
    scaleY?: number;
};

type InitMessage = {
    type: 'init';
    canvasId: string;
    canvas: OffscreenCanvas;
};

type DisposeMessage = {
    type: 'dispose';
    canvasId: string;
};

type WorkerMessage = RenderMessage | InitMessage | DisposeMessage;

// One worker can serve multiple canvases; each canvas keeps its own 2D context keyed by id.
const contexts = new Map<string, OffscreenCanvasRenderingContext2D>();

const handleRender = ({
    canvasId,
    width,
    height,
    masks,
    boxes,
    scaleX = 1,
    scaleY = 1
}: RenderMessage) => {
    const ctx = contexts.get(canvasId);

    if (ctx) {
        // Offscreen path: paint fully inside worker, at capped resolution.
        const scale = Math.min(1, MAX_RENDER_DIM / Math.max(width, height));
        const targetWidth = Math.max(1, Math.round(width * scale));
        const targetHeight = Math.max(1, Math.round(height * scale));
        const pixelData =
            scale === 1
                ? renderMasks(width, height, masks)
                : renderMasksScaled(width, height, targetWidth, targetHeight, masks);
        // The canvas now holds targetWidth px across the same CSS width, so the
        // effective CSS scale grows by 1/scale; stroke compensates to stay ~2 CSS px.
        const stroke = computeStroke(scaleX / scale, scaleY / scale);
        const scaledBoxes =
            scale === 1
                ? boxes
                : boxes.map((box) => ({
                      ...box,
                      x: box.x * scale,
                      y: box.y * scale,
                      width: box.width * scale,
                      height: box.height * scale
                  }));

        const imageData = new ImageData(pixelData, targetWidth, targetHeight);
        ctx.canvas.width = targetWidth;
        ctx.canvas.height = targetHeight;
        ctx.clearRect(0, 0, targetWidth, targetHeight);
        ctx.putImageData(imageData, 0, 0);
        drawBoxesOnContext(ctx, scaledBoxes, targetWidth, targetHeight, stroke);
    } else {
        // Fallback path when no OffscreenCanvas context was registered for this
        // canvas id: the main thread paints into a full-resolution canvas, so
        // render unscaled.
        const pixelData = renderMasks(width, height, masks);
        const stroke = computeStroke(scaleX, scaleY);
        postMessage({ type: 'image', canvasId, width, height, data: pixelData, boxes, stroke }, [
            pixelData.buffer
        ]);
    }
};

self.onmessage = (event: MessageEvent<WorkerMessage>) => {
    const message = event.data;

    if (message.type === 'init') {
        // Register or replace the drawing context for this canvas id.
        const ctx = message.canvas.getContext('2d', { willReadFrequently: true });
        if (ctx) {
            contexts.set(message.canvasId, ctx);
        }
        return;
    }

    if (message.type === 'dispose') {
        // Canvas unmounted on main thread; release its context from this worker.
        contexts.delete(message.canvasId);
        return;
    }

    if (message.type === 'render') {
        handleRender(message);
    }
};
