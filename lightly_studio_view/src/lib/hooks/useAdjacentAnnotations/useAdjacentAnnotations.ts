import { SampleType } from '$lib/api/lightly_studio_local';
import { get } from 'svelte/store';
import { useAdjacentSamples } from '../useAdjacentSamples/useAdjacentSamples';
import { buildConfidenceFilters, buildSizeFilter } from '../useAnnotationsFilter/useAnnotationsFilter';
import { useGlobalStorage } from '../useGlobalStorage';
import { useTags } from '../useTags/useTags';

export const useAdjacentAnnotations = ({
    sampleId,
    collectionId
}: {
    sampleId: string;
    collectionId: string;
}) => {
    const { selectedAnnotationFilterIds, annotationConfidenceFilters, annotationSizeFilter } =
        useGlobalStorage();
    const { tagsSelected, tagsExcluded } = useTags({ collection_id: collectionId });

    return useAdjacentSamples({
        params: {
            sampleId,
            body: {
                sample_type: SampleType.ANNOTATION,
                collection_id: collectionId,
                filters: {
                    filter_type: 'annotations',
                    collection_ids: [collectionId],
                    annotation_label_ids:
                        get(selectedAnnotationFilterIds).size > 0
                            ? Array.from(get(selectedAnnotationFilterIds))
                            : undefined,
                    confidence_filters: buildConfidenceFilters(
                        get(selectedAnnotationFilterIds),
                        get(annotationConfidenceFilters)
                    ),
                    size_filter: buildSizeFilter(get(annotationSizeFilter)),
                    tag_ids: get(tagsSelected).size > 0 ? Array.from(get(tagsSelected)) : undefined,
                    not_tag_ids:
                        get(tagsExcluded).size > 0 ? Array.from(get(tagsExcluded)) : undefined
                }
            }
        }
    });
};
