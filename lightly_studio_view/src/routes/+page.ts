import { readCollectionsOverview } from '$lib/api/lightly_studio_local/sdk.gen';
import type { PageLoad } from './$types';

export const load: PageLoad = async () => {
    const { data } = await readCollectionsOverview();

    // Newest first (the API already orders by created_at desc; sort defensively).
    const datasets = (data ?? []).toSorted(
        (a, b) => new Date(b.created_at || 0).getTime() - new Date(a.created_at || 0).getTime()
    );

    return { datasets };
};
