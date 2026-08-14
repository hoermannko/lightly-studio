import { derived, get, readonly, writable, type Readable } from 'svelte/store';
import type {
    AnnotationConfidenceFilter,
    AnnotationSizeFilter,
    AnnotationsFilter
} from '$lib/api/lightly_studio_local';
import type { Annotation } from '$lib/types';
import type { AnnotationLabel } from '$lib/services/types';
import {
    useGlobalStorage,
    type AnnotationConfidenceFilterValue,
    type AnnotationSizeFilterValue
} from '../useGlobalStorage';
import { useTags } from '../useTags/useTags';

export const buildConfidenceFilters = (
    selectedIds: Set<string>,
    confidenceValues: Record<string, AnnotationConfidenceFilterValue>
): AnnotationConfidenceFilter[] | undefined => {
    const filters = Array.from(selectedIds)
        .filter((id) => id in confidenceValues)
        .map((id) => ({
            annotation_label_id: id,
            min_confidence: confidenceValues[id].min,
            max_confidence: confidenceValues[id].max,
            include_unscored: confidenceValues[id].includeUnscored
        }));
    return filters.length > 0 ? filters : undefined;
};

export const buildSizeFilter = (
    value: AnnotationSizeFilterValue
): AnnotationSizeFilter | undefined => {
    if (value.min === null && value.max === null) return undefined;
    return {
        min_size: value.min,
        max_size: value.max
    };
};

/**
 * Client-side counterpart of the backend size predicate: size is √(width×height) of the
 * bounding box, compared as area against the squared bounds. Annotations without a box
 * (classifications, missing details) are not constrained.
 */
export const annotationMatchesSizeFilter = (
    annotation: {
        annotation_type: string;
        object_detection_details?: { width: number; height: number } | null;
        segmentation_details?: { width: number; height: number } | null;
    },
    value: AnnotationSizeFilterValue
): boolean => {
    if (value.min === null && value.max === null) return true;
    const details =
        annotation.annotation_type === 'object_detection'
            ? annotation.object_detection_details
            : annotation.annotation_type === 'segmentation_mask'
              ? annotation.segmentation_details
              : undefined;
    if (!details) return true;
    const area = details.width * details.height;
    if (value.min !== null && area < value.min * value.min) return false;
    if (value.max !== null && area > value.max * value.max) return false;
    return true;
};

/**
 * Low-level hook: manages selected annotation label IDs and produces an AnnotationsFilter.
 *
 * Optionally accepts a collectionId to include tag_ids from useTags.
 */
export function useSelectedAnnotationsFilter(collectionId?: string) {
    const {
        selectedAnnotationFilterIds,
        setSelectedAnnotationFilterIds: toggleSelectedAnnotationFilterId,
        clearSelectedAnnotationFilterIds,
        annotationConfidenceFilters,
        setAnnotationConfidenceFilter,
        annotationSizeFilter,
        setAnnotationSizeFilter
    } = useGlobalStorage();

    const selectedAnnotationFilterIdsArray: Readable<string[]> = derived(
        selectedAnnotationFilterIds,
        ($set) => Array.from($set)
    );

    let tagsSelected: Readable<Set<string>> | undefined;
    if (collectionId) {
        const tagsHook = useTags({ collection_id: collectionId, kind: ['annotation'] });
        tagsSelected = tagsHook.tagsSelected;
    }

    const annotationLabelIds: Readable<string[] | undefined> = derived(
        selectedAnnotationFilterIds,
        ($set) => ($set.size > 0 ? Array.from($set) : undefined)
    );

    const confidenceFilters: Readable<AnnotationConfidenceFilter[] | undefined> = derived(
        [selectedAnnotationFilterIds, annotationConfidenceFilters],
        ([$set, $confidenceValues]) => buildConfidenceFilters($set, $confidenceValues)
    );

    const annotationFilter: Readable<AnnotationsFilter | undefined> = derived(
        tagsSelected
            ? [
                  selectedAnnotationFilterIds,
                  annotationConfidenceFilters,
                  annotationSizeFilter,
                  tagsSelected
              ]
            : [selectedAnnotationFilterIds, annotationConfidenceFilters, annotationSizeFilter],
        (stores) => {
            const $set = stores[0] as Set<string>;
            const $confidenceValues = stores[1] as Record<string, AnnotationConfidenceFilterValue>;
            const $sizeValue = stores[2] as AnnotationSizeFilterValue;
            const $tags = stores[3] as Set<string> | undefined;

            const sizeFilter = buildSizeFilter($sizeValue);
            if ($set.size === 0 && (!$tags || $tags.size === 0) && !sizeFilter) {
                return undefined;
            }

            const filter: AnnotationsFilter = {
                filter_type: 'annotations'
            };
            if ($set.size > 0) {
                filter.annotation_label_ids = Array.from($set);
                const filters = buildConfidenceFilters($set, $confidenceValues);
                if (filters) {
                    filter.confidence_filters = filters;
                }
            }
            if (sizeFilter) {
                filter.size_filter = sizeFilter;
            }

            if ($tags && $tags.size > 0) {
                filter.tag_ids = Array.from($tags);
            }

            return filter;
        }
    );

    return {
        selectedAnnotationFilterIds: readonly(selectedAnnotationFilterIds),
        selectedAnnotationFilterIdsArray: readonly(selectedAnnotationFilterIdsArray),
        annotationLabelIds: readonly(annotationLabelIds),
        annotationFilter: readonly(annotationFilter),
        confidenceFilters: readonly(confidenceFilters),
        annotationConfidenceFilters: readonly(annotationConfidenceFilters),
        setAnnotationConfidenceFilter,
        annotationSizeFilter: readonly(annotationSizeFilter),
        setAnnotationSizeFilter,
        toggleSelectedAnnotationFilterId,
        clearSelectedAnnotationFilterIds
    };
}

interface AnnotationCount {
    label_name: string;
    total_count: number;
    current_count?: number;
}

/**
 * High-level hook: returns UI-ready annotation filter rows and a toggle-by-label-name function.
 *
 * Takes annotation labels (from useAnnotationLabels). Annotation counts are fed in via
 * setAnnotationCounts to avoid circular init-order issues in Svelte components.
 */
export function useAnnotationsFilter({
    annotationLabels,
    collectionId
}: {
    annotationLabels: Readable<AnnotationLabel[] | undefined>;
    collectionId?: string;
}) {
    const {
        selectedAnnotationFilterIds,
        selectedAnnotationFilterIdsArray,
        annotationLabelIds,
        annotationFilter,
        confidenceFilters,
        annotationConfidenceFilters,
        setAnnotationConfidenceFilter,
        annotationSizeFilter,
        setAnnotationSizeFilter,
        toggleSelectedAnnotationFilterId,
        clearSelectedAnnotationFilterIds
    } = useSelectedAnnotationsFilter(collectionId);

    // Internal writable for annotation counts, set via setAnnotationCounts
    const annotationCountsStore = writable<AnnotationCount[] | undefined>(undefined);

    const setAnnotationCounts = (counts: AnnotationCount[] | undefined) => {
        annotationCountsStore.set(counts);
    };

    // Name -> ID mapping
    const annotationFilterLabels: Readable<Record<string, string>> = derived(
        annotationLabels,
        ($labels) => {
            if (!$labels) return {};
            return $labels.reduce(
                (nameToIdMap: Record<string, string>, label: AnnotationLabel) => ({
                    ...nameToIdMap,
                    [label.annotation_label_name!]: label.annotation_label_id!
                }),
                {}
            );
        }
    );

    // Selected label names (reverse lookup)
    const selectedAnnotationFilterNames: Readable<string[]> = derived(
        [annotationFilterLabels, selectedAnnotationFilterIds],
        ([$labelsMap, $selectedIds]) => {
            const idsArray = Array.from($selectedIds);
            return Object.entries($labelsMap)
                .filter(([, id]) => idsArray.includes(id))
                .map(([name]) => name);
        }
    );

    // UI-ready rows for LabelsMenu
    const annotationFilterRows: Readable<Annotation[]> = derived(
        [annotationCountsStore, selectedAnnotationFilterNames],
        ([$counts, $selectedNames]) => {
            if (!$counts) return [];
            return $counts.map((annotation) => ({
                ...annotation,
                selected: $selectedNames.includes(annotation.label_name)
            }));
        }
    );

    // Toggle by label name
    const toggleAnnotationFilterSelection = (labelName: string) => {
        const labelsMap = get(annotationFilterLabels);
        const labelId = labelsMap[labelName];
        if (labelId) {
            toggleSelectedAnnotationFilterId(labelId);
        }
    };

    // Confidence filter values keyed by label name (LabelsMenu rows carry names only)
    const confidenceFilterValuesByName: Readable<Record<string, AnnotationConfidenceFilterValue>> =
        derived(
            [annotationFilterLabels, annotationConfidenceFilters],
            ([$labelsMap, $confidenceValues]) => {
                const byName: Record<string, AnnotationConfidenceFilterValue> = {};
                for (const [name, id] of Object.entries($labelsMap)) {
                    if ($confidenceValues[id]) {
                        byName[name] = $confidenceValues[id];
                    }
                }
                return byName;
            }
        );

    const setConfidenceFilterForLabelName = (
        labelName: string,
        value: AnnotationConfidenceFilterValue
    ) => {
        const labelId = get(annotationFilterLabels)[labelName];
        if (labelId) {
            setAnnotationConfidenceFilter(labelId, value);
        }
    };

    return {
        selectedAnnotationFilterIds,
        selectedAnnotationFilterIdsArray,
        annotationLabelIds,
        annotationFilter,
        confidenceFilters,
        confidenceFilterValuesByName,
        setConfidenceFilterForLabelName,
        annotationSizeFilter,
        setAnnotationSizeFilter,
        annotationFilterRows,
        annotationFilterLabels,
        selectedAnnotationFilterNames,
        setAnnotationCounts,
        toggleAnnotationFilterSelection,
        toggleSelectedAnnotationFilterId,
        clearSelectedAnnotationFilterIds
    };
}
