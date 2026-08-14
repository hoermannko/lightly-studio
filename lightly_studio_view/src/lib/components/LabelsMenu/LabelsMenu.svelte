<script lang="ts">
    import Segment from '$lib/components/Segment/Segment.svelte';
    import { Button } from '$lib/components/ui';
    import { Checkbox } from '$lib/components/ui/checkbox/index.js';
    import { Label } from '$lib/components/ui/label/index.js';
    import * as Popover from '$lib/components/ui/popover/index.js';
    import { Slider } from '$lib/components/ui/slider/index.js';
    import { Tooltip } from '$lib/components/ui/tooltip';
    import type { Annotation } from '$lib/types';
    import { formatInteger, resolveEffectiveColorBySource } from '$lib/utils';
    import { Check, Pencil, Trash2, X } from '@lucide/svelte';
    import { type Readable } from 'svelte/store';
    import AnnotationColorLegend from '../AnnotationColorLegend/AnnotationColorLegend.svelte';
    import { useAnnotationCollectionsFilter } from '$lib/hooks/useAnnotationCollectionsFilter/useAnnotationCollectionsFilter';
    import { useSettings } from '$lib/hooks/useSettings';
    import { useAnnotationClassVisibility } from '$lib/hooks';
    import {
        DEFAULT_CONFIDENCE_FILTER,
        type AnnotationConfidenceFilterValue
    } from '$lib/hooks/useGlobalStorage';
    import LabelVisibilityToggle from './LabelVisibilityToggle/LabelVisibilityToggle.svelte';

    interface Props {
        /** A list of filtered annotations */
        annotationFilterRows: Readable<Annotation[]>;
        /** Called when the user toggles an annotation class filter checkbox */
        onToggleAnnotationFilter: (label: string) => void;
        /** Whether to show the label visibility toggle */
        showVisibilityToggle?: boolean;
        /** When provided, each class row gets a delete action that removes the class
         * with all its annotations on all images. */
        onDeleteClass?: (labelName: string) => void;
        /** When provided, each class row gets a rename action that renames the class
         * on all images. Returns whether the rename succeeded so the editor knows
         * to close or stay open. */
        onRenameClass?: (labelName: string, newName: string) => Promise<boolean>;
        /** All class names in the dataset, including ones without annotations in the
         * current view. Names are unique per dataset, so the rename editor validates
         * against this full list, not just the visible rows. */
        existingClassNames?: Readable<string[]>;
        /** Confidence filter values per label name; only labels with a non-default
         * filter have an entry. */
        confidenceFilterValues?: Readable<Record<string, AnnotationConfidenceFilterValue>>;
        /** When provided, each checked class row gets a confidence range slider and
         * an "Include unscored" toggle. */
        onConfidenceFilterChange?: (
            labelName: string,
            value: AnnotationConfidenceFilterValue
        ) => void;
    }

    let {
        annotationFilterRows,
        onToggleAnnotationFilter,
        showVisibilityToggle = false,
        onDeleteClass,
        onRenameClass,
        existingClassNames,
        confidenceFilterValues,
        onConfidenceFilterChange
    }: Props = $props();

    const { selectedCollectionIds } = useAnnotationCollectionsFilter();
    const { enforceColoringByClassStore } = useSettings();
    const { hiddenClassNamesStore, toggleClassVisibility } = useAnnotationClassVisibility();

    let deleteConfirmationLabel = $state<string | null>(null);

    let renamingLabel = $state<string | null>(null);
    let renameValue = $state('');
    let isRenaming = $state(false);

    const renameError = $derived.by(() => {
        if (renamingLabel === null) return null;

        const trimmed = renameValue.trim();
        if (!trimmed) return 'Class name cannot be empty';
        if (trimmed === renamingLabel) return null;

        const isTaken =
            $annotationFilterRows.some((row) => row.label_name === trimmed) ||
            (existingClassNames !== undefined && ($existingClassNames ?? []).includes(trimmed));
        if (isTaken) {
            return `Class "${trimmed}" already exists in this dataset`;
        }
        return null;
    });

    const startRename = (labelName: string) => {
        renamingLabel = labelName;
        renameValue = labelName;
    };

    const cancelRename = () => {
        renamingLabel = null;
        renameValue = '';
    };

    const commitRename = async () => {
        if (!onRenameClass || renamingLabel === null || isRenaming) return;

        const trimmed = renameValue.trim();
        if (trimmed === renamingLabel) {
            cancelRename();
            return;
        }
        if (renameError) return;

        isRenaming = true;
        try {
            const success = await onRenameClass(renamingLabel, trimmed);
            if (success) cancelRename();
        } finally {
            isRenaming = false;
        }
    };

    const onRenameInputKeyDown = (event: KeyboardEvent) => {
        if (event.key === 'Enter') {
            event.preventDefault();
            commitRename();
        } else if (event.key === 'Escape') {
            event.preventDefault();
            event.stopPropagation();
            cancelRename();
        }
    };

    const focusAndSelect = (node: HTMLInputElement) => {
        node.focus();
        node.select();
    };

    const showClassColorLegend = $derived(
        !resolveEffectiveColorBySource({
            multipleSourcesVisible: $selectedCollectionIds.length > 1,
            enforceColoringByClass: $enforceColoringByClassStore
        })
    );
</script>

<Segment title="Annotation Classes">
    <div class="width-full space-y-2 overflow-hidden">
        {#if $annotationFilterRows.length === 0}
            <p class="text-sm text-diffuse-foreground">
                No annotations yet.
                <a
                    href="https://docs.lightly.ai/studio/concepts_and_tools/annotations"
                    target="_blank"
                    rel="noreferrer"
                    class="text-primary underline-offset-4 hover:underline"
                >
                    Label samples directly in LightlyStudio or import annotations from code.
                </a>
            </p>
        {:else}
            {#each $annotationFilterRows as { label_name, current_count, total_count, selected } (label_name)}
                {@const isHidden = $hiddenClassNamesStore.includes(label_name)}
                {#if renamingLabel === label_name}
                    <div class="width-full space-y-1">
                        <div class="flex items-center space-x-2">
                            {#if showClassColorLegend}
                                <AnnotationColorLegend
                                    labelName={label_name}
                                    className="h-3 w-3"
                                    {selected}
                                    testId="label-color-legend"
                                />
                            {/if}
                            <input
                                type="text"
                                bind:value={renameValue}
                                use:focusAndSelect
                                onkeydown={onRenameInputKeyDown}
                                disabled={isRenaming}
                                data-testid="rename-class-input"
                                aria-label={`New name for annotation class ${label_name}`}
                                class="h-7 min-w-0 flex-1 rounded-md border border-border bg-background px-2 text-sm focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-50"
                            />
                            <button
                                type="button"
                                aria-label={`Confirm renaming annotation class ${label_name}`}
                                data-testid="confirm-rename-annotation-class"
                                class="flex items-center disabled:pointer-events-none disabled:opacity-50"
                                disabled={renameError !== null || isRenaming}
                                onclick={commitRename}
                            >
                                <Check class="size-4 text-muted-foreground hover:text-foreground" />
                            </button>
                            <button
                                type="button"
                                aria-label={`Cancel renaming annotation class ${label_name}`}
                                data-testid="cancel-rename-annotation-class"
                                class="flex items-center"
                                onclick={cancelRename}
                            >
                                <X class="size-4 text-muted-foreground hover:text-foreground" />
                            </button>
                        </div>
                        {#if renameError}
                            <p
                                class="text-xs text-destructive-text"
                                data-testid="rename-class-error"
                            >
                                {renameError}
                            </p>
                        {/if}
                    </div>
                {:else}
                    <div class="width-full group flex items-center space-x-2" title={label_name}>
                        <Checkbox
                            id={label_name}
                            checked={selected}
                            aria-labelledby={`${label_name}-label`}
                            onCheckedChange={() => onToggleAnnotationFilter(label_name)}
                        />

                        <Label
                            id={`${label_name}-label`}
                            for={label_name}
                            data-testid="labels-menu-item"
                            class="flex min-w-0 flex-1 cursor-pointer items-center space-x-2 text-nowrap peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                        >
                            {#if showClassColorLegend}
                                <AnnotationColorLegend
                                    labelName={label_name}
                                    className="h-3 w-3"
                                    {selected}
                                    testId="label-color-legend"
                                />
                            {/if}
                            <p
                                class="flex-1 truncate text-base font-normal"
                                data-testid="label-menu-label-name"
                            >
                                {label_name}
                            </p>
                            {#if current_count}
                                <span
                                    class="text-sm text-diffuse-foreground"
                                    data-testid="label-menu-label-count"
                                    >{formatInteger(current_count)} of {formatInteger(
                                        total_count
                                    )}</span
                                >
                            {/if}
                        </Label>

                        {#if showVisibilityToggle}
                            <LabelVisibilityToggle
                                {isHidden}
                                labelName={label_name}
                                {toggleClassVisibility}
                            />
                        {/if}

                        {#if onRenameClass}
                            <Tooltip content="Rename this class on all images">
                                <button
                                    type="button"
                                    aria-label={`Rename annotation class ${label_name}`}
                                    class="flex items-center"
                                    onclick={() => startRename(label_name)}
                                >
                                    <Pencil
                                        data-testid={`label-rename-${label_name}`}
                                        class="size-4 text-muted-foreground hover:text-foreground"
                                    />
                                </button>
                            </Tooltip>
                        {/if}

                        {#if onDeleteClass}
                            <Popover.Root
                                open={deleteConfirmationLabel === label_name}
                                onOpenChange={(open: boolean) =>
                                    (deleteConfirmationLabel = open ? label_name : null)}
                            >
                                <Popover.Trigger>
                                    <Tooltip
                                        content="Delete this class and all its annotations on all images"
                                    >
                                        <span
                                            aria-label={`Delete annotation class ${label_name}`}
                                            class="flex items-center"
                                        >
                                            <Trash2
                                                data-testid={`label-delete-${label_name}`}
                                                class="size-4 text-muted-foreground hover:text-foreground"
                                            />
                                        </span>
                                    </Tooltip>
                                </Popover.Trigger>
                                <Popover.Content>
                                    You are going to delete the class "{label_name}" with all its {formatInteger(
                                        total_count
                                    )} annotations on all images. This action cannot be undone.
                                    <div class="mt-2 flex justify-end gap-2">
                                        <Button
                                            variant="destructive"
                                            size="sm"
                                            data-testid="confirm-delete-annotation-class"
                                            onclick={(e: MouseEvent) => {
                                                e.stopPropagation();
                                                deleteConfirmationLabel = null;
                                                onDeleteClass?.(label_name);
                                            }}>Delete</Button
                                        >
                                        <Button
                                            variant="outline"
                                            size="sm"
                                            onclick={(e: MouseEvent) => {
                                                e.stopPropagation();
                                                deleteConfirmationLabel = null;
                                            }}>Cancel</Button
                                        >
                                    </div>
                                </Popover.Content>
                            </Popover.Root>
                        {/if}
                    </div>
                {/if}

                {#if selected && onConfidenceFilterChange}
                    {@const confidence =
                        $confidenceFilterValues?.[label_name] ?? DEFAULT_CONFIDENCE_FILTER}
                    <div
                        class="mb-2 ml-6 mr-1 mt-0.5 space-y-1"
                        data-testid={`confidence-filter-${label_name}`}
                    >
                        <div class="flex items-center gap-2">
                            <span
                                class="w-7 shrink-0 text-right text-xs tabular-nums text-diffuse-foreground"
                                data-testid="confidence-filter-min"
                                >{confidence.min.toFixed(2)}</span
                            >
                            <div class="relative flex-1">
                                <Slider
                                    type="multiple"
                                    min={0}
                                    max={1}
                                    step={0.01}
                                    value={[confidence.min, confidence.max]}
                                    class="[&>span[data-orientation=horizontal]]:h-1.5 [&_[data-slider-thumb]]:size-3.5"
                                    onValueCommit={(newValues: number[]) =>
                                        onConfidenceFilterChange(label_name, {
                                            ...confidence,
                                            min: newValues[0],
                                            max: newValues[1]
                                        })}
                                />
                            </div>
                            <span
                                class="w-7 shrink-0 text-xs tabular-nums text-diffuse-foreground"
                                data-testid="confidence-filter-max"
                                >{confidence.max.toFixed(2)}</span
                            >
                        </div>
                        <div class="flex items-center gap-1.5">
                            <Checkbox
                                id={`${label_name}-include-unscored`}
                                class="size-3.5 [&_div]:size-3.5"
                                checked={confidence.includeUnscored}
                                onCheckedChange={() =>
                                    onConfidenceFilterChange(label_name, {
                                        ...confidence,
                                        includeUnscored: !confidence.includeUnscored
                                    })}
                            />
                            <Label
                                for={`${label_name}-include-unscored`}
                                class="cursor-pointer text-xs font-normal text-diffuse-foreground"
                            >
                                Include unscored
                            </Label>
                        </div>
                    </div>
                {/if}
            {/each}
        {/if}
    </div>
</Segment>
