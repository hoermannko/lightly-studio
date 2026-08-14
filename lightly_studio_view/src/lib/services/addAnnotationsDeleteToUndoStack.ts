import type {
    AnnotationCreateInput,
    AnnotationLabelTable,
    AnnotationView,
    CreateAnnotationResponse
} from '$lib/api/lightly_studio_local';
import type { ReversibleAction } from '$lib/hooks/useReversibleActions';
import { ANNOTATION_DELETE_GROUP_ID } from './addAnnotationDeleteToUndoStack';

// Batch variant of addAnnotationDeleteToUndoStack: one undo entry restores all
// annotations deleted together via the multi-select tool.
export const addAnnotationsDeleteToUndoStack = ({
    annotations,
    labels,
    addReversibleAction,
    createAnnotation,
    refetch
}: {
    annotations: AnnotationView[];
    labels: AnnotationLabelTable[];
    addReversibleAction: (action: ReversibleAction) => void;
    createAnnotation: (input: AnnotationCreateInput) => Promise<CreateAnnotationResponse>;
    refetch: () => void;
}) => {
    const annotationInputs: AnnotationCreateInput[] = [];

    for (const annotation of annotations) {
        const labelName = annotation.annotation_label.annotation_label_name;
        const label = labels.find((l) => l.annotation_label_name === labelName);
        if (!label?.annotation_label_id) continue;

        annotationInputs.push({
            parent_sample_id: annotation.parent_sample_id,
            annotation_type: annotation.annotation_type,
            annotation_label_id: label.annotation_label_id,
            x: annotation.object_detection_details?.x ?? annotation.segmentation_details?.x,
            y: annotation.object_detection_details?.y ?? annotation.segmentation_details?.y,
            width:
                annotation.object_detection_details?.width ??
                annotation.segmentation_details?.width,
            height:
                annotation.object_detection_details?.height ??
                annotation.segmentation_details?.height,
            segmentation_mask: annotation.segmentation_details?.segmentation_mask
        });
    }

    if (annotationInputs.length === 0) return;

    const execute = async () => {
        for (const input of annotationInputs) {
            await createAnnotation(input);
        }
        refetch();
    };

    addReversibleAction({
        id: `annotations-delete-${Date.now()}`,
        description: `Undo delete of ${annotationInputs.length} annotation${
            annotationInputs.length === 1 ? '' : 's'
        }`,
        execute,
        timestamp: new Date(),
        groupId: ANNOTATION_DELETE_GROUP_ID
    });
};
