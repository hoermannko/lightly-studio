<script lang="ts">
    import type { AnnotationView } from '$lib/api/lightly_studio_local';
    import { page } from '$app/state';
    import SampleAnnotationRect from '../SampleAnnotationRect/SampleAnnotationRect.svelte';
    import SelectClassDialog from '$lib/components/SelectClassDialog/SelectClassDialog.svelte';
    import {
        decodeRLEToBinaryMask,
        getImageCoordsFromMouse,
        maskToDataUrl
    } from '$lib/components/SampleAnnotation/utils';
    import { useAnnotationLabelContext } from '$lib/contexts/SampleDetailsAnnotation.svelte';
    import { useSmartSelectContext } from '$lib/contexts/SmartSelect.svelte';
    import { useAnnotationLabels } from '$lib/hooks/useAnnotationLabels/useAnnotationLabels';
    import { useCreateAnnotation } from '$lib/hooks/useCreateAnnotation/useCreateAnnotation';
    import { useCreateLabel } from '$lib/hooks/useCreateLabel/useCreateLabel';
    import { useDeleteAnnotation } from '$lib/hooks/useDeleteAnnotation/useDeleteAnnotation';
    import { useInteractiveSegmentation } from '$lib/hooks/useInteractiveSegmentation/useInteractiveSegmentation';
    import { useSelectClassDialog } from '$lib/hooks/useSelectClassDialog/useSelectClassDialog';
    import { useCollectionWithChildren } from '$lib/hooks/useCollection/useCollection';
    import { useGlobalStorage } from '$lib/hooks/useGlobalStorage';
    import { addAnnotationCreateToUndoStack } from '$lib/services/addAnnotationCreateToUndoStack';
    import { onDestroy } from 'svelte';
    import { toast } from 'svelte-sonner';

    type SampleSmartSelectRectProps = {
        sample: {
            width: number;
            height: number;
            annotations: AnnotationView[];
        };
        interactionRect?: SVGRectElement | undefined | null;
        sampleId: string;
        collectionId: string;
        scale?: number;
        refetch: () => void;
    };

    let {
        sample,
        interactionRect = $bindable<SVGRectElement>(),
        sampleId,
        collectionId,
        scale = 1,
        refetch
    }: SampleSmartSelectRectProps = $props();

    const smartSelect = useSmartSelectContext();
    const {
        context: annotationLabelContext,
        setAnnotationLabel,
        setLastCreatedAnnotationId
    } = useAnnotationLabelContext();
    const { addReversibleAction, updateLastAnnotationLabel } = useGlobalStorage();

    const labels = useAnnotationLabels(() => ({ collectionId }));
    const { createLabel } = useCreateLabel({ collectionId });
    const { createAnnotation } = useCreateAnnotation({ collectionId });
    const { deleteAnnotation } = useDeleteAnnotation({ collectionId });
    const { segmentWithPoints } = useInteractiveSegmentation({ collectionId });

    const {
        open: showSelectClassDialog,
        requestLabel,
        handleConfirm: handleClassSelected,
        handleCancel: handleClassDialogCancel
    } = useSelectClassDialog();

    const datasetId = $derived(page.params.dataset_id!);
    const { refetch: refetchRootCollection } = $derived.by(() =>
        useCollectionWithChildren({ collectionId: datasetId })
    );

    type MaskResult = {
        rle: number[];
        x: number;
        y: number;
        width: number;
        height: number;
    };

    let maskResult = $state<MaskResult | null>(null);
    // Only the response of the newest request may be applied.
    let requestSequence = 0;

    const MASK_PREVIEW_COLOR = { r: 59, g: 130, b: 246, a: 150 };

    const maskPreviewUrl = $derived.by(() => {
        if (!maskResult) return null;
        const mask = decodeRLEToBinaryMask(maskResult.rle, sample.width, sample.height);
        return maskToDataUrl(mask, sample.width, sample.height, MASK_PREVIEW_COLOR);
    });

    // Constant on-screen size: divide the desired screen pixels by the zoom
    // scale so zooming in on small objects never buries them under markers.
    const POINT_SCREEN_RADIUS_PX = 6;
    const pointRadius = $derived(POINT_SCREEN_RADIUS_PX / Math.max(scale, 0.01));

    const resetMask = () => {
        maskResult = null;
        smartSelect.hasMask = false;
        smartSelect.score = null;
    };

    const runSegmentation = async () => {
        const points = [...smartSelect.points];
        if (points.length === 0) {
            resetMask();
            return;
        }

        const sequence = ++requestSequence;
        smartSelect.isSegmenting = true;
        try {
            const result = await segmentWithPoints({ sampleId, points });
            if (sequence !== requestSequence) return;

            maskResult = {
                rle: result.segmentation_mask,
                x: result.x,
                y: result.y,
                width: result.width,
                height: result.height
            };
            smartSelect.hasMask = true;
            smartSelect.score = result.score;
        } catch (error) {
            if (sequence !== requestSequence) return;

            console.error('Smart select segmentation failed:', error);
            const detail = (error as { detail?: unknown })?.detail;
            toast.error(
                typeof detail === 'string' ? detail : 'Smart segmentation failed. Please try again.'
            );
            // Roll back the point that triggered the failed request so the
            // markers keep matching the shown mask.
            smartSelect.points = smartSelect.points.slice(0, -1);
            if (smartSelect.points.length === 0) resetMask();
        } finally {
            if (sequence === requestSequence) {
                smartSelect.isSegmenting = false;
            }
        }
    };

    const handleClick = (event: MouseEvent) => {
        if (smartSelect.isSegmenting) return;

        const coords = getImageCoordsFromMouse(
            event,
            interactionRect ?? null,
            sample.width,
            sample.height
        );
        if (!coords) return;

        smartSelect.points = [
            ...smartSelect.points,
            {
                x: Math.max(0, Math.min(coords.x, sample.width)),
                y: Math.max(0, Math.min(coords.y, sample.height)),
                positive: !event.shiftKey
            }
        ];
        runSegmentation();
    };

    const undoPoint = () => {
        if (smartSelect.isSegmenting || smartSelect.points.length === 0) return;
        smartSelect.points = smartSelect.points.slice(0, -1);
        runSegmentation();
    };

    const clear = () => {
        requestSequence++;
        smartSelect.points = [];
        smartSelect.isSegmenting = false;
        resetMask();
    };

    const accept = async () => {
        if (!maskResult || smartSelect.isSegmenting) return;

        try {
            let selectedLabelName = annotationLabelContext.annotationLabel;
            if (!selectedLabelName) {
                const result = await requestLabel();
                if (!result?.label) {
                    toast.error('Please select a class before creating an annotation');
                    return;
                }
                selectedLabelName = result.label;
                setAnnotationLabel(selectedLabelName);
                updateLastAnnotationLabel(collectionId, selectedLabelName);
            }

            let label = labels.data?.find(
                (label) => label.annotation_label_name === selectedLabelName
            );
            if (!label) {
                label = await createLabel({
                    dataset_id: datasetId,
                    annotation_label_name: selectedLabelName
                });
            }

            const newAnnotation = await createAnnotation({
                parent_sample_id: sampleId,
                annotation_type: 'segmentation_mask',
                x: maskResult.x,
                y: maskResult.y,
                width: maskResult.width,
                height: maskResult.height,
                segmentation_mask: maskResult.rle,
                annotation_label_id: label.annotation_label_id!,
                annotation_collection_name: annotationLabelContext.annotationSource ?? undefined
            });

            if (sample.annotations.length == 0) {
                refetchRootCollection();
            }

            addAnnotationCreateToUndoStack({
                annotation: newAnnotation,
                addReversibleAction,
                deleteAnnotation,
                refetch
            });

            refetch();
            setLastCreatedAnnotationId(newAnnotation.sample_id);
            clear();
            toast.success('Annotation created successfully');
        } catch (error) {
            toast.error('Failed to create annotation. Please try again.');
            console.error('Error creating annotation:', error);
        }
    };

    $effect(() => {
        smartSelect.actions = { undoPoint, clear, accept };
        return () => {
            smartSelect.actions = null;
        };
    });

    onDestroy(() => {
        // Leaving the tool discards the in-progress prompt.
        clear();
        handleClassDialogCancel();
    });
</script>

{#if maskPreviewUrl}
    <image
        href={maskPreviewUrl}
        x="0"
        y="0"
        width={sample.width}
        height={sample.height}
        pointer-events="none"
        data-testid="smart-select-mask-preview"
    />
{/if}
{#each smartSelect.points as point, index (index)}
    <circle
        cx={point.x}
        cy={point.y}
        r={pointRadius}
        fill={point.positive ? '#22c55e' : '#ef4444'}
        stroke="white"
        stroke-width={pointRadius / 3}
        pointer-events="none"
        data-testid={`smart-select-point-${point.positive ? 'positive' : 'negative'}`}
    />
{/each}
<SampleAnnotationRect bind:interactionRect cursor={'crosshair'} {sample} onclick={handleClick} />

<SelectClassDialog
    bind:open={$showSelectClassDialog}
    labels={labels.data?.map((l) => l.annotation_label_name ?? '').filter(Boolean) ?? []}
    onConfirm={handleClassSelected}
    onCancel={handleClassDialogCancel}
/>
