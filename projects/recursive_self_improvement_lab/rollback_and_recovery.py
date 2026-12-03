# WARP3/projects/recursive_self_improvement_lab/rollback_and_recovery.py
#
# ============================================================================
#  Pathway   : WARP3/projects/recursive_self_improvement_lab/rollback_and_recovery.py
#  Used by   : nothing yet — it is new.
#  Uses      : projects.recursive_self_improvement_lab.snapshot, projects.recursive_self_improvement_lab.receipt, projects.recursive_self_improvement_lab.recovery.
#  Description:
#    snapshot candidates, preserve receipts, restore the last known good
#    state, and recover failed experiments
#  User intention:
#    snapshot candidates, preserve receipts, restore the last known good
#    state, and recover failed experiments (from stated)
# ============================================================================
from projects.recursive_self_improvement_lab.snapshot import take_snapshot
from projects.recursive_self_improvement_lab.receipt import record_receipt
from projects.recursive_self_improvement_lab.recovery import restore_last_known_good, recover_failed_experiment

class RollbackAndRecovery:
    """
    Manage rollback and recovery operations for the recursive self-improvement lab.
    """
    
    def __init__(self, lab):
        """
        Initialize the rollback and recovery manager.
        
        Intention: Set up the manager with a reference to the lab.
        """
        self.lab = lab
        
    def snapshot_candidates(self):
            """
            Identify potential snapshot candidates in the lab.

            Intention: Find artifacts that could be saved as snapshots.
            """
            snapshot_candidates = []

            for artifact in self.lab.artifacts:
                if artifact.is_stable and artifact.is_significant:
                    snapshot_candidates.append(artifact)

            return snapshot_candidates
    
    def preserve_receipts(self):
            """
            Record receipts for important lab operations.

            Intention: Log key steps so they can be undone if needed.
            """
            # Record receipts for snapshot operations
            for snapshot in self.lab.snapshots:
                receipt = record_receipt(f"Snapshotting {snapshot}")
                self.lab.receipts.append(receipt)

            # Record receipts for any other important lab operations
            for operation in self.lab.important_operations:
                receipt = record_receipt(f"Performing {operation}")
                self.lab.receipts.append(receipt)

            # Record receipts for recovery operations
            for recovery in self.lab.recoveries:
                receipt = record_receipt(f"Restoring from {recovery}")
                self.lab.receipts.append(receipt)
    
    def restore_last_known_good(self):
            """
            Restore the lab to its last known good state.

            Intention: Revert to the most recent stable configuration.
            """
            # Retrieve the last known good snapshot and receipt from storage
            last_good_snapshot = self.lab.snapshot_storage.get_last_good_snapshot()
            last_good_receipt = self.lab.receipt_storage.get_last_good_receipt()

            # Validate the snapshot and receipt are compatible
            if last_good_snapshot and last_good_receipt and last_good_snapshot.is_compatible_with(last_good_receipt):
                # Apply the snapshot to restore the lab state
                self.lab.apply_snapshot(last_good_snapshot)

                # Execute the receipt to restore the lab configuration
                self.lab.execute_receipt(last_good_receipt)

                print(f"Restored lab to last known good state using snapshot {last_good_snapshot.id} and receipt {last_good_receipt.id}")
            else:
                print("Failed to find compatible last known good snapshot and receipt")
    
    def recover_failed_experiments(self):
            """
            Attempt to recover from failed experiments.

            Intention: Try to salvage experiments that ended badly.
            """
            failed_experiments = self.lab.get_failed_experiments()

            for experiment in failed_experiments:
                try:
                    experiment_state = experiment.get_state_before_failure()
                    experiment.restore_state(experiment_state)
                    print(f"Recovered experiment '{experiment.name}' to its previous state.")
                except Exception as e:
                    print(f"Failed to recover experiment '{experiment.name}'. Error: {str(e)}")

            print(f"Recovery operations completed for {len(failed_experiments)} failed experiments.")