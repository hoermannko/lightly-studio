// src/routes/page.test.ts
import { load } from './+page';
import Page from './+page.svelte';
import { render, screen } from '@testing-library/svelte';
import { vi } from 'vitest';
import * as sdkModule from '$lib/api/lightly_studio_local/sdk.gen';
import { SampleType, type CollectionOverviewView } from '$lib/api/lightly_studio_local';

afterEach(() => {
    vi.clearAllMocks();
});

const makeDataset = (overrides: Partial<CollectionOverviewView>): CollectionOverviewView => ({
    collection_id: 'id',
    name: 'Dataset',
    sample_type: SampleType.IMAGE,
    created_at: new Date('2023-01-01'),
    total_sample_count: 0,
    ...overrides
});

describe('load function', () => {
    it('returns root datasets sorted newest first', async () => {
        const spyReadOverview = vi
            .spyOn(sdkModule, 'readCollectionsOverview')
            .mockResolvedValue({
                data: [
                    makeDataset({
                        collection_id: '1',
                        name: 'Old Dataset',
                        created_at: new Date('2023-01-01'),
                        total_sample_count: 10
                    }),
                    makeDataset({
                        collection_id: '2',
                        name: 'Recent Dataset',
                        created_at: new Date('2023-02-01'),
                        total_sample_count: 20
                    })
                ],
                request: undefined,
                response: undefined
            });

        const result = await load();

        expect(spyReadOverview).toHaveBeenCalled();
        expect(result.datasets.map((dataset) => dataset.collection_id)).toEqual(['2', '1']);
    });

    it('returns an empty list when data is undefined', async () => {
        vi.spyOn(sdkModule, 'readCollectionsOverview').mockResolvedValue({
            data: undefined,
            request: undefined,
            response: undefined
        });

        const result = await load();

        expect(result.datasets).toEqual([]);
    });

    it('propagates errors when readCollectionsOverview fails', async () => {
        const error = new Error('Not Found');
        vi.spyOn(sdkModule, 'readCollectionsOverview').mockRejectedValue(error);

        await expect(load()).rejects.toThrow(error);
    });
});

describe('dataset picker page', () => {
    it('renders one link per dataset pointing at its collection route', () => {
        render(Page, {
            props: {
                data: {
                    datasets: [
                        makeDataset({
                            collection_id: 'abc',
                            name: 'My Images',
                            sample_type: SampleType.IMAGE,
                            total_sample_count: 1234
                        }),
                        makeDataset({
                            collection_id: 'def',
                            name: 'My Videos',
                            sample_type: SampleType.VIDEO,
                            total_sample_count: 1
                        })
                    ]
                }
            }
        });

        const items = screen.getAllByTestId('dataset-picker-item');
        expect(items).toHaveLength(2);
        expect(items[0]).toHaveAttribute('href', '/datasets/abc/image/abc');
        expect(items[0]).toHaveTextContent('My Images');
        expect(items[0]).toHaveTextContent(`${(1234).toLocaleString()} image samples`);
        expect(items[1]).toHaveAttribute('href', '/datasets/def/video/def');
        expect(items[1]).toHaveTextContent('1 video sample');
    });

    it('renders an empty state when there are no datasets', () => {
        render(Page, { props: { data: { datasets: [] } } });

        expect(screen.getByTestId('dataset-picker-empty')).toBeInTheDocument();
        expect(screen.queryByTestId('dataset-picker-list')).not.toBeInTheDocument();
    });
});
