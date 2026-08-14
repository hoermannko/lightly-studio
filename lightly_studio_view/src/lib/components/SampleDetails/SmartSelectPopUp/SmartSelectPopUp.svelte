<script lang="ts">
    import { useSmartSelectContext } from '$lib/contexts/SmartSelect.svelte';
    import { LoaderCircle, Undo2 } from '@lucide/svelte';

    const smartSelect = useSmartSelectContext();

    const positiveCount = $derived(smartSelect.points.filter((point) => point.positive).length);
    const negativeCount = $derived(smartSelect.points.length - positiveCount);
</script>

<div class="absolute bottom-11 w-full">
    <div
        data-testid="smart-select-popup"
        class="
      pointer-events-auto
      flex
      w-full
      select-none
      flex-col
      gap-2
      rounded-lg
      bg-muted
      p-2
      shadow-md
    "
    >
        <div class="flex items-center justify-between">
            <h3 class="text-sm font-semibold text-foreground">Smart Segment (SAM)</h3>
            {#if smartSelect.isSegmenting}
                <LoaderCircle
                    class="size-4 animate-spin text-muted-foreground"
                    data-testid="smart-select-loading"
                />
            {/if}
        </div>

        <div class="text-xs text-muted-foreground">
            <p>Click: include region</p>
            <p>Shift+Click: exclude region</p>
        </div>

        {#if smartSelect.points.length > 0}
            <div class="text-xs text-muted-foreground" data-testid="smart-select-status">
                {positiveCount} include / {negativeCount} exclude point{smartSelect.points
                    .length === 1
                    ? ''
                    : 's'}
                {#if smartSelect.score !== null}
                    · quality {(smartSelect.score * 100).toFixed(0)}%
                {/if}
            </div>
        {/if}

        <div class="flex items-center gap-1.5">
            <button
                type="button"
                aria-label="Undo last point"
                title="Undo last point"
                data-testid="smart-select-undo"
                class="flex items-center justify-center rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-black/20 hover:text-foreground disabled:pointer-events-none disabled:opacity-50"
                disabled={smartSelect.points.length === 0 || smartSelect.isSegmenting}
                onclick={() => smartSelect.actions?.undoPoint()}
            >
                <Undo2 class="size-4" />
            </button>
            <button
                type="button"
                data-testid="smart-select-clear"
                class="flex-1 rounded-md border border-border px-2 py-1.5 text-sm text-muted-foreground transition-colors hover:bg-black/20 hover:text-foreground disabled:pointer-events-none disabled:opacity-50"
                disabled={smartSelect.points.length === 0}
                onclick={() => smartSelect.actions?.clear()}
            >
                Clear
            </button>
            <button
                type="button"
                data-testid="smart-select-accept"
                class="flex-1 rounded-md bg-primary px-2 py-1.5 text-sm text-primary-foreground transition-colors hover:bg-primary/90 disabled:pointer-events-none disabled:opacity-50"
                disabled={!smartSelect.hasMask || smartSelect.isSegmenting}
                onclick={() => smartSelect.actions?.accept()}
            >
                Accept
            </button>
        </div>
    </div>
</div>
