import type {
    InteractiveSegmentationPoint,
    InteractiveSegmentationResponse
} from '$lib/api/lightly_studio_local';
import { runInteractiveSegmentationMutation } from '$lib/api/lightly_studio_local/@tanstack/svelte-query.gen';
import { createMutation } from '@tanstack/svelte-query';

export const useInteractiveSegmentation = ({ collectionId }: { collectionId: string }) => {
    const mutation = createMutation(() => runInteractiveSegmentationMutation());

    const segmentWithPoints = async ({
        sampleId,
        points
    }: {
        sampleId: string;
        points: InteractiveSegmentationPoint[];
    }): Promise<InteractiveSegmentationResponse> => {
        return await mutation.mutateAsync({
            path: {
                collection_id: collectionId,
                sample_id: sampleId
            },
            body: { points }
        });
    };

    return {
        segmentWithPoints
    };
};
