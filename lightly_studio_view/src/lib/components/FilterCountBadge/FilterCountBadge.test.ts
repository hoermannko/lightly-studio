import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import FilterCountBadge from './FilterCountBadge.svelte';

describe('FilterCountBadge', () => {
    it('shows filtered of total when filters narrow the set', () => {
        render(FilterCountBadge, { props: { filtered: 42, total: 100, itemType: 'images' } });

        expect(screen.getByTestId('filter-count-badge')).toHaveTextContent('42 of 100 images');
    });

    it('shows only the total when nothing is filtered out', () => {
        render(FilterCountBadge, { props: { filtered: 100, total: 100, itemType: 'images' } });

        expect(screen.getByTestId('filter-count-badge')).toHaveTextContent('100 images');
        expect(screen.getByTestId('filter-count-badge')).not.toHaveTextContent('of');
    });

    it('formats large numbers with locale separators', () => {
        render(FilterCountBadge, {
            props: { filtered: 1234, total: 56789, itemType: 'annotations' }
        });

        expect(screen.getByTestId('filter-count-badge')).toHaveTextContent(
            `${(1234).toLocaleString()} of ${(56789).toLocaleString()} annotations`
        );
    });

    it('renders nothing while the total is unknown', () => {
        render(FilterCountBadge, { props: { filtered: 0, total: 0, itemType: 'images' } });

        expect(screen.queryByTestId('filter-count-badge')).not.toBeInTheDocument();
    });
});
