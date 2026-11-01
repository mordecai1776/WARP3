# WARP2/projects/recursive_self_improvement_lab/isolated_experiment_sandbox.py
#
# ============================================================================
#  Pathway   : WARP2/projects/recursive_self_improvement_lab/isolated_experiment_sandbox.py
#  Used by   : nothing yet — it is new.
#  Uses      : os, sys, logging, projects.recursive_self_improvement_lab.warp_copy.
#  Description:
#    run candidate improvements against a disposable or versioned Warp copy
#    without mutating the live system
#  User intention:
#    run candidate improvements against a disposable or versioned Warp copy
#    without mutating the live system (from stated)
# ============================================================================
import os
import sys
import logging
from projects.recursive_self_improvement_lab.warp_copy import WarpCopy

class IsolatedExperimentSandbox:
    """
    Intention: Run candidate improvements against a disposable or versioned Warp copy without mutating the live system.
    """
    
    def __init__(self, warp_copy):
        """
        Intention: Initialize the sandbox with the Warp copy to experiment on.
        """
        self.warp_copy = warp_copy
        
    def apply_improvement(self, improvement):
            """
            Intention: Apply the given improvement to the sandbox's Warp copy.
            """
            try:
                # Get the current state of the Warp copy
                current_state = self.warp_copy.get_state()

                # Apply the improvement to the current state
                improved_state = improvement.apply(current_state)

                # Set the improved state as the new state of the Warp copy
                self.warp_copy.set_state(improved_state)

                # Verify that the improvement was applied successfully
                self.warp_copy.verify_intact()

                return True
            except Exception as e:
                logging.error(f"Failed to apply improvement: {str(e)}")
                return False
        
    def verify_intact(self):
            """
            Intention: Verify that the live system remains unchanged after applying improvements.
            """
            original_hash = self.warp_copy.get_hash()

            self.warp_copy.apply_improvements()

            improved_hash = self.warp_copy.get_hash()

            if original_hash == improved_hash:
                logging.info("The live system remains intact after applying the improvements.")
                return True
            else:
                logging.error("The live system was modified by the improvements. Something went wrong.")
                return False
        
    def restore_original(self):
            """
            Intention: Restore the original state of the sandbox's Warp copy.
            """
            self.warp_copy.restore_to_snapshot()