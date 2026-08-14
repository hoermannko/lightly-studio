import { getContext, setContext } from 'svelte';

export type SmartSelectPoint = {
    x: number;
    y: number;
    positive: boolean;
};

export type SmartSelectActions = {
    undoPoint: () => void;
    clear: () => void;
    accept: () => Promise<void>;
};

/** Shared state of the SAM point-prompt tool.
 *
 * The overlay (SampleSmartSelectRect) owns the logic and writes state here;
 * the pop-up panel reads it and triggers the registered actions. They live in
 * different snippets of the image container, hence the context.
 */
export type SmartSelectContext = {
    points: SmartSelectPoint[];
    isSegmenting: boolean;
    hasMask: boolean;
    score: number | null;
    actions: SmartSelectActions | null;
};

const CONTEXT_KEY = 'smart-select';

export function createSmartSelectContext(): SmartSelectContext {
    const context: SmartSelectContext = $state({
        points: [],
        isSegmenting: false,
        hasMask: false,
        score: null,
        actions: null
    });
    setContext(CONTEXT_KEY, context);
    return context;
}

export function useSmartSelectContext(): SmartSelectContext {
    const context = getContext<SmartSelectContext>(CONTEXT_KEY);
    if (!context) {
        throw new Error('SmartSelectContext not found');
    }
    return context;
}
