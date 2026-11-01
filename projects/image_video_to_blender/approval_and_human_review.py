from projects.image_video_to_blender.artifact_contracts import ArtifactContract

class ApprovalAndHumanReview:
    def __init__(self, artifact_contract: ArtifactContract):
        self.artifact_contract = artifact_contract

    def pause_for_review(self, quality: float, confidence: float) -> bool:
        return self.artifact_contract.quality_threshold(quality) or self.artifact_contract.confidence_threshold(confidence)

    def record_approval(self, reviewer: str) -> None:
        self.artifact_contract.approve(reviewer)

    def record_rejection(self, reviewer: str, corrections: str) -> None:
        self.artifact_contract.reject(reviewer, corrections)

    def record_confidence(self, reviewer: str, new_confidence: float) -> None:
        self.artifact_contract.update_confidence(reviewer, new_confidence)
