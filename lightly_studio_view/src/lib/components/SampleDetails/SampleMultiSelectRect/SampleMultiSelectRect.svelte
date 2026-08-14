<script lang="ts">
    import type { AnnotationView } from '$lib/api/lightly_studio_local';
    import type { BoundingBox } from '$lib/types';
    import { drag, type D3DragEvent } from 'd3-drag';
    import { select } from 'd3-selection';
    import { onDestroy } from 'svelte';
    import SampleAnnotationRect from '../SampleAnnotationRect/SampleAnnotationRect.svelte';
    import { useAnnotationLabelContext } from '$lib/contexts/SampleDetailsAnnotation.svelte';
    import { findTopmostAnnotationIdAtPoint, getAnnotationIdsInRect } from './utils';

    type D3Event = D3DragEvent<SVGRectElement, unknown, unknown>;

    type SampleMultiSelectRectProps = {
        sample: {
            width: number;
            height: number;
            annotations: AnnotationView[];
        };
        interactionRect?: SVGRectElement | undefined | null;
        hideAnnotationsIds: Set<string>;
    };

    let {
        sample,
        interactionRect = $bindable<SVGRectElement>(),
        hideAnnotationsIds
    }: SampleMultiSelectRectProps = $props();

    const {
        context: annotationLabelContext,
        setIsDrawing,
        setMultiSelectedAnnotationIds
    } = useAnnotationLabelContext();

    let marqueeRect = $state<BoundingBox | null>(null);

    // Drags smaller than this (in image pixels) count as a click that toggles one annotation.
    const CLICK_THRESHOLD_PX = 4;

    const selectableFilter = () => ({
        hiddenIds: hideAnnotationsIds,
        lockedIds: annotationLabelContext.lockedAnnotationIds
    });

    const toImageCoords = (event: D3Event) => {
        const svgRect = interactionRect!.getBoundingClientRect();
        const x = ((event.sourceEvent.clientX - svgRect.left) / svgRect.width) * sample.width;
        const y = ((event.sourceEvent.clientY - svgRect.top) / svgRect.height) * sample.height;

        return {
            x: Math.max(0, Math.min(x, sample.width)),
            y: Math.max(0, Math.min(y, sample.height))
        };
    };

    const setupDragBehavior = () => {
        if (!interactionRect) return;

        let startPoint: { x: number; y: number } | null = null;
        // Selection present when the drag started; Shift extends it, a plain drag replaces it.
        let baseSelection = new Set<string>();
        let isAdditive = false;

        const applyMarqueeSelection = () => {
            if (!marqueeRect) return;

            const hits = getAnnotationIdsInRect(
                sample.annotations,
                marqueeRect,
                selectableFilter()
            );
            setMultiSelectedAnnotationIds(
                isAdditive ? new Set([...baseSelection, ...hits]) : new Set(hits)
            );
        };

        const dragBehavior = drag<SVGRectElement, unknown>()
            .on('start', (event: D3Event) => {
                // Disables panning while the marquee is dragged.
                setIsDrawing(true);
                isAdditive = event.sourceEvent.shiftKey === true;
                baseSelection = new Set(annotationLabelContext.multiSelectedAnnotationIds ?? []);
                startPoint = toImageCoords(event);
                marqueeRect = { ...startPoint, width: 0, height: 0 };
            })
            .on('drag', (event: D3Event) => {
                if (!startPoint) return;

                const current = toImageCoords(event);
                marqueeRect = {
                    x: Math.min(startPoint.x, current.x),
                    y: Math.min(startPoint.y, current.y),
                    width: Math.abs(current.x - startPoint.x),
                    height: Math.abs(current.y - startPoint.y)
                };
                applyMarqueeSelection();
            })
            .on('end', () => {
                if (
                    startPoint &&
                    marqueeRect &&
                    marqueeRect.width <= CLICK_THRESHOLD_PX &&
                    marqueeRect.height <= CLICK_THRESHOLD_PX
                ) {
                    const hitId = findTopmostAnnotationIdAtPoint(
                        sample.annotations,
                        startPoint,
                        selectableFilter()
                    );
                    const next = new Set(baseSelection);
                    if (hitId) {
                        if (next.has(hitId)) {
                            next.delete(hitId);
                        } else {
                            next.add(hitId);
                        }
                    } else if (!isAdditive) {
                        next.clear();
                    }
                    setMultiSelectedAnnotationIds(next);
                } else {
                    applyMarqueeSelection();
                }

                marqueeRect = null;
                startPoint = null;
                setIsDrawing(false);
            });

        select(interactionRect).call(dragBehavior);

        return () => {
            dragBehavior.on('start', null).on('drag', null).on('end', null);
        };
    };

    $effect(() => {
        return setupDragBehavior();
    });

    onDestroy(() => {
        setIsDrawing(false);
    });
</script>

{#if marqueeRect}
    <rect
        x={marqueeRect.x}
        y={marqueeRect.y}
        width={marqueeRect.width}
        height={marqueeRect.height}
        fill="rgba(59, 130, 246, 0.12)"
        stroke="rgb(59, 130, 246)"
        stroke-width="1.5"
        vector-effect="non-scaling-stroke"
        stroke-dasharray="6,4"
        pointer-events="none"
    />
{/if}
<SampleAnnotationRect bind:interactionRect cursor={'crosshair'} {sample} />
