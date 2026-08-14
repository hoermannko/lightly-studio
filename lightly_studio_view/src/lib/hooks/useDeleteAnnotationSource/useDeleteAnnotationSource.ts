import { deleteAnnotationSourceMutation } from '$lib/api/lightly_studio_local/@tanstack/svelte-query.gen';
import { createMutation, useQueryClient } from '@tanstack/svelte-query';

export const useDeleteAnnotationSource = ({ collectionId }: { collectionId: string }) => {
    const mutation = createMutation(() => deleteAnnotationSourceMutation());

    const client = useQueryClient();

    const deleteAnnotationSource = ({
        annotationCollectionId
    }: {
        annotationCollectionId: string;
    }) =>
        new Promise<number>((resolve, reject) => {
            mutation.mutate(
                {
                    path: {
                        collection_id: collectionId,
                        annotation_collection_id: annotationCollectionId
                    }
                },
                {
                    onSuccess: (data) => {
                        // Deleting a source touches nearly every view (grids, counts,
                        // overlays, source list), so invalidate the whole cache.
                        client.invalidateQueries();
                        resolve(data.deleted_annotations_count);
                    },
                    onError: (error) => {
                        reject(error);
                    }
                }
            );
        });

    return {
        deleteAnnotationSource
    };
};
