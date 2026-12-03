# WARP3/warp2/models/tests/test_model_customizer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_model_customizer.py
#  Used by   : pytest
#  Uses      : warp2/models/analysis.py, warp2/models/model_customizer.py,
#              warp2/train/training_blocks.py
#  Description:
#    Tests for warp2/models/analysis.py, warp2/models/model_customizer.py,
#    warp2/train/training_blocks.py.
#  User intention:
#    The same as the file it tests: see the header of
#    warp2/models/analysis.py and warp2/models/model_customizer.py.
# ============================================================================
import json
import pytest
from pathlib import Path
from warp2.models.analysis import ModelAnalyzer, ModelFingerprint
from warp2.models.model_customizer import ModelCustomizer
from warp2.train.training_blocks import TrainingBlock

