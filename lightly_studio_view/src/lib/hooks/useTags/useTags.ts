import type { TagView as Tag, TagKind } from '$lib/services/types';
import { derived, get, readonly, writable, type Readable } from 'svelte/store';
import { readTags } from '$lib/api/lightly_studio_local';
import { useGlobalStorage } from '../useGlobalStorage';

interface UseTagsOptions {
    collection_id: string;
    kind?: TagKind[];
}

interface UseTagsReturn {
    tags: Readable<Tag[]>;
    tagsSelected: Readable<Set<string>>;
    tagsExcluded: Readable<Set<string>>;
    clearTagsSelected: () => void;
    clearTagSelected: (tagId: string) => void;
    setTagSelected: (tagId: string, isSelected: boolean) => void;
    loadTags: () => Promise<void>;
    tagSelectionToggle: (tagId: string) => void;
    tagExclusionToggle: (tagId: string) => void;
    isLoading: Readable<boolean>;
    error: Readable<Error | null>;
}

const tagsSelectedByCollection = writable<Record<string, Set<string>>>({});
// Tags filtered by negation ("samples without this tag"); disjoint from the selected set.
const tagsExcludedByCollection = writable<Record<string, Set<string>>>({});

export function useTags(options: UseTagsOptions): UseTagsReturn {
    const { collection_id, kind } = options;
    const { tags: tagsData } = useGlobalStorage();
    const isLoaded = writable(false);
    const error = writable<Error | null>(null);
    const isLoading = writable(false);
    let currentLoadPromise: Promise<void> | null = null;

    const loadTags = async () => {
        if (get(isLoading)) return currentLoadPromise ?? Promise.resolve();
        if (!collection_id) return;

        isLoading.set(true);
        currentLoadPromise = readTags({
            path: {
                collection_id
            }
        })
            .then((response) => {
                if (response.error) {
                    throw new Error(JSON.stringify(response.error));
                }
                if (response.data) {
                    const validTagIds = response.data.map((tag) => tag.tag_id);

                    // Store tags by collection_id to prevent preloading from overwriting other collections' tags
                    tagsData.update((tagsByCollection) => ({
                        ...tagsByCollection,
                        [collection_id]: response.data ?? []
                    }));

                    tagsSelectedByCollection.update((selectedByCollection) => {
                        const selected = selectedByCollection[collection_id] ?? new Set<string>();
                        const prunedSelected = new Set(
                            Array.from(selected).filter((tagId) => validTagIds.includes(tagId))
                        );

                        return {
                            ...selectedByCollection,
                            [collection_id]: prunedSelected
                        };
                    });

                    tagsExcludedByCollection.update((excludedByCollection) => {
                        const excluded = excludedByCollection[collection_id] ?? new Set<string>();
                        const prunedExcluded = new Set(
                            Array.from(excluded).filter((tagId) => validTagIds.includes(tagId))
                        );

                        return {
                            ...excludedByCollection,
                            [collection_id]: prunedExcluded
                        };
                    });
                }
            })
            .catch((err) => {
                error.set(err as Error);
            })
            .finally(() => {
                isLoading.set(false);
                currentLoadPromise = null;
            });

        return currentLoadPromise;
    };

    // Auto-load tags when hook is initialized
    if (!get(isLoaded) && collection_id) {
        void loadTags();
        isLoaded.set(true);
    }

    const tags = derived(tagsData, ($tagsData) => {
        // Get tags for the current collection_id
        const allTags = $tagsData[collection_id] ?? [];
        if (!kind) return allTags;

        const _tags = allTags.filter((tag: Tag) => kind.includes(tag.kind));
        return _tags;
    });

    const tagsSelectedForCollection = derived(
        tagsSelectedByCollection,
        ($tagsSelectedByCollection) => {
            return $tagsSelectedByCollection[collection_id] ?? new Set<string>();
        }
    );

    const tagsExcludedForCollection = derived(
        tagsExcludedByCollection,
        ($tagsExcludedByCollection) => {
            return $tagsExcludedByCollection[collection_id] ?? new Set<string>();
        }
    );

    const tagSelectionToggle = (tag_id: string) => {
        tagsSelectedByCollection.update((selectedByCollection) => {
            const selected = selectedByCollection[collection_id] ?? new Set<string>();
            if (selected.has(tag_id)) {
                selected.delete(tag_id);
            } else {
                selected.add(tag_id);
            }
            return {
                ...selectedByCollection,
                [collection_id]: new Set([...selected])
            };
        });
        removeFromExcluded(tag_id);
    };

    const tagExclusionToggle = (tag_id: string) => {
        tagsExcludedByCollection.update((excludedByCollection) => {
            const excluded = new Set(excludedByCollection[collection_id] ?? []);
            if (excluded.has(tag_id)) {
                excluded.delete(tag_id);
            } else {
                excluded.add(tag_id);
            }
            return {
                ...excludedByCollection,
                [collection_id]: excluded
            };
        });
        // A tag cannot be required and excluded at the same time.
        tagsSelectedByCollection.update((selectedByCollection) => {
            const selected = new Set(selectedByCollection[collection_id] ?? []);
            selected.delete(tag_id);
            return {
                ...selectedByCollection,
                [collection_id]: selected
            };
        });
    };

    const removeFromExcluded = (tagId: string) => {
        tagsExcludedByCollection.update((excludedByCollection) => {
            const excluded = new Set(excludedByCollection[collection_id] ?? []);
            excluded.delete(tagId);
            return {
                ...excludedByCollection,
                [collection_id]: excluded
            };
        });
    };

    const clearTagsSelected = () => {
        tagsSelectedByCollection.update((selectedByCollection) => {
            return {
                ...selectedByCollection,
                [collection_id]: new Set()
            };
        });
        tagsExcludedByCollection.update((excludedByCollection) => {
            return {
                ...excludedByCollection,
                [collection_id]: new Set()
            };
        });
    };

    const clearTagSelected = (tagId: string) => {
        tagsSelectedByCollection.update((selectedByCollection) => {
            const selected = new Set(selectedByCollection[collection_id] ?? []);
            selected.delete(tagId);

            return {
                ...selectedByCollection,
                [collection_id]: selected
            };
        });
        removeFromExcluded(tagId);
    };

    const setTagSelected = (tagId: string, isSelected: boolean) => {
        tagsSelectedByCollection.update((selectedByCollection) => {
            const selected = new Set(selectedByCollection[collection_id] ?? []);
            if (isSelected) {
                selected.add(tagId);
            } else {
                selected.delete(tagId);
            }
            return {
                ...selectedByCollection,
                [collection_id]: selected
            };
        });
        if (isSelected) {
            removeFromExcluded(tagId);
        }
    };

    return {
        tags: readonly(tags),
        loadTags,
        tagsSelected: readonly(tagsSelectedForCollection),
        tagsExcluded: readonly(tagsExcludedForCollection),
        tagSelectionToggle,
        tagExclusionToggle,
        setTagSelected,
        clearTagsSelected,
        clearTagSelected,
        isLoading: readonly(isLoading),
        error
    };
}
