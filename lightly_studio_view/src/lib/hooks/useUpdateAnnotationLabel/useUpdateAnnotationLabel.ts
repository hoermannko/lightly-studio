import { updateAnnotationLabelMutation } from '$lib/api/lightly_studio_local/@tanstack/svelte-query.gen';
import type { AnnotationLabelTable } from '$lib/api/lightly_studio_local';
import { createMutation, useQueryClient } from '@tanstack/svelte-query';

export const useUpdateAnnotationLabel = () => {
    const mutation = createMutation(() => updateAnnotationLabelMutation());

    const client = useQueryClient();

    const updateAnnotationLabel = async ({
        labelId,
        datasetId,
        labelName
    }: {
        labelId: string;
        datasetId: string;
        labelName: string;
    }): Promise<AnnotationLabelTable> => {
        const label = await mutation.mutateAsync({
            path: {
                label_id: labelId
            },
            body: {
                dataset_id: datasetId,
                annotation_label_name: labelName
            }
        });
        // Renaming a class touches nearly every view (grids, counts, overlays,
        // label list), so invalidate the whole cache.
        client.invalidateQueries();
        return label;
    };

    return {
        updateAnnotationLabel
    };
};
