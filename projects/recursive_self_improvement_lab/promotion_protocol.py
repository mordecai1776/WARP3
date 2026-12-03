# WARP3/projects/recursive_self_improvement_lab/promotion_protocol.py
#
# ============================================================================
#  Pathway   : WARP3/projects/recursive_self_improvement_lab/promotion_protocol.py
#  Used by   : nothing yet — it is new.
#  Uses      : recursive_self_improvement_lab.
#  Description:
#    define the evidence threshold and review process required before a
#    candidate enters WARP3
#  User intention:
#    define the evidence threshold and review process required before a
#    candidate enters WARP3 (from stated)
# ============================================================================
from recursive_self_improvement_lab import evidence, review

class PromotionProtocol:
    """
    Intention: Define the evidence threshold and review process required before a candidate enters WARP3
    """
    
    def __init__(self, candidate):
        """
        Intention: Create a new PromotionProtocol instance for the given candidate
        """
        self.candidate = candidate
    
    def meets_evidence_threshold(self):
            """
            Intention: Check if the candidate meets the minimum evidence threshold to be considered for WARP3 entry
            """
            evidence_list = self.candidate.get_evidence()
            threshold = evidence.get_minimum_threshold()

            for evidence_item in evidence_list:
                if evidence_item.meets_threshold(threshold):
                    return True

            return False
    
    def pass_review(self):
            """
            Intention: Conduct the review process to determine if the candidate should be allowed to enter WARP3
            """
            if self.meets_evidence_threshold():
                # Perform a thorough review of the candidate's evidence
                review.commit(self.candidate.evidence)

                # Check if the review results meet the WARP3 entry criteria
                if review.passed():
                    # Promote the candidate to WARP3
                    self.promote_to_warp2()
                    return True
                else:
                    # Provide feedback to the candidate on areas needing improvement
                    review.provide_feedback(self.candidate.evidence)
                    return False
            else:
                # Inform the candidate that they do not yet meet the evidence threshold
                evidence.notify_threshold(self.candidate)
                return False
    
    def promote_to_warp2(self):
            """
            Intention: If the candidate meets the threshold and passes review, promote them to WARP3
            """
            if self.meets_evidence_threshold() and self.pass_review():
                self.candidate.promote_to_warp2()
                print(f"Congratulations {self.candidate.name}, you have been promoted to WARP3!")