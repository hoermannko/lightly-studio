<script lang="ts">
    import { Logo } from '$lib/components';
    import { SampleType, type CollectionOverviewView } from '$lib/api/lightly_studio_local';
    import { formatDate } from '$lib/utils';
    import {
        Image as ImageIcon,
        Video as VideoIcon,
        Layers as LayersIcon,
        Database as DatabaseIcon,
        ChevronRight as ChevronRightIcon
    } from '@lucide/svelte';
    import type { PageData } from './$types';

    let { data }: { data: PageData } = $props();

    const sampleTypeIcons: Partial<Record<SampleType, typeof ImageIcon>> = {
        [SampleType.IMAGE]: ImageIcon,
        [SampleType.VIDEO]: VideoIcon,
        [SampleType.GROUP]: LayersIcon
    };

    const datasetUrl = (dataset: CollectionOverviewView) =>
        `/datasets/${dataset.collection_id}/${dataset.sample_type.toLowerCase()}/${dataset.collection_id}`;
</script>

<div class="h-full w-full overflow-y-auto bg-background">
    <div class="mx-auto flex w-full max-w-3xl flex-col px-6 py-16">
        <div class="mb-10 flex flex-col items-center gap-3">
            <Logo />
            <h1 class="mt-2 text-2xl font-semibold text-foreground">Select a dataset</h1>
            <p class="text-sm text-muted-foreground">
                Choose which dataset you want to work with.
            </p>
        </div>

        {#if data.datasets.length === 0}
            <div
                class="flex flex-col items-center gap-2 rounded-lg border border-dashed border-border-hard p-12 text-center"
                data-testid="dataset-picker-empty"
            >
                <DatabaseIcon class="size-8 text-muted-foreground" />
                <p class="font-medium text-foreground">No datasets found</p>
                <p class="text-sm text-muted-foreground">
                    Load a dataset with the LightlyStudio Python API, then refresh this page.
                </p>
            </div>
        {:else}
            <ul class="flex flex-col gap-3" data-testid="dataset-picker-list">
                {#each data.datasets as dataset (dataset.collection_id)}
                    {@const TypeIcon = sampleTypeIcons[dataset.sample_type] ?? DatabaseIcon}
                    <li>
                        <a
                            href={datasetUrl(dataset)}
                            class="group flex items-center gap-4 rounded-lg border border-border-hard bg-card p-4 transition-colors hover:border-primary"
                            data-testid="dataset-picker-item"
                        >
                            <div
                                class="flex size-10 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground"
                            >
                                <TypeIcon class="size-5" />
                            </div>
                            <div class="flex min-w-0 flex-1 flex-col">
                                <span class="truncate font-medium text-foreground">
                                    {dataset.name}
                                </span>
                                <span class="text-sm text-muted-foreground">
                                    {dataset.total_sample_count.toLocaleString()}
                                    {dataset.sample_type.replace('_', ' ')}
                                    {dataset.total_sample_count === 1 ? 'sample' : 'samples'}
                                    · created {formatDate(new Date(dataset.created_at))}
                                </span>
                            </div>
                            <ChevronRightIcon
                                class="size-5 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5"
                            />
                        </a>
                    </li>
                {/each}
            </ul>
        {/if}
    </div>
</div>
