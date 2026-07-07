import { removeOverlapFromOtherSegmentationAnnotations } from './removeOverlapFromOtherSegmentationAnnotations';
import { stripLockedPixels } from './stripLockedPixels';
import type { ApplyMaskConstraintsParams, OverriddenSegmentationAnnotations } from './types';

/**
 * When enabled, edited masks may overlap other segmentation masks: the overlap
 * cleanup that subtracts the drawn mask from every other (unlocked) mask is
 * skipped. Nested instances (e.g. a "head" mask inside a "person" mask) need
 * this — with the default pixel-exclusive behavior, editing either mask
 * destroys the other one in the overlapping region.
 *
 * ENABLED BY DEFAULT in this fork; disable via Settings → Annotation Settings →
 * "Allow Overlapping Segmentation Masks" to restore the stock pixel-exclusive
 * carving. The preference is stored per browser in localStorage (not in the
 * backend settings table) and is read on every brush stroke, so changes apply
 * immediately. Lock constraints still apply either way.
 */
export const ALLOW_OVERLAPPING_MASKS_STORAGE_KEY = 'lightlyAllowOverlappingMasks';

export const getAllowOverlappingMasks = (): boolean => {
    try {
        // Default ON: only an explicit 'false' (set via the settings switch)
        // re-enables the stock overlap carving.
        return (
            globalThis.localStorage?.getItem(ALLOW_OVERLAPPING_MASKS_STORAGE_KEY) !== 'false'
        );
    } catch {
        return true;
    }
};

export const setAllowOverlappingMasks = (value: boolean): void => {
    try {
        if (value) {
            globalThis.localStorage?.removeItem(ALLOW_OVERLAPPING_MASKS_STORAGE_KEY);
        } else {
            globalThis.localStorage?.setItem(ALLOW_OVERLAPPING_MASKS_STORAGE_KEY, 'false');
        }
    } catch {
        // localStorage unavailable (e.g. SSR) — the setting stays at its default.
    }
};

/**
 * Applies lock constraints and overlap cleanup to a working segmentation mask.
 */
export const applySegmentationMaskConstraints = async ({
    workingMask,
    ...rest
}: ApplyMaskConstraintsParams): Promise<OverriddenSegmentationAnnotations> => {
    // Preserve the drawn mask for overlap removal; locked stripping mutates workingMask.
    const maskForOverlap = workingMask.slice();

    stripLockedPixels({
        mask: workingMask,
        lockedAnnotationIds: rest.lockedAnnotationIds,
        annotations: rest.annotations,
        sample: rest.sample
    });

    if (getAllowOverlappingMasks()) {
        return [];
    }

    return removeOverlapFromOtherSegmentationAnnotations({
        newMask: maskForOverlap,
        ...rest
    });
};
