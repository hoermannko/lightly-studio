import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import SmartSelectPopUp from './SmartSelectPopUp.svelte';
import type { SmartSelectContext } from '$lib/contexts/SmartSelect.svelte';

const mockContext: SmartSelectContext = {
    points: [],
    isSegmenting: false,
    hasMask: false,
    score: null,
    actions: null
};

vi.mock('$lib/contexts/SmartSelect.svelte', () => ({
    useSmartSelectContext: () => mockContext
}));

describe('SmartSelectPopUp', () => {
    beforeEach(() => {
        mockContext.points = [];
        mockContext.isSegmenting = false;
        mockContext.hasMask = false;
        mockContext.score = null;
        mockContext.actions = {
            undoPoint: vi.fn(),
            clear: vi.fn(),
            accept: vi.fn()
        };
    });

    it('disables accept, clear and undo without points or mask', () => {
        render(SmartSelectPopUp);
        expect(screen.getByTestId('smart-select-accept')).toBeDisabled();
        expect(screen.getByTestId('smart-select-clear')).toBeDisabled();
        expect(screen.getByTestId('smart-select-undo')).toBeDisabled();
    });

    it('accepts the mask via the registered action', async () => {
        mockContext.points = [{ x: 1, y: 2, positive: true }];
        mockContext.hasMask = true;
        render(SmartSelectPopUp);

        await userEvent.click(screen.getByTestId('smart-select-accept'));

        expect(mockContext.actions?.accept).toHaveBeenCalled();
    });

    it('disables accept while a segmentation request is running', () => {
        mockContext.points = [{ x: 1, y: 2, positive: true }];
        mockContext.hasMask = true;
        mockContext.isSegmenting = true;
        render(SmartSelectPopUp);

        expect(screen.getByTestId('smart-select-accept')).toBeDisabled();
        expect(screen.getByTestId('smart-select-loading')).toBeInTheDocument();
    });

    it('shows point counts and quality score', () => {
        mockContext.points = [
            { x: 1, y: 2, positive: true },
            { x: 3, y: 4, positive: true },
            { x: 5, y: 6, positive: false }
        ];
        mockContext.hasMask = true;
        mockContext.score = 0.87;
        render(SmartSelectPopUp);

        const status = screen.getByTestId('smart-select-status');
        expect(status).toHaveTextContent('2 include / 1 exclude points');
        expect(status).toHaveTextContent('quality 87%');
    });

    it('undoes the last point and clears via the registered actions', async () => {
        mockContext.points = [{ x: 1, y: 2, positive: true }];
        render(SmartSelectPopUp);

        await userEvent.click(screen.getByTestId('smart-select-undo'));
        await userEvent.click(screen.getByTestId('smart-select-clear'));

        expect(mockContext.actions?.undoPoint).toHaveBeenCalled();
        expect(mockContext.actions?.clear).toHaveBeenCalled();
    });
});
