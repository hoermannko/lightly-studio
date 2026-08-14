import { describe, it, expect } from 'vitest';
import type { AnnotationView } from '$lib/api/lightly_studio_local';
import { findTopmostAnnotationIdAtPoint, getAnnotationIdsInRect } from './utils';

const makeDetection = (
    id: string,
    bbox: { x: number; y: number; width: number; height: number }
): AnnotationView =>
    ({
        sample_id: id,
        parent_sample_id: 'sample-1',
        collection_id: 'collection-1',
        annotation_collection_id: 'annotation-collection-1',
        annotation_type: 'object_detection',
        annotation_label: { annotation_label_name: 'car' },
        object_detection_details: bbox,
        created_at: new Date()
    }) as AnnotationView;

const makeSegmentation = (
    id: string,
    bbox: { x: number; y: number; width: number; height: number }
): AnnotationView =>
    ({
        sample_id: id,
        parent_sample_id: 'sample-1',
        collection_id: 'collection-1',
        annotation_collection_id: 'annotation-collection-1',
        annotation_type: 'segmentation_mask',
        annotation_label: { annotation_label_name: 'person' },
        segmentation_details: { ...bbox, segmentation_mask: [0] },
        created_at: new Date()
    }) as AnnotationView;

const makeClassification = (id: string): AnnotationView =>
    ({
        sample_id: id,
        parent_sample_id: 'sample-1',
        collection_id: 'collection-1',
        annotation_collection_id: 'annotation-collection-1',
        annotation_type: 'classification',
        annotation_label: { annotation_label_name: 'outdoor' },
        created_at: new Date()
    }) as AnnotationView;

describe('getAnnotationIdsInRect', () => {
    const annotations = [
        makeDetection('det-inside', { x: 10, y: 10, width: 20, height: 20 }),
        makeDetection('det-overlap', { x: 90, y: 90, width: 40, height: 40 }),
        makeDetection('det-outside', { x: 300, y: 300, width: 10, height: 10 }),
        makeSegmentation('seg-inside', { x: 50, y: 50, width: 10, height: 10 })
    ];
    const rect = { x: 0, y: 0, width: 100, height: 100 };

    it('selects intersecting detections and segmentations', () => {
        expect(getAnnotationIdsInRect(annotations, rect)).toEqual([
            'det-inside',
            'det-overlap',
            'seg-inside'
        ]);
    });

    it('ignores annotations that only touch the rect edge', () => {
        const touching = [makeDetection('det-touching', { x: 100, y: 0, width: 10, height: 10 })];
        expect(getAnnotationIdsInRect(touching, rect)).toEqual([]);
    });

    it('excludes hidden and locked annotations', () => {
        expect(
            getAnnotationIdsInRect(annotations, rect, {
                hiddenIds: new Set(['det-inside']),
                lockedIds: new Set(['seg-inside'])
            })
        ).toEqual(['det-overlap']);
    });

    it('excludes classification annotations', () => {
        expect(getAnnotationIdsInRect([makeClassification('cls-1')], rect)).toEqual([]);
    });
});

describe('findTopmostAnnotationIdAtPoint', () => {
    const big = makeDetection('big', { x: 0, y: 0, width: 100, height: 100 });
    const small = makeDetection('small', { x: 40, y: 40, width: 10, height: 10 });

    it('returns the smallest annotation containing the point', () => {
        expect(findTopmostAnnotationIdAtPoint([big, small], { x: 45, y: 45 })).toBe('small');
    });

    it('falls back to the bigger annotation outside the small one', () => {
        expect(findTopmostAnnotationIdAtPoint([big, small], { x: 5, y: 5 })).toBe('big');
    });

    it('returns null when nothing is hit', () => {
        expect(findTopmostAnnotationIdAtPoint([big, small], { x: 200, y: 200 })).toBeNull();
    });

    it('skips hidden annotations', () => {
        expect(
            findTopmostAnnotationIdAtPoint(
                [big, small],
                { x: 45, y: 45 },
                { hiddenIds: new Set(['small']) }
            )
        ).toBe('big');
    });
});
