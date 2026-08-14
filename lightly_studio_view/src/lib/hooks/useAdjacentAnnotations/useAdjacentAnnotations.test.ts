import { beforeEach, describe, expect, it, vi } from 'vitest';
import { writable } from 'svelte/store';
import { SampleType } from '$lib/api/lightly_studio_local';
import type {
    AnnotationConfidenceFilterValue,
    AnnotationSizeFilterValue
} from '../useGlobalStorage';

const useAdjacentSamplesMock = vi.fn();
const selectedAnnotationFilterIds = writable<Set<string>>(new Set());
const annotationConfidenceFilters = writable<Record<string, AnnotationConfidenceFilterValue>>({});
const annotationSizeFilter = writable<AnnotationSizeFilterValue>({ min: null, max: null });
const tagsSelected = writable<Set<string>>(new Set());
const tagsExcluded = writable<Set<string>>(new Set());

vi.mock('../useAdjacentSamples/useAdjacentSamples', () => ({
    useAdjacentSamples: (...args: unknown[]) => useAdjacentSamplesMock(...args)
}));

vi.mock('../useGlobalStorage', () => ({
    useGlobalStorage: () => ({
        selectedAnnotationFilterIds,
        annotationConfidenceFilters,
        annotationSizeFilter
    })
}));

vi.mock('../useTags/useTags', () => ({
    useTags: () => ({
        tagsSelected,
        tagsExcluded
    })
}));

import { useAdjacentAnnotations } from './useAdjacentAnnotations';

describe('useAdjacentAnnotations', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        useAdjacentSamplesMock.mockReset();
        selectedAnnotationFilterIds.set(new Set());
        annotationConfidenceFilters.set({});
        annotationSizeFilter.set({ min: null, max: null });
        tagsSelected.set(new Set());
        tagsExcluded.set(new Set());
        useAdjacentSamplesMock.mockReturnValue({ query: 'query-result', refetch: vi.fn() });
    });

    it('calls useAdjacentSamplesMock with selected labels and tags and returns its result', () => {
        selectedAnnotationFilterIds.set(new Set(['label-1', 'label-2']));
        annotationConfidenceFilters.set({
            'label-1': { min: 0.4, max: 0.8, includeUnscored: false }
        });
        annotationSizeFilter.set({ min: 32, max: null });
        tagsSelected.set(new Set(['tag-1']));
        tagsExcluded.set(new Set(['tag-2']));

        const result = useAdjacentAnnotations({ sampleId: 'ann-123', collectionId: 'col-9' });

        expect(useAdjacentSamplesMock).toHaveBeenCalledWith({
            params: {
                sampleId: 'ann-123',
                body: {
                    sample_type: SampleType.ANNOTATION,
                    collection_id: 'col-9',
                    filters: {
                        filter_type: 'annotations',
                        collection_ids: ['col-9'],
                        annotation_label_ids: ['label-1', 'label-2'],
                        confidence_filters: [
                            {
                                annotation_label_id: 'label-1',
                                min_confidence: 0.4,
                                max_confidence: 0.8,
                                include_unscored: false
                            }
                        ],
                        size_filter: { min_size: 32, max_size: null },
                        tag_ids: ['tag-1'],
                        not_tag_ids: ['tag-2']
                    }
                }
            }
        });
        expect(result).toEqual({ query: 'query-result', refetch: expect.any(Function) });
    });

    it('calls useAdjacentSamplesMock without label or tag filters when none are selected', () => {
        useAdjacentAnnotations({ sampleId: 'ann-456', collectionId: 'col-3' });

        expect(useAdjacentSamplesMock).toHaveBeenCalledWith({
            params: {
                sampleId: 'ann-456',
                body: {
                    sample_type: SampleType.ANNOTATION,
                    collection_id: 'col-3',
                    filters: {
                        filter_type: 'annotations',
                        collection_ids: ['col-3'],
                        annotation_label_ids: undefined,
                        tag_ids: undefined,
                        not_tag_ids: undefined
                    }
                }
            }
        });
    });
});
