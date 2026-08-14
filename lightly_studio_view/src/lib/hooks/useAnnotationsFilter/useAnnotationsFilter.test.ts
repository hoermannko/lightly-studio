import { beforeEach, describe, expect, it, vi } from 'vitest';
import { get, writable } from 'svelte/store';
import type { AnnotationLabel } from '$lib/services/types';
import type {
    AnnotationConfidenceFilterValue,
    AnnotationSizeFilterValue
} from '../useGlobalStorage';

const selectedAnnotationFilterIds = writable<Set<string>>(new Set());
const annotationConfidenceFilters = writable<Record<string, AnnotationConfidenceFilterValue>>({});
const annotationSizeFilter = writable<AnnotationSizeFilterValue>({ min: null, max: null });
const setAnnotationSizeFilter = vi.fn((value: AnnotationSizeFilterValue) => {
    annotationSizeFilter.set(value);
});
const setSelectedAnnotationFilterIds = vi.fn((id: string) => {
    selectedAnnotationFilterIds.update((state) => {
        if (state.has(id)) {
            state.delete(id);
        } else {
            state.add(id);
        }
        return state;
    });
});
const clearSelectedAnnotationFilterIds = vi.fn(() => {
    selectedAnnotationFilterIds.update((state) => {
        state.clear();
        return state;
    });
});
const setAnnotationConfidenceFilter = vi.fn(
    (id: string, value: AnnotationConfidenceFilterValue) => {
        annotationConfidenceFilters.update((state) => ({ ...state, [id]: value }));
    }
);

vi.mock('../useGlobalStorage', async (importOriginal) => {
    const original = await importOriginal<typeof import('../useGlobalStorage')>();
    return {
        ...original,
        useGlobalStorage: () => ({
            selectedAnnotationFilterIds,
            annotationConfidenceFilters,
            setSelectedAnnotationFilterIds,
            setAnnotationConfidenceFilter,
            clearSelectedAnnotationFilterIds,
            annotationSizeFilter,
            setAnnotationSizeFilter
        })
    };
});

const mockTagsSelected = writable<Set<string>>(new Set());
vi.mock('../useTags/useTags', () => ({
    useTags: () => ({
        tagsSelected: mockTagsSelected
    })
}));

import {
    annotationMatchesSizeFilter,
    useSelectedAnnotationsFilter,
    useAnnotationsFilter
} from './useAnnotationsFilter';

describe('useSelectedAnnotationsFilter', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        selectedAnnotationFilterIds.set(new Set());
    });

    it('returns undefined annotationFilter when no labels selected', () => {
        const { annotationFilter } = useSelectedAnnotationsFilter();
        expect(get(annotationFilter)).toBeUndefined();
    });

    it('returns annotationFilter with filter_type and annotation_label_ids when labels selected', () => {
        selectedAnnotationFilterIds.set(new Set(['label-1', 'label-2']));
        const { annotationFilter } = useSelectedAnnotationsFilter();

        const filter = get(annotationFilter);
        expect(filter).toEqual({
            filter_type: 'annotations',
            annotation_label_ids: expect.arrayContaining(['label-1', 'label-2'])
        });
    });

    it('returns undefined annotationLabelIds when no labels selected', () => {
        const { annotationLabelIds } = useSelectedAnnotationsFilter();
        expect(get(annotationLabelIds)).toBeUndefined();
    });

    it('returns annotationLabelIds array when labels selected', () => {
        selectedAnnotationFilterIds.set(new Set(['label-1']));
        const { annotationLabelIds } = useSelectedAnnotationsFilter();
        expect(get(annotationLabelIds)).toEqual(['label-1']);
    });

    it('returns selectedAnnotationFilterIdsArray as string[]', () => {
        selectedAnnotationFilterIds.set(new Set(['a', 'b']));
        const { selectedAnnotationFilterIdsArray } = useSelectedAnnotationsFilter();
        expect(get(selectedAnnotationFilterIdsArray)).toEqual(expect.arrayContaining(['a', 'b']));
    });

    it('toggleSelectedAnnotationFilterId adds and removes ids', () => {
        const { toggleSelectedAnnotationFilterId } = useSelectedAnnotationsFilter();

        toggleSelectedAnnotationFilterId('label-1');
        expect(setSelectedAnnotationFilterIds).toHaveBeenCalledWith('label-1');
    });

    it('clearSelectedAnnotationFilterIds clears all', () => {
        selectedAnnotationFilterIds.set(new Set(['label-1', 'label-2']));
        const { clearSelectedAnnotationFilterIds: clear } = useSelectedAnnotationsFilter();

        clear();
        expect(clearSelectedAnnotationFilterIds).toHaveBeenCalled();
    });

    it('returns filter with only tag_ids when no labels selected but tags are selected', () => {
        mockTagsSelected.set(new Set(['tag-1', 'tag-2']));
        const { annotationFilter } = useSelectedAnnotationsFilter('some-collection-id');

        const filter = get(annotationFilter);
        expect(filter).toEqual({
            filter_type: 'annotations',
            tag_ids: expect.arrayContaining(['tag-1', 'tag-2'])
        });
        expect(filter?.annotation_label_ids).toBeUndefined();

        mockTagsSelected.set(new Set());
    });

    it('includes confidence_filters for selected labels with a confidence entry', () => {
        selectedAnnotationFilterIds.set(new Set(['label-1', 'label-2']));
        annotationConfidenceFilters.set({
            'label-1': { min: 0.4, max: 0.8, includeUnscored: false }
        });

        const { annotationFilter, confidenceFilters } = useSelectedAnnotationsFilter();

        expect(get(confidenceFilters)).toEqual([
            {
                annotation_label_id: 'label-1',
                min_confidence: 0.4,
                max_confidence: 0.8,
                include_unscored: false
            }
        ]);
        expect(get(annotationFilter)?.confidence_filters).toEqual([
            {
                annotation_label_id: 'label-1',
                min_confidence: 0.4,
                max_confidence: 0.8,
                include_unscored: false
            }
        ]);

        annotationConfidenceFilters.set({});
    });

    it('ignores confidence entries of unselected labels', () => {
        selectedAnnotationFilterIds.set(new Set(['label-1']));
        annotationConfidenceFilters.set({
            'label-2': { min: 0.4, max: 0.8, includeUnscored: true }
        });

        const { annotationFilter, confidenceFilters } = useSelectedAnnotationsFilter();

        expect(get(confidenceFilters)).toBeUndefined();
        expect(get(annotationFilter)?.confidence_filters).toBeUndefined();

        annotationConfidenceFilters.set({});
    });
});

describe('useAnnotationsFilter', () => {
    const mockLabels: AnnotationLabel[] = [
        { annotation_label_id: 'id-1', annotation_label_name: 'cat' },
        { annotation_label_id: 'id-2', annotation_label_name: 'dog' }
    ] as AnnotationLabel[];

    let annotationLabels: ReturnType<typeof writable<AnnotationLabel[] | undefined>>;

    beforeEach(() => {
        vi.clearAllMocks();
        selectedAnnotationFilterIds.set(new Set());
        annotationLabels = writable<AnnotationLabel[] | undefined>(mockLabels);
    });

    it('returns empty annotationFilterRows when no counts set', () => {
        const { annotationFilterRows } = useAnnotationsFilter({
            annotationLabels
        });
        expect(get(annotationFilterRows)).toEqual([]);
    });

    it('returns annotationFilterRows with selection state when counts are set', () => {
        selectedAnnotationFilterIds.set(new Set(['id-1']));

        const { annotationFilterRows, setAnnotationCounts } = useAnnotationsFilter({
            annotationLabels
        });

        setAnnotationCounts([
            { label_name: 'cat', total_count: 10, current_count: 5 },
            { label_name: 'dog', total_count: 8 }
        ]);

        const filters = get(annotationFilterRows);
        expect(filters).toEqual([
            { label_name: 'cat', total_count: 10, current_count: 5, selected: true },
            { label_name: 'dog', total_count: 8, selected: false }
        ]);
    });

    it('toggleAnnotationFilterSelection maps label name to id', () => {
        const { toggleAnnotationFilterSelection } = useAnnotationsFilter({
            annotationLabels
        });

        toggleAnnotationFilterSelection('cat');
        expect(setSelectedAnnotationFilterIds).toHaveBeenCalledWith('id-1');
    });

    it('toggleAnnotationFilterSelection does nothing for unknown label', () => {
        const { toggleAnnotationFilterSelection } = useAnnotationsFilter({
            annotationLabels
        });

        toggleAnnotationFilterSelection('unknown');
        expect(setSelectedAnnotationFilterIds).not.toHaveBeenCalled();
    });

    it('toggling off removes label and returns undefined filter', () => {
        selectedAnnotationFilterIds.set(new Set(['id-1']));

        const { annotationFilter, toggleAnnotationFilterSelection } = useAnnotationsFilter({
            annotationLabels
        });

        // Toggle off
        toggleAnnotationFilterSelection('cat');

        expect(get(annotationFilter)).toBeUndefined();
    });

    it('returns annotationFilterLabels mapping', () => {
        const { annotationFilterLabels } = useAnnotationsFilter({
            annotationLabels
        });

        expect(get(annotationFilterLabels)).toEqual({
            cat: 'id-1',
            dog: 'id-2'
        });
    });

    it('returns empty annotationFilterLabels when labels undefined', () => {
        annotationLabels.set(undefined);
        const { annotationFilterLabels } = useAnnotationsFilter({
            annotationLabels
        });

        expect(get(annotationFilterLabels)).toEqual({});
    });

    it('selectedAnnotationFilterNames returns selected label names', () => {
        selectedAnnotationFilterIds.set(new Set(['id-2']));

        const { selectedAnnotationFilterNames } = useAnnotationsFilter({
            annotationLabels
        });

        expect(get(selectedAnnotationFilterNames)).toEqual(['dog']);
    });
});

describe('annotation size filter', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        selectedAnnotationFilterIds.set(new Set());
        annotationSizeFilter.set({ min: null, max: null });
        mockTagsSelected.set(new Set());
    });

    it('produces a filter from the size bounds alone', () => {
        const { annotationFilter } = useSelectedAnnotationsFilter();
        annotationSizeFilter.set({ min: 10, max: 100 });

        expect(get(annotationFilter)).toEqual({
            filter_type: 'annotations',
            size_filter: { min_size: 10, max_size: 100 }
        });
    });

    it('combines size bounds with selected labels', () => {
        const { annotationFilter } = useSelectedAnnotationsFilter();
        selectedAnnotationFilterIds.set(new Set(['label-1']));
        annotationSizeFilter.set({ min: null, max: 64 });

        expect(get(annotationFilter)).toEqual({
            filter_type: 'annotations',
            annotation_label_ids: ['label-1'],
            size_filter: { min_size: null, max_size: 64 }
        });
    });

    it('omits the size filter when both bounds are unset', () => {
        const { annotationFilter } = useSelectedAnnotationsFilter();
        annotationSizeFilter.set({ min: null, max: null });

        expect(get(annotationFilter)).toBeUndefined();
    });
});

describe('annotationMatchesSizeFilter', () => {
    const detection = (width: number, height: number) => ({
        annotation_type: 'object_detection',
        object_detection_details: { width, height }
    });

    it('passes everything when no bound is set', () => {
        expect(annotationMatchesSizeFilter(detection(1, 1), { min: null, max: null })).toBe(true);
    });

    it('compares sqrt of the box area against the bounds', () => {
        // sqrt(20*80) = 40
        expect(annotationMatchesSizeFilter(detection(20, 80), { min: 40, max: 40 })).toBe(true);
        expect(annotationMatchesSizeFilter(detection(20, 80), { min: 41, max: null })).toBe(false);
        expect(annotationMatchesSizeFilter(detection(20, 80), { min: null, max: 39 })).toBe(false);
    });

    it('uses the segmentation bbox for masks', () => {
        const mask = {
            annotation_type: 'segmentation_mask',
            segmentation_details: { width: 10, height: 10 }
        };
        expect(annotationMatchesSizeFilter(mask, { min: 11, max: null })).toBe(false);
        expect(annotationMatchesSizeFilter(mask, { min: 10, max: 10 })).toBe(true);
    });

    it('never constrains annotations without a box', () => {
        expect(
            annotationMatchesSizeFilter({ annotation_type: 'classification' }, { min: 5, max: 10 })
        ).toBe(true);
        expect(
            annotationMatchesSizeFilter({ annotation_type: 'object_detection' }, { min: 5, max: 10 })
        ).toBe(true);
    });
});
