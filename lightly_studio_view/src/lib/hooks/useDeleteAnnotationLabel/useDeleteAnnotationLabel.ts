import { deleteAnnotationLabelMutation } from '$lib/api/lightly_studio_local/@tanstack/svelte-query.gen';
import { createMutation, useQueryClient } from '@tanstack/svelte-query';

export const useDeleteAnnotationLabel = () => {
    const mutation = createMutation(() => deleteAnnotationLabelMutation());

    const client = useQueryClient();

    const deleteAnnotationLabel = ({ labelId }: { labelId: string }) =>
        new Promise<number>((resolve, reject) => {
            mutation.mutate(
                {
                    path: {
                        label_id: labelId
                    }
                },
                {
                    onSuccess: (data) => {
                        // Deleting a class touches nearly every view (grids, counts,
                        // overlays, label list), so invalidate the whole cache.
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
        deleteAnnotationLabel
    };
};
