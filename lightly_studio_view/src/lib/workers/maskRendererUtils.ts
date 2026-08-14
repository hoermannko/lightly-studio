import { rgbaFromBytes } from '$lib/utils/colorConvert';

export type MaskInput = {
    rle: ReadonlyArray<number>;
    color: [number, number, number, number]; // RGBA 0-255
};

export type BoundingBoxInput = {
    x: number;
    y: number;
    width: number;
    height: number;
    color: [number, number, number, number]; // RGBA 0-255
};

export const renderMasks = (width: number, height: number, masks: MaskInput[]) => {
    const pixelData = new Uint8ClampedArray(width * height * 4);
    const maxPixels = width * height;

    for (const { rle, color } of masks) {
        if (!rle?.length) {
            continue;
        }

        // Decode RLE runs directly into RGBA output to avoid allocating an intermediate mask.
        let pixelIndex = 0;
        let value = 0;

        for (let runIndex = 0; runIndex < rle.length && pixelIndex < maxPixels; runIndex++) {
            const count = Math.max(0, Math.floor(Number(rle[runIndex]) || 0));
            const end = Math.min(pixelIndex + count, maxPixels);

            if (value === 1) {
                for (let i = pixelIndex; i < end; i++) {
                    const offset = i * 4;
                    pixelData[offset] = color[0];
                    pixelData[offset + 1] = color[1];
                    pixelData[offset + 2] = color[2];
                    pixelData[offset + 3] = color[3];
                }
            }

            pixelIndex = end;
            value = value === 0 ? 1 : 0;
        }
    }

    return pixelData;
};

export const renderMasksScaled = (
    srcWidth: number,
    srcHeight: number,
    targetWidth: number,
    targetHeight: number,
    masks: MaskInput[]
) => {
    const pixelData = new Uint8ClampedArray(targetWidth * targetHeight * 4);
    const maxPixels = srcWidth * srcHeight;
    const kx = targetWidth / srcWidth;
    const ky = targetHeight / srcHeight;

    for (const { rle, color } of masks) {
        if (!rle?.length) {
            continue;
        }

        // Decode RLE runs row by row straight into the scaled grid, so no
        // full-resolution buffer is ever allocated.
        let pixelIndex = 0;
        let value = 0;

        for (let runIndex = 0; runIndex < rle.length && pixelIndex < maxPixels; runIndex++) {
            const count = Math.max(0, Math.floor(Number(rle[runIndex]) || 0));
            const end = Math.min(pixelIndex + count, maxPixels);

            if (value === 1) {
                let start = pixelIndex;
                while (start < end) {
                    const row = Math.floor(start / srcWidth);
                    const rowEnd = Math.min(end, (row + 1) * srcWidth);
                    const columnStart = start - row * srcWidth;
                    const columnEnd = rowEnd - row * srcWidth;

                    const ty = Math.min(targetHeight - 1, Math.floor(row * ky));
                    const tx0 = Math.min(targetWidth - 1, Math.floor(columnStart * kx));
                    // Keep at least one pixel so thin runs stay visible.
                    const tx1 = Math.max(tx0 + 1, Math.min(targetWidth, Math.ceil(columnEnd * kx)));

                    let offset = (ty * targetWidth + tx0) * 4;
                    for (let tx = tx0; tx < tx1; tx++) {
                        pixelData[offset] = color[0];
                        pixelData[offset + 1] = color[1];
                        pixelData[offset + 2] = color[2];
                        pixelData[offset + 3] = color[3];
                        offset += 4;
                    }

                    start = rowEnd;
                }
            }

            pixelIndex = end;
            value = value === 0 ? 1 : 0;
        }
    }

    return pixelData;
};

export const computeStroke = (scaleX = 1, scaleY = 1) => {
    const scale = Math.max(scaleX, scaleY) || 1;
    return 2 / scale;
};

export const drawBoxesOnContext = (
    ctx: OffscreenCanvasRenderingContext2D,
    boxes: BoundingBoxInput[],
    width: number,
    height: number,
    stroke: number
) => {
    if (!boxes.length) return;

    ctx.save();
    ctx.lineWidth = stroke;
    const clamp = (value: number, min: number, max: number) => Math.min(Math.max(value, min), max);

    for (const box of boxes) {
        ctx.strokeStyle = rgbaFromBytes(box.color);

        const x = clamp(box.x, 0, width);
        const y = clamp(box.y, 0, height);
        const w = clamp(box.width, 0, width - x);
        const h = clamp(box.height, 0, height - y);

        if (w === 0 || h === 0) {
            continue;
        }

        ctx.strokeRect(x, y, w, h);
    }

    ctx.restore();
};
