<script lang="ts">
    import type { AnnotationView } from '$lib/api/lightly_studio_local';
    import { useAnnotationLabelContext } from '$lib/contexts/SampleDetailsAnnotation.svelte';
    import { useAnnotationLabels } from '$lib/hooks/useAnnotationLabels/useAnnotationLabels';
    import { useCreateAnnotation } from '$lib/hooks/useCreateAnnotation/useCreateAnnotation';
    import { useDeleteAnnotation } from '$lib/hooks/useDeleteAnnotation/useDeleteAnnotation';
    import { useGlobalStorage } from '$lib/hooks/useGlobalStorage';
    import { addAnnotationsDeleteToUndoStack } from '$lib/services/addAnnotationsDeleteToUndoStack';
    import { isTextInputTarget } from '$lib/utils';
    import { LoaderCircle, Trash2, X } from '@lucide/svelte';
    import { toast } from 'svelte-sonner';

    type MultiSelectActionBarProps = {
        collectionId: string;
        annotations: AnnotationView[];
        refetch: () => void;
    };

    const { collectionId, annotations, refetch }: MultiSelectActionBarProps = $props();

    const {
        context: annotationLabelContext,
        setMultiSelectedAnnotationIds,
        setAnnotationId,
        setLastCreatedAnnotationId
    } = useAnnotationLabelContext();

    const annotationLabels = useAnnotationLabels(() => ({ collectionId }));
    const { createAnnotation } = useCreateAnnotation({ collectionId });
    const { deleteAnnotation } = useDeleteAnnotation({ collectionId });
    const { addReversibleAction } = useGlobalStorage();

    let isDeleting = $state(false);

    const selectedCount = $derived(annotationLabelContext.multiSelectedAnnotationIds?.size ?? 0);

    const clearSelection = () => setMultiSelectedAnnotationIds(new Set());

    const deleteSelectedAnnotations = async () => {
        if (isDeleting) return;

        const selectedIds = [...(annotationLabelContext.multiSelectedAnnotationIds ?? [])];
        if (selectedIds.length === 0) return;

        isDeleting = true;
        try {
            const results = await Promise.allSettled(
                selectedIds.map((annotationId) => deleteAnnotation(annotationId))
            );
            const deletedIds = selectedIds.filter(
                (_, index) => results[index].status === 'fulfilled'
            );
            const failedCount = selectedIds.length - deletedIds.length;

            const deletedAnnotations = annotations.filter((annotation) =>
                deletedIds.includes(annotation.sample_id)
            );
            if (deletedAnnotations.length > 0 && annotationLabels.data) {
                addAnnotationsDeleteToUndoStack({
                    annotations: deletedAnnotations,
                    labels: annotationLabels.data,
                    addReversibleAction,
                    createAnnotation,
                    refetch
                });
            }

            if (
                annotationLabelContext.annotationId &&
                deletedIds.includes(annotationLabelContext.annotationId)
            ) {
                setAnnotationId(null);
            }
            if (
                annotationLabelContext.lastCreatedAnnotationId &&
                deletedIds.includes(annotationLabelContext.lastCreatedAnnotationId)
            ) {
                setLastCreatedAnnotationId(null);
            }

            // Keep only the annotations that failed to delete selected.
            setMultiSelectedAnnotationIds(
                new Set(selectedIds.filter((id) => !deletedIds.includes(id)))
            );
            refetch();

            if (failedCount > 0) {
                toast.error(
                    `Failed to delete ${failedCount} of ${selectedIds.length} annotations. Please try again.`
                );
            } else {
                toast.success(
                    `Deleted ${deletedIds.length} annotation${deletedIds.length === 1 ? '' : 's'}`
                );
            }
        } catch (error) {
            toast.error('Failed to delete annotations. Please try again.');
            console.error('Error deleting annotations:', error);
        } finally {
            isDeleting = false;
        }
    };

    const handleWindowKeyDown = (event: KeyboardEvent) => {
        if (event.key !== 'Delete' || selectedCount === 0 || isTextInputTarget(event.target)) {
            return;
        }

        event.preventDefault();
        deleteSelectedAnnotations();
    };
</script>

<svelte:window onkeydown={handleWindowKeyDown} />

<div class="mb-1" data-testid="multi-select-action-bar">
    <div
        class="
      pointer-events-auto
      flex
      w-full
      select-none
      items-center
      gap-2
      rounded-lg
      bg-muted
      px-2
      py-1.5
      shadow-md
    "
    >
        <span class="flex-1 text-sm text-muted-foreground">
            {selectedCount} selected
        </span>
        <button
            type="button"
            aria-label="Clear selection"
            title="Clear selection"
            class="flex items-center justify-center rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-black/20 hover:text-foreground disabled:pointer-events-none disabled:opacity-50"
            disabled={selectedCount === 0 || isDeleting}
            onclick={clearSelection}
        >
            <X class="size-4" />
        </button>
        <button
            type="button"
            aria-label="Delete selected annotations"
            title="Delete selected annotations (Del)"
            data-testid="multi-select-delete-button"
            class="flex items-center justify-center gap-1.5 rounded-md bg-destructive px-2 py-1.5 text-sm text-destructive-foreground transition-colors hover:bg-destructive/90 disabled:pointer-events-none disabled:opacity-50"
            disabled={selectedCount === 0 || isDeleting}
            onclick={deleteSelectedAnnotations}
        >
            {#if isDeleting}
                <LoaderCircle class="size-4 animate-spin" />
            {:else}
                <Trash2 class="size-4" />
            {/if}
            Delete
        </button>
    </div>
</div>
