<script lang="ts">
    import Segment from '$lib/components/Segment/Segment.svelte';
    import { Input } from '$lib/components/ui/input';
    import { Tooltip } from '$lib/components/ui/tooltip';
    import { X } from '@lucide/svelte';
    import type { Readable } from 'svelte/store';
    import {
        DEFAULT_SIZE_FILTER,
        type AnnotationSizeFilterValue
    } from '$lib/hooks/useGlobalStorage';

    let {
        sizeFilter,
        onChange
    }: {
        sizeFilter: Readable<AnnotationSizeFilterValue>;
        onChange: (value: AnnotationSizeFilterValue) => void;
    } = $props();

    const isActive = $derived($sizeFilter.min !== null || $sizeFilter.max !== null);

    const parse = (raw: string): number | null => {
        if (raw.trim() === '') return null;
        const parsed = Number(raw);
        return Number.isNaN(parsed) || parsed < 0 ? null : parsed;
    };

    // Committed on change (blur/Enter), not per keystroke, so typing does not
    // refetch the grids for every digit.
    const commitMin = (event: Event) => {
        onChange({ ...$sizeFilter, min: parse((event.currentTarget as HTMLInputElement).value) });
    };

    const commitMax = (event: Event) => {
        onChange({ ...$sizeFilter, max: parse((event.currentTarget as HTMLInputElement).value) });
    };

    const blurOnEnter = (event: KeyboardEvent) => {
        if (event.key === 'Enter') {
            (event.currentTarget as HTMLInputElement).blur();
        }
    };

    const clear = () => onChange({ ...DEFAULT_SIZE_FILTER });
</script>

<Segment title="Annotation Size">
    <div class="space-y-2">
        <Tooltip
            content="Size is the square root of the box area (√(width×height)) in pixels. Classifications are unaffected."
        >
            <p class="text-xs text-diffuse-foreground">Keep boxes and masks sized between (px):</p>
        </Tooltip>
        <div class="flex items-center gap-2">
            <Input
                type="number"
                min="0"
                placeholder="Min"
                aria-label="Minimum annotation size in pixels"
                data-testid="annotation-size-min"
                class="h-8 text-sm"
                value={$sizeFilter.min ?? ''}
                onchange={commitMin}
                onkeydown={blurOnEnter}
            />
            <span class="text-diffuse-foreground">–</span>
            <Input
                type="number"
                min="0"
                placeholder="Max"
                aria-label="Maximum annotation size in pixels"
                data-testid="annotation-size-max"
                class="h-8 text-sm"
                value={$sizeFilter.max ?? ''}
                onchange={commitMax}
                onkeydown={blurOnEnter}
            />
            {#if isActive}
                <button
                    type="button"
                    aria-label="Clear annotation size filter"
                    title="Clear annotation size filter"
                    data-testid="annotation-size-clear"
                    class="flex items-center"
                    onclick={clear}
                >
                    <X class="size-4 text-muted-foreground hover:text-foreground" />
                </button>
            {/if}
        </div>
    </div>
</Segment>
