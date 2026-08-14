<script lang="ts">
    const {
        filtered,
        total,
        itemType
    }: {
        filtered: number;
        total: number;
        itemType: string;
    } = $props();

    const isNarrowed = $derived(filtered < total);
</script>

{#if total > 0}
    <span
        class="whitespace-nowrap rounded-full bg-muted px-2 py-0.5 text-xs font-normal tabular-nums text-muted-foreground"
        title={`${(isNarrowed ? filtered : total).toLocaleString()} ${itemType} match the current filters`}
        data-testid="filter-count-badge"
    >
        {#if isNarrowed}
            {filtered.toLocaleString()} of {total.toLocaleString()} {itemType}
        {:else}
            {total.toLocaleString()} {itemType}
        {/if}
    </span>
{/if}
