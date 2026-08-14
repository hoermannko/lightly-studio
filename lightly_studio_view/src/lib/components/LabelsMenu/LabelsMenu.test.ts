import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { writable, type Writable } from 'svelte/store';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import LabelsMenu from './LabelsMenu.svelte';
import type { Annotation } from '$lib/types';

const mocks = vi.hoisted(() => ({
    selectedCollectionIds: null as unknown as Writable<string[]>,
    enforceColoringByClassStore: null as unknown as Writable<boolean>,
    hiddenClassNamesStore: null as unknown as Writable<string[]>,
    toggleClassVisibility: vi.fn()
}));

vi.mock('$lib/hooks/useAnnotationCollectionsFilter/useAnnotationCollectionsFilter', async () => {
    const { writable } = await import('svelte/store');
    mocks.selectedCollectionIds = writable<string[]>([]);
    return {
        useAnnotationCollectionsFilter: () => ({
            selectedCollectionIds: mocks.selectedCollectionIds
        })
    };
});

vi.mock('$lib/hooks/useSettings', async () => {
    const { writable } = await import('svelte/store');
    mocks.enforceColoringByClassStore = writable<boolean>(false);
    return {
        useSettings: () => ({
            enforceColoringByClassStore: mocks.enforceColoringByClassStore
        })
    };
});

vi.mock('$lib/hooks/useCustomLabelColors', async () => {
    const { writable } = await import('svelte/store');
    return {
        useCustomLabelColors: () => ({
            customLabelColorsStore: writable({}),
            colorVersion: writable(0),
            getCustomColor: () => undefined,
            setCustomColor: vi.fn(),
            hasCustomColor: () => false,
            deleteCustomColor: vi.fn(),
            clearCustomColors: vi.fn()
        })
    };
});

vi.mock('$lib/hooks/useAnnotationClassVisibility/useAnnotationClassVisibility', async () => {
    const { writable } = await import('svelte/store');
    mocks.hiddenClassNamesStore = writable<string[]>([]);
    return {
        useAnnotationClassVisibility: () => ({
            hiddenClassNamesStore: mocks.hiddenClassNamesStore,
            toggleClassVisibility: mocks.toggleClassVisibility,
            isClassHidden: (label: string) => ({
                subscribe: (fn: (v: boolean) => void) => {
                    let hidden: string[] = [];
                    const unsub = mocks.hiddenClassNamesStore.subscribe((v) => {
                        hidden = v;
                        fn(hidden.includes(label));
                    });
                    return unsub;
                }
            })
        })
    };
});

describe('LabelsMenu', () => {
    const twoLabels = writable<Annotation[]>([
        { label_name: 'car', current_count: 1, total_count: 1, selected: true },
        { label_name: 'person', current_count: 1, total_count: 1, selected: true }
    ]);
    const defaultProps = {
        annotationFilterRows: twoLabels,
        onToggleAnnotationFilter: vi.fn()
    };

    beforeEach(() => {
        mocks.selectedCollectionIds.set([]);
        mocks.enforceColoringByClassStore.set(false);
        mocks.hiddenClassNamesStore.set([]);
        mocks.toggleClassVisibility.mockReset();
    });

    it('shows class color legends when only one source is selected', () => {
        mocks.selectedCollectionIds.set(['col-a']);
        render(LabelsMenu, defaultProps);
        expect(screen.getAllByTestId('label-color-legend')).toHaveLength(2);
    });

    it('hides class color legends when multiple sources are selected and enforce is disabled', () => {
        mocks.selectedCollectionIds.set(['col-a', 'col-b']);
        mocks.enforceColoringByClassStore.set(false);
        render(LabelsMenu, defaultProps);
        expect(screen.queryByTestId('label-color-legend')).not.toBeInTheDocument();
    });

    it('shows class color legends when multiple sources are selected and enforce is enabled', () => {
        mocks.selectedCollectionIds.set(['col-a', 'col-b']);
        mocks.enforceColoringByClassStore.set(true);
        render(LabelsMenu, defaultProps);
        expect(screen.getAllByTestId('label-color-legend')).toHaveLength(2);
    });

    it('renders a row for each annotation label', () => {
        render(LabelsMenu, defaultProps);
        expect(screen.getAllByTestId('labels-menu-item')).toHaveLength(2);
        expect(screen.getByText('car')).toBeInTheDocument();
        expect(screen.getByText('person')).toBeInTheDocument();
    });

    it('shows visibility toggle buttons when showVisibilityToggle is true', () => {
        render(LabelsMenu, { ...defaultProps, showVisibilityToggle: true });
        expect(screen.getAllByTestId('label-visibility-toggle')).toHaveLength(2);
    });

    it('calls toggleClassVisibility when visibility button is clicked', async () => {
        render(LabelsMenu, { ...defaultProps, showVisibilityToggle: true });
        const [carToggle] = screen.getAllByTestId('label-visibility-toggle');
        await userEvent.click(carToggle);
        expect(mocks.toggleClassVisibility).toHaveBeenCalledWith('car');
    });

    it('shows EyeOff icon for hidden classes', () => {
        mocks.hiddenClassNamesStore.set(['car']);
        render(LabelsMenu, { ...defaultProps, showVisibilityToggle: true });
        expect(screen.getByLabelText('Show annotation class car')).toBeInTheDocument();
        expect(screen.getByLabelText('Hide annotation class person')).toBeInTheDocument();
    });

    it('hides the class delete action when onDeleteClass is omitted', () => {
        render(LabelsMenu, defaultProps);
        expect(screen.queryByTestId('label-delete-car')).not.toBeInTheDocument();
    });

    it('deletes a class after confirming the delete popover', async () => {
        const onDeleteClass = vi.fn();
        render(LabelsMenu, { ...defaultProps, onDeleteClass });

        await userEvent.click(screen.getByTestId('label-delete-car'));
        await userEvent.click(screen.getByTestId('confirm-delete-annotation-class'));

        expect(onDeleteClass).toHaveBeenCalledWith('car');
    });

    it('does not delete a class when the popover is cancelled', async () => {
        const onDeleteClass = vi.fn();
        render(LabelsMenu, { ...defaultProps, onDeleteClass });

        await userEvent.click(screen.getByTestId('label-delete-car'));
        await userEvent.click(screen.getByText('Cancel'));

        expect(onDeleteClass).not.toHaveBeenCalled();
        expect(screen.queryByTestId('confirm-delete-annotation-class')).not.toBeInTheDocument();
    });

    it('hides the class rename action when onRenameClass is omitted', () => {
        render(LabelsMenu, defaultProps);
        expect(screen.queryByTestId('label-rename-car')).not.toBeInTheDocument();
    });

    it('renames a class via the inline editor and Enter', async () => {
        const onRenameClass = vi.fn().mockResolvedValue(true);
        render(LabelsMenu, { ...defaultProps, onRenameClass });

        await userEvent.click(screen.getByTestId('label-rename-car'));
        const input = screen.getByTestId('rename-class-input');
        await userEvent.clear(input);
        await userEvent.type(input, 'truck{Enter}');

        expect(onRenameClass).toHaveBeenCalledWith('car', 'truck');
        expect(screen.queryByTestId('rename-class-input')).not.toBeInTheDocument();
    });

    it('renames a class via the confirm button', async () => {
        const onRenameClass = vi.fn().mockResolvedValue(true);
        render(LabelsMenu, { ...defaultProps, onRenameClass });

        await userEvent.click(screen.getByTestId('label-rename-car'));
        const input = screen.getByTestId('rename-class-input');
        await userEvent.clear(input);
        await userEvent.type(input, 'truck');
        await userEvent.click(screen.getByTestId('confirm-rename-annotation-class'));

        expect(onRenameClass).toHaveBeenCalledWith('car', 'truck');
    });

    it('cancels the rename via Escape without calling onRenameClass', async () => {
        const onRenameClass = vi.fn().mockResolvedValue(true);
        render(LabelsMenu, { ...defaultProps, onRenameClass });

        await userEvent.click(screen.getByTestId('label-rename-car'));
        const input = screen.getByTestId('rename-class-input');
        await userEvent.clear(input);
        await userEvent.type(input, 'truck{Escape}');

        expect(onRenameClass).not.toHaveBeenCalled();
        expect(screen.queryByTestId('rename-class-input')).not.toBeInTheDocument();
        expect(screen.getByText('car')).toBeInTheDocument();
    });

    it('blocks renaming to an existing class name', async () => {
        const onRenameClass = vi.fn().mockResolvedValue(true);
        render(LabelsMenu, { ...defaultProps, onRenameClass });

        await userEvent.click(screen.getByTestId('label-rename-car'));
        const input = screen.getByTestId('rename-class-input');
        await userEvent.clear(input);
        await userEvent.type(input, 'person{Enter}');

        expect(onRenameClass).not.toHaveBeenCalled();
        expect(screen.getByTestId('rename-class-error')).toHaveTextContent(
            'Class "person" already exists'
        );
        expect(screen.getByTestId('confirm-rename-annotation-class')).toBeDisabled();
    });

    it('blocks renaming to a class that exists in the dataset but not in the rows', async () => {
        const onRenameClass = vi.fn().mockResolvedValue(true);
        render(LabelsMenu, {
            ...defaultProps,
            onRenameClass,
            existingClassNames: writable(['car', 'person', 'activities'])
        });

        await userEvent.click(screen.getByTestId('label-rename-car'));
        const input = screen.getByTestId('rename-class-input');
        await userEvent.clear(input);
        await userEvent.type(input, 'activities{Enter}');

        expect(onRenameClass).not.toHaveBeenCalled();
        expect(screen.getByTestId('rename-class-error')).toHaveTextContent(
            'Class "activities" already exists in this dataset'
        );
    });

    it('blocks renaming to an empty name', async () => {
        const onRenameClass = vi.fn().mockResolvedValue(true);
        render(LabelsMenu, { ...defaultProps, onRenameClass });

        await userEvent.click(screen.getByTestId('label-rename-car'));
        await userEvent.clear(screen.getByTestId('rename-class-input'));
        await userEvent.keyboard('{Enter}');

        expect(onRenameClass).not.toHaveBeenCalled();
        expect(screen.getByTestId('rename-class-error')).toHaveTextContent(
            'Class name cannot be empty'
        );
    });

    it('closes the editor without calling onRenameClass when the name is unchanged', async () => {
        const onRenameClass = vi.fn().mockResolvedValue(true);
        render(LabelsMenu, { ...defaultProps, onRenameClass });

        await userEvent.click(screen.getByTestId('label-rename-car'));
        await userEvent.keyboard('{Enter}');

        expect(onRenameClass).not.toHaveBeenCalled();
        expect(screen.queryByTestId('rename-class-input')).not.toBeInTheDocument();
    });

    it('keeps the editor open when the rename fails', async () => {
        const onRenameClass = vi.fn().mockResolvedValue(false);
        render(LabelsMenu, { ...defaultProps, onRenameClass });

        await userEvent.click(screen.getByTestId('label-rename-car'));
        const input = screen.getByTestId('rename-class-input');
        await userEvent.clear(input);
        await userEvent.type(input, 'truck{Enter}');

        expect(onRenameClass).toHaveBeenCalledWith('car', 'truck');
        expect(screen.getByTestId('rename-class-input')).toBeInTheDocument();
    });

    it('hides the confidence filter when onConfidenceFilterChange is omitted', () => {
        render(LabelsMenu, defaultProps);
        expect(screen.queryByTestId('confidence-filter-car')).not.toBeInTheDocument();
    });

    it('shows the confidence filter only for checked classes', () => {
        const rows = writable<Annotation[]>([
            { label_name: 'car', current_count: 1, total_count: 1, selected: true },
            { label_name: 'person', current_count: 1, total_count: 1, selected: false }
        ]);
        render(LabelsMenu, {
            ...defaultProps,
            annotationFilterRows: rows,
            confidenceFilterValues: writable({}),
            onConfidenceFilterChange: vi.fn()
        });
        expect(screen.getByTestId('confidence-filter-car')).toBeInTheDocument();
        expect(screen.queryByTestId('confidence-filter-person')).not.toBeInTheDocument();
    });

    it('renders stored confidence values and defaults for classes without an entry', () => {
        render(LabelsMenu, {
            ...defaultProps,
            confidenceFilterValues: writable({
                car: { min: 0.4, max: 0.8, includeUnscored: false }
            }),
            onConfidenceFilterChange: vi.fn()
        });

        const carFilter = screen.getByTestId('confidence-filter-car');
        expect(carFilter).toHaveTextContent('0.40');
        expect(carFilter).toHaveTextContent('0.80');
        const personFilter = screen.getByTestId('confidence-filter-person');
        expect(personFilter).toHaveTextContent('0.00');
        expect(personFilter).toHaveTextContent('1.00');
    });

    it('toggles include-unscored via the checkbox', async () => {
        const onConfidenceFilterChange = vi.fn();
        render(LabelsMenu, {
            ...defaultProps,
            confidenceFilterValues: writable({
                car: { min: 0.4, max: 0.8, includeUnscored: true }
            }),
            onConfidenceFilterChange
        });

        const carFilter = screen.getByTestId('confidence-filter-car');
        await userEvent.click(carFilter.querySelector('#car-include-unscored')!);

        expect(onConfidenceFilterChange).toHaveBeenCalledWith('car', {
            min: 0.4,
            max: 0.8,
            includeUnscored: false
        });
    });
});
