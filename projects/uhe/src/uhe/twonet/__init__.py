# Path: APEX/UHE/src/uhe/twonet/__init__.py
# Used by: twonet trainer, GUI, CLI
# Uses:    model.py, trainer.py
# Description: new holo/tori test format — two-network writer/reader decoder
#   (replaces the PopUpGraph global-vector decoder) + a clean comparison trainer.
from uhe.twonet.model import (
    WriterReaderDecoder, WRModel, build_holo_wr, build_tori_wr,
)
from uhe.twonet.trainer import train, run_epoch, reconstruction_loss
__all__ = ["WriterReaderDecoder", "WRModel", "build_holo_wr", "build_tori_wr",
           "train", "run_epoch", "reconstruction_loss"]
