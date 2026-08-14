import { deleteAnnotationsBySourceForSampleMutation } from '$lib/api/lightly_studio_local/@tanstack/svelte-query.gen';
import { createMutation, useQueryClient } from '@tanstack/svelte-query';
import { useImageAnnotationCountsQueryKey } from '$lib/hooks/useImageAnnotationCounts/useImageAnnotationCounts';

export const useDeleteAnnotationsBySource = ({ collectionId }: { collectionId: string }) => {
    const mutation = createMutation(() => deleteAnnotationsBySourceForSampleMutation());

    const client = useQueryClient();

    const refetch = () => {
        client.invalidateQueries({
            queryKey: useImageAnnotationCountsQueryKey
        });
    };

    const deleteAnnotationsBySource = ({
        annotationCollectionId,
        parentSampleId
    }: {
        annotationCollectionId: string;
        parentSampleId: string;
    }) =>
        new Promise<number>((resolve, reject) => {
            mutation.mutate(
                {
                    path: {
                        collection_id: collectionId
                    },
                    query: {
                        annotation_collection_id: annotationCollectionId,
                        parent_sample_id: parentSampleId
                    }
                },
                {
                    onSuccess: (data) => {
                        refetch();
                        resolve(data.deleted_count);
                    },
                    onError: (error) => {
                        reject(error);
                    }
                }
            );
        });

    return {
        deleteAnnotationsBySource
    };
};
