<script lang="ts">
    import { AnnotationType } from '$lib/api/lightly_studio_local';
    import SampleDetailsToolbarTooltip from '$lib/components/SampleDetails/SampleDetailsToolbarTooltip/SampleDetailsToolbarTooltip.svelte';
    import { useAnnotationLabelContext } from '$lib/contexts/SampleDetailsAnnotation.svelte';
    import { useSampleDetailsToolbarContext } from '$lib/contexts/SampleDetailsToolbar.svelte';
    import { onDestroy, onMount } from 'svelte';
    import { isTextInputTarget } from '$lib/utils';
    import BoundingBoxToolbarButton from '../BoundingBoxToolbarButton/BoundingBoxToolbarButton.svelte';
    import BrushToolbarButton from '../BrushToolbarButton/BrushToolbarButton.svelte';
    import CursorToolbarButton from '../CursorToolbarButton/CursorToolbarButton.svelte';
    import DragToolbarButton from '../DragToolbarButton/DragToolbarButton.svelte';
    import MultiSelectToolbarButton from '../MultiSelectToolbarButton/MultiSelectToolbarButton.svelte';
    import SmartSelectToolbarButton from '../SmartSelectToolbarButton/SmartSelectToolbarButton.svelte';
    import { useSettings } from '$lib/hooks/useSettings';

    // Not configurable via settings yet; the settings schema is backend-defined.
    const MULTI_SELECT_SHORTCUT = 'v';
    const SMART_SELECT_SHORTCUT = 'p';

    const { showSegmentationTool = true }: { showSegmentationTool?: boolean } = $props();

    const { settingsStore } = useSettings();
    let isSpacePressed = false;

    const onKeyDown = (e: KeyboardEvent) => {
        if (e.code === 'Space') {
            isSpacePressed = true;
            return;
        }

        if (isSpacePressed || isTextInputTarget(e.target)) {
            return;
        }

        const key = e.key.toLowerCase();
        if (key === $settingsStore.key_toolbar_selection) {
            e.preventDefault();
            onClickCursor();
        } else if (key === $settingsStore.key_toolbar_bounding_box) {
            e.preventDefault();
            onClickBoundingBox();
        } else if (key === $settingsStore.key_toolbar_segmentation_mask) {
            if (!showSegmentationTool) return;
            e.preventDefault();
            onClickBrush();
        } else if (key === $settingsStore.key_toolbar_drag) {
            e.preventDefault();
            onClickDrag();
        } else if (key === MULTI_SELECT_SHORTCUT) {
            e.preventDefault();
            onClickMultiSelect();
        } else if (key === SMART_SELECT_SHORTCUT) {
            if (!showSegmentationTool) return;
            e.preventDefault();
            onClickSmartSelect();
        }
    };

    const onKeyUp = (e: KeyboardEvent) => {
        if (e.code === 'Space') {
            isSpacePressed = false;
        }
    };

    const onWindowBlur = () => {
        isSpacePressed = false;
    };

    onMount(() => {
        window.addEventListener('keydown', onKeyDown);
        window.addEventListener('keyup', onKeyUp);
        window.addEventListener('blur', onWindowBlur);
    });

    onDestroy(() => {
        window.removeEventListener('keydown', onKeyDown);
        window.removeEventListener('keyup', onKeyUp);
        window.removeEventListener('blur', onWindowBlur);
    });

    const {
        context: annotationLabelContext,
        setAnnotationId,
        setAnnotationType,
        setLastCreatedAnnotationId,
        setIsDrawing,
        setIsErasing,
        setMultiSelectedAnnotationIds
    } = useAnnotationLabelContext();

    const {
        context: sampleDetailsToolbarContext,
        setBrushMode,
        setStatus
    } = useSampleDetailsToolbarContext();

    $effect(() => {
        // Reset annotation label and type when switching to cursor tool
        if (sampleDetailsToolbarContext.status === 'cursor') {
            if (!annotationLabelContext.isOnAnnotationDetailsView) setAnnotationId(null);
            setAnnotationType(null);
            setLastCreatedAnnotationId(null);
            setIsDrawing(false);
            setIsErasing(false);

            setBrushMode('brush');
        } else if (
            sampleDetailsToolbarContext.status === 'bounding-box' ||
            sampleDetailsToolbarContext.status === 'brush'
        ) {
            setLastCreatedAnnotationId(null);
            if (sampleDetailsToolbarContext.status === 'bounding-box') {
                if (!annotationLabelContext.isOnAnnotationDetailsView) {
                    setAnnotationType(AnnotationType.OBJECT_DETECTION);
                }
                setBrushMode('brush');
            } else if (sampleDetailsToolbarContext.status === 'brush') {
                setAnnotationType(AnnotationType.SEGMENTATION_MASK);
            }
        }
        if (sampleDetailsToolbarContext.status === 'drag') {
            setAnnotationType(null);
        }
        // Keep the multi-selection while temporarily panning (Space), drop it for other tools.
        if (
            sampleDetailsToolbarContext.status !== 'multi-select' &&
            sampleDetailsToolbarContext.status !== 'drag' &&
            annotationLabelContext.multiSelectedAnnotationIds?.size
        ) {
            setMultiSelectedAnnotationIds(new Set());
        }
    });

    const onClickBoundingBox = () => {
        if (annotationLabelContext.isOnAnnotationDetailsView) return;

        setStatus('bounding-box');
        setAnnotationType(AnnotationType.OBJECT_DETECTION);
        setAnnotationId(null);
        setLastCreatedAnnotationId(null);
    };

    const onClickCursor = () => {
        setStatus('cursor');
    };

    const onClickMultiSelect = () => {
        if (annotationLabelContext.isOnAnnotationDetailsView) return;

        setStatus('multi-select');
        setAnnotationType(null);
        setAnnotationId(null);
        setLastCreatedAnnotationId(null);
    };

    const onClickSmartSelect = () => {
        if (annotationLabelContext.isOnAnnotationDetailsView) return;

        setStatus('smart-select');
        setAnnotationType(null);
        setAnnotationId(null);
        setLastCreatedAnnotationId(null);
    };

    const onClickDrag = () => {
        setStatus('drag');
    };

    const onClickBrush = () => {
        if (!showSegmentationTool) return;

        setStatus('brush');
        setAnnotationType(AnnotationType.SEGMENTATION_MASK);
        if (!annotationLabelContext.isOnAnnotationDetailsView) setAnnotationId(null);
        setLastCreatedAnnotationId(null);
    };
</script>

<div class="pointer-events-none absolute left-1 top-1 z-20">
    <div
        class="
      pointer-events-auto
      flex
      select-none
      flex-col
      items-stretch
      gap-1
      rounded-lg
      bg-muted
      p-1
      shadow-md
    "
    >
        <SampleDetailsToolbarTooltip
            label="Select"
            shortcut={$settingsStore.key_toolbar_selection.toUpperCase()}
            action="select"
        >
            <CursorToolbarButton onclick={onClickCursor} />
        </SampleDetailsToolbarTooltip>
        {#if !annotationLabelContext.isOnAnnotationDetailsView}
            <SampleDetailsToolbarTooltip
                label="Multi-Select"
                shortcut={MULTI_SELECT_SHORTCUT.toUpperCase()}
                action="select multiple annotations"
                hint="Drag a box, Shift adds, click toggles"
            >
                <MultiSelectToolbarButton onclick={onClickMultiSelect} />
            </SampleDetailsToolbarTooltip>
        {/if}
        <SampleDetailsToolbarTooltip
            label="Drag"
            shortcut={$settingsStore.key_toolbar_drag.toUpperCase()}
            action="pan"
            hint="Hold Space to pan temporarily"
        >
            <DragToolbarButton onclick={onClickDrag} />
        </SampleDetailsToolbarTooltip>
        {#if !annotationLabelContext.isOnAnnotationDetailsView}
            <SampleDetailsToolbarTooltip
                label="Bounding Box"
                shortcut={$settingsStore.key_toolbar_bounding_box.toUpperCase()}
                action="draw"
            >
                <BoundingBoxToolbarButton onclick={onClickBoundingBox} />
            </SampleDetailsToolbarTooltip>
        {/if}
        {#if showSegmentationTool}
            <SampleDetailsToolbarTooltip
                label="Segmentation Mask Brush"
                shortcut={$settingsStore.key_toolbar_segmentation_mask.toUpperCase()}
                action="paint"
            >
                <BrushToolbarButton
                    onclick={onClickBrush}
                    isActive={sampleDetailsToolbarContext.status === 'brush' &&
                        annotationLabelContext.annotationType === AnnotationType.SEGMENTATION_MASK}
                />
            </SampleDetailsToolbarTooltip>
        {/if}
        {#if showSegmentationTool && !annotationLabelContext.isOnAnnotationDetailsView}
            <SampleDetailsToolbarTooltip
                label="Smart Segment (SAM)"
                shortcut={SMART_SELECT_SHORTCUT.toUpperCase()}
                action="segment from points"
                hint="Click adds, Shift+Click removes regions"
            >
                <SmartSelectToolbarButton onclick={onClickSmartSelect} />
            </SampleDetailsToolbarTooltip>
        {/if}
    </div>
</div>
