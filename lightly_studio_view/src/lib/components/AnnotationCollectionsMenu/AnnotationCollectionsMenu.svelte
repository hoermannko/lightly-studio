<script lang="ts">
    import Segment from '$lib/components/Segment/Segment.svelte';
    import { SideMenu } from '$lib/components/SideMenu';
    import type { MenuItemType } from '$lib/components/SideMenu/types';
    import { Button } from '$lib/components/ui';
    import * as Popover from '$lib/components/ui/popover/index.js';
    import { Tooltip } from '$lib/components/ui/tooltip';
    import { useAnnotationCollections } from '$lib/hooks/useAnnotationCollections/useAnnotationCollections';
    import { useAnnotationCollectionsFilter } from '$lib/hooks/useAnnotationCollectionsFilter/useAnnotationCollectionsFilter';
    import { useDeleteAnnotationSource } from '$lib/hooks/useDeleteAnnotationSource/useDeleteAnnotationSource';
    import { useSettings } from '$lib/hooks/useSettings';
    import { resolveEffectiveColorBySource } from '$lib/utils';
    import { Trash2 } from '@lucide/svelte';
    import { toast } from 'svelte-sonner';

    interface Props {
        collectionId: string;
    }

    let { collectionId }: Props = $props();

    const annotationCollectionsQuery = useAnnotationCollections(() => ({ collectionId }));
    const items = $derived(
        (annotationCollectionsQuery.data ?? []).map((c) => ({ id: c.collection_id, name: c.name }))
    );

    const { setSelectedCollectionIds, selectedCollectionIds, seedSelectionIfNeeded } =
        useAnnotationCollectionsFilter();
    const { enforceColoringByClassStore } = useSettings();
    const { deleteAnnotationSource } = useDeleteAnnotationSource({ collectionId });

    const isEnabled = $derived(items.length > 1);

    // Seed all sources the first time this collection is shown; remounts (e.g. returning
    // from image details) keep the user's existing selection. See seedSelectionIfNeeded.
    $effect(() => {
        if (isEnabled) {
            seedSelectionIfNeeded(collectionId, items);
        }
    });

    let deleteConfirmationId = $state<string | null>(null);

    const handleDeleteSource = async (item: MenuItemType) => {
        try {
            const deletedCount = await deleteAnnotationSource({
                annotationCollectionId: item.id
            });
            setSelectedCollectionIds($selectedCollectionIds.filter((id) => id !== item.id));
            toast.success(
                `Deleted annotation source "${item.name}" with ${deletedCount} annotations`
            );
        } catch {
            toast.error('Failed to delete annotation source. Please try again.');
        }
    };
</script>

{#snippet sourceAction(item: MenuItemType)}
    <Popover.Root
        open={deleteConfirmationId === item.id}
        onOpenChange={(open: boolean) => (deleteConfirmationId = open ? item.id : null)}
    >
        <Popover.Trigger>
            <Tooltip content="Delete this source and all its annotations on all images">
                <span
                    aria-label={`Delete annotation source ${item.name}`}
                    class="flex items-center"
                >
                    <Trash2
                        data-testid={`annotation-source-delete-${item.name}`}
                        class="size-4 text-muted-foreground hover:text-foreground"
                    />
                </span>
            </Tooltip>
        </Popover.Trigger>
        <Popover.Content>
            You are going to delete the annotation source "{item.name}" with all its annotations on
            all images. This action cannot be undone.
            <div class="mt-2 flex justify-end gap-2">
                <Button
                    variant="destructive"
                    size="sm"
                    data-testid="confirm-delete-annotation-source"
                    onclick={(e: MouseEvent) => {
                        e.stopPropagation();
                        deleteConfirmationId = null;
                        handleDeleteSource(item);
                    }}>Delete</Button
                >
                <Button
                    variant="outline"
                    size="sm"
                    onclick={(e: MouseEvent) => {
                        e.stopPropagation();
                        deleteConfirmationId = null;
                    }}>Cancel</Button
                >
            </div>
        </Popover.Content>
    </Popover.Root>
{/snippet}

{#if isEnabled}
    <Segment title="Annotation Sources">
        <SideMenu
            showColorMarker={resolveEffectiveColorBySource({
                multipleSourcesVisible: $selectedCollectionIds.length > 1,
                enforceColoringByClass: $enforceColoringByClassStore
            })}
            enableColorPicker
            {items}
            selectedItemsIds={$selectedCollectionIds}
            onChangeSelectedItems={setSelectedCollectionIds}
            itemAction={sourceAction}
        />
    </Segment>
{/if}
