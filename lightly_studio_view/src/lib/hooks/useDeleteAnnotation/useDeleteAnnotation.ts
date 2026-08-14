import { deleteAnnotationMutation } from '$lib/api/lightly_studio_local/@tanstack/svelte-query.gen';
import { createMutation, useQueryClient } from '@tanstack/svelte-query';
import { useImageAnnotationCountsQueryKey } from '$lib/hooks/useImageAnnotationCounts/useImageAnnotationCounts';

export const useDeleteAnnotation = ({ collectionId }: { collectionId: string }) => {
    const mutation = createMutation(() => deleteAnnotationMutation());

    const client = useQueryClient();

    const refetch = () => {
        client.invalidateQueries({
            queryKey: useImageAnnotationCountsQueryKey
        });
    };

    // mutateAsync, NOT mutate + callbacks wrapped in a Promise: a mutation
    // observer only fires mutate-level callbacks for its LATEST call, so with
    // concurrent deletes (multi-select) every promise but the last would hang
    // forever — deletes succeed server-side, but the UI never settles.
    const deleteAnnotation = async (annotationId: string): Promise<void> => {
        await mutation.mutateAsync({
            path: {
                collection_id: collectionId,
                annotation_id: annotationId
            }
        });
        refetch();
    };

    return {
        deleteAnnotation
    };
};
