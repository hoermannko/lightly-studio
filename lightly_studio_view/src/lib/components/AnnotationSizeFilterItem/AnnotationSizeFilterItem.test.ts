import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { writable } from 'svelte/store';
import { describe, expect, it, vi } from 'vitest';
import AnnotationSizeFilterItem from './AnnotationSizeFilterItem.svelte';
import type { AnnotationSizeFilterValue } from '$lib/hooks/useGlobalStorage';

describe('AnnotationSizeFilterItem', () => {
    const setup = (value: AnnotationSizeFilterValue = { min: null, max: null }) => {
        const sizeFilter = writable<AnnotationSizeFilterValue>(value);
        const onChange = vi.fn((next: AnnotationSizeFilterValue) => sizeFilter.set(next));
        render(AnnotationSizeFilterItem, { sizeFilter, onChange });
        return { sizeFilter, onChange };
    };

    it('commits the minimum size on blur', async () => {
        const { onChange } = setup();

        const min = screen.getByTestId('annotation-size-min');
        await userEvent.type(min, '32');
        await userEvent.tab();

        expect(onChange).toHaveBeenCalledWith({ min: 32, max: null });
    });

    it('commits the maximum size on Enter', async () => {
        const { onChange } = setup();

        const max = screen.getByTestId('annotation-size-max');
        await userEvent.type(max, '128{Enter}');

        expect(onChange).toHaveBeenCalledWith({ min: null, max: 128 });
    });

    it('keeps the other bound when one changes', async () => {
        const { onChange } = setup({ min: 10, max: null });

        const max = screen.getByTestId('annotation-size-max');
        await userEvent.type(max, '50{Enter}');

        expect(onChange).toHaveBeenCalledWith({ min: 10, max: 50 });
    });

    it('treats a cleared input as no bound', async () => {
        const { onChange } = setup({ min: 10, max: null });

        const min = screen.getByTestId('annotation-size-min');
        await userEvent.clear(min);
        await userEvent.tab();

        expect(onChange).toHaveBeenCalledWith({ min: null, max: null });
    });

    it('shows the clear button only while a bound is set and clears both', async () => {
        const { onChange } = setup({ min: 10, max: 50 });

        await userEvent.click(screen.getByTestId('annotation-size-clear'));

        expect(onChange).toHaveBeenCalledWith({ min: null, max: null });
        expect(screen.queryByTestId('annotation-size-clear')).not.toBeInTheDocument();
    });

    it('hides the clear button when inactive', () => {
        setup();
        expect(screen.queryByTestId('annotation-size-clear')).not.toBeInTheDocument();
    });
});
