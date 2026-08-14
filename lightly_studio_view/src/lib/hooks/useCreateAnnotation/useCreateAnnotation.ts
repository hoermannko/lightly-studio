import {
    type AnnotationCreateInput,
    type CreateAnnotationResponse
} from '$lib/api/lightly_studio_local';
import {
    createAnnotationMutation,
    readAnnotationCollectionsQueryKey
} from '$lib/api/lightly_studio_local/@tanstack/svelte-query.gen';
import { createMutation, useQueryClient } from '@tanstack/svelte-query';
import { useImageAnnotationCountsQueryKey } from '$lib/hooks/useImageAnnotationCounts/useImageAnnotationCounts';

export const useCreateAnnotation = ({ collectionId }: { collectionId: string }) => {
    const mutation = createMutation(() => createAnnotationMutation());
    const client = useQueryClient();

    const refetch = () => {
        client.invalidateQueries({
            queryKey: useImageAnnotationCountsQueryKey
        });
        // An annotation can be written to a brand-new source (collection) by name, so refresh
        // the source list to surface it in the pill and the side panel.
        client.invalidateQueries({
            queryKey: readAnnotationCollectionsQueryKey({ path: { collection_id: collectionId } })
        });
    };

    // mutateAsync, NOT mutate + callbacks wrapped in a Promise: a mutation
    // observer only fires mutate-level callbacks for its LATEST call, so
    // rapid consecutive creates (multi-annotation undo) could hang all but
    // the last promise even though the requests succeed.
    const createAnnotation = async (
        inputs: AnnotationCreateInput
    ): Promise<CreateAnnotationResponse> => {
        const data = await mutation.mutateAsync({
            path: {
                collection_id: collectionId
            },
            body: inputs
        });
        refetch();
        return data;
    };

    return {
        createAnnotation
    };
};
