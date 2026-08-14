import { AnnotationType, type AnnotationView } from '$lib/api/lightly_studio_local';
import type { BoundingBox } from '$lib/types';
import { getBoundingBox } from '../../SampleAnnotation/utils';

export type SelectableAnnotationFilter = {
    hiddenIds?: Set<string>;
    lockedIds?: Set<string>;
};

const isSelectable = (
    annotation: AnnotationView,
    { hiddenIds, lockedIds }: SelectableAnnotationFilter
) =>
    annotation.annotation_type !== AnnotationType.CLASSIFICATION &&
    !hiddenIds?.has(annotation.sample_id) &&
    !lockedIds?.has(annotation.sample_id);

const intersects = (a: BoundingBox, b: BoundingBox) =>
    a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y;

// IDs of all visible, unlocked annotations whose bounding box overlaps the marquee rect.
export const getAnnotationIdsInRect = (
    annotations: AnnotationView[],
    rect: BoundingBox,
    filter: SelectableAnnotationFilter = {}
): string[] =>
    annotations
        .filter((annotation) => isSelectable(annotation, filter))
        .filter((annotation) => intersects(getBoundingBox(annotation), rect))
        .map((annotation) => annotation.sample_id);

// The annotation under the cursor; the smallest bounding box wins so annotations
// covered by bigger ones stay clickable (mirrors sortByAnnotationArea rendering order).
export const findTopmostAnnotationIdAtPoint = (
    annotations: AnnotationView[],
    point: { x: number; y: number },
    filter: SelectableAnnotationFilter = {}
): string | null => {
    let best: { id: string; area: number } | null = null;

    for (const annotation of annotations) {
        if (!isSelectable(annotation, filter)) continue;

        const bbox = getBoundingBox(annotation);
        const isInside =
            point.x >= bbox.x &&
            point.x <= bbox.x + bbox.width &&
            point.y >= bbox.y &&
            point.y <= bbox.y + bbox.height;
        if (!isInside) continue;

        const area = bbox.width * bbox.height;
        if (!best || area < best.area) {
            best = { id: annotation.sample_id, area };
        }
    }

    return best?.id ?? null;
};
