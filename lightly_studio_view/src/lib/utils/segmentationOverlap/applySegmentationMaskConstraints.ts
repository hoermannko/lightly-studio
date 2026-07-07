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
 * Toggle from the browser console and reload:
 *     localStorage.setItem('lightlyAllowOverlappingMasks', 'true')
 * Remove the key (or set it to anything else) to restore stock behavior.
 * Lock constraints still apply: locked masks keep clipping the drawn mask.
 */
const allowOverlappingMasks = (): boolean => {
    try {
        return globalThis.localStorage?.getItem('lightlyAllowOverlappingMasks') === 'true';
    } catch {
        return false;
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

    if (allowOverlappingMasks()) {
        return [];
    }

    return removeOverlapFromOtherSegmentationAnnotations({
        newMask: maskForOverlap,
        ...rest
    });
};
