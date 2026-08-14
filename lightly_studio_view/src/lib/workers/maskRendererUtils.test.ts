import { describe, expect, it, vi } from 'vitest';
import {
    computeStroke,
    drawBoxesOnContext,
    renderMasks,
    renderMasksScaled,
    type BoundingBoxInput
} from './maskRendererUtils';

describe('maskRendererUtils', () => {
    it('renders masks into RGBA pixels', () => {
        const color: BoundingBoxInput['color'] = [10, 20, 30, 40];
        const pixels = renderMasks(2, 2, [{ rle: [1, 3], color }]);
        const expected = new Uint8ClampedArray([0, 0, 0, 0, ...color, ...color, ...color]);
        expect(pixels).toEqual(expected);
    });

    it('renders scaled masks matching a full-resolution decode', () => {
        const color: BoundingBoxInput['color'] = [10, 20, 30, 40];
        // 4x4 source with the bottom-right 2x2 quadrant set (indices 10, 11, 14, 15).
        const rle = [10, 2, 2, 2];
        const pixels = renderMasksScaled(4, 4, 2, 2, [{ rle, color }]);
        const empty = [0, 0, 0, 0];
        const expected = new Uint8ClampedArray([...empty, ...empty, ...empty, ...color]);
        expect(pixels).toEqual(expected);
    });

    it('keeps thin runs visible when scaling down', () => {
        const color: BoundingBoxInput['color'] = [1, 2, 3, 255];
        // Single set pixel at the start of a 4x4 source.
        const pixels = renderMasksScaled(4, 4, 2, 2, [{ rle: [0, 1, 15], color }]);
        expect(Array.from(pixels.slice(0, 4))).toEqual(color);
    });

    it('matches unscaled decode when target equals source size', () => {
        const color: BoundingBoxInput['color'] = [10, 20, 30, 40];
        const rle = [1, 3];
        expect(renderMasksScaled(2, 2, 2, 2, [{ rle, color }])).toEqual(
            renderMasks(2, 2, [{ rle, color }])
        );
    });

    it('clamps boxes before drawing', () => {
        const ctx = {
            save: vi.fn(),
            restore: vi.fn(),
            strokeRect: vi.fn(),
            lineWidth: 0,
            strokeStyle: ''
        } as unknown as OffscreenCanvasRenderingContext2D;

        const boxes: BoundingBoxInput[] = [
            { x: -1, y: -1, width: 3, height: 10, color: [0, 0, 0, 255] }
        ];

        drawBoxesOnContext(ctx, boxes, 5, 4, 2);

        expect(ctx.save).toHaveBeenCalledTimes(1);
        expect(ctx.restore).toHaveBeenCalledTimes(1);
        expect(ctx.lineWidth).toBe(2);
        expect(ctx.strokeStyle).toBe('rgba(0, 0, 0, 1)');
        expect(ctx.strokeRect).toHaveBeenCalledWith(0, 0, 3, 4);
    });

    it('computes stroke inversely to scale', () => {
        expect(computeStroke(2, 1)).toBeCloseTo(1);
        expect(computeStroke()).toBeCloseTo(2);
    });
});
