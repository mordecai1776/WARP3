# WARP3/projects/behemoth_eye/eye/tests/test_taxonomy.py
"""Tests for ConceptTaxonomy, AbilityBalancer, competence gating, and dedicated network verification."""
import pytest
from pathlib import Path
from unittest.mock import MagicMock

from projects.behemoth_eye.eye.taxonomy import ConceptTaxonomy, AbilityBalancer
from projects.centering_image.readers import is_competent, fully_recognised


class TestConceptTaxonomy:
    def test_subtypes_of_canonical(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        subtypes = tax.subtypes_of("cat")
        assert "tabby cat" in subtypes
        assert "siamese cat" in subtypes
        assert "kitten" in subtypes
        assert len(subtypes) >= 4

    def test_subtypes_discovery_from_candidates(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        candidates = ["ragdoll cat", "sleeping kitten", "unrelated object"]
        subtypes = tax.subtypes_of("cat", candidates=candidates)
        assert "ragdoll cat" in subtypes
        assert "sleeping kitten" in subtypes
        assert "unrelated object" not in subtypes

    def test_parts_of_canonical(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        parts = tax.parts_of("cat")
        assert "cat ears" in parts
        assert "cat eyes" in parts
        assert "cat whiskers" in parts
        assert "cat tail" in parts

    def test_parts_discovery_from_candidates(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        parts = tax.parts_of("cat", candidates=["claws", "muzzle"])
        assert "cat claws" in parts
        assert "cat muzzle" in parts

    def test_part_subtypes(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        ear_subtypes = tax.part_subtypes_of("cat", "ears")
        assert "pointed ears" in ear_subtypes
        assert "folded ears" in ear_subtypes

        eye_subtypes = tax.part_subtypes_of("cat", "cat eyes")
        assert "green eyes" in eye_subtypes

    def test_all_part_subtypes_of(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        all_var = tax.all_part_subtypes_of("cat")
        assert "cat pointed ears" in all_var
        assert "cat green eyes" in all_var
        assert "cat striped tail" in all_var

    def test_connected_concepts(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        conns = tax.connected_concepts("cat")
        assert "feline" in conns
        assert "mammal" in conns
        assert "pet" in conns
        assert "predator" in conns

        # Test adding extra connections
        extra = tax.connected_concepts("cat", extra_tags=["feline agility", "warm blooded"])
        assert "feline agility" in extra
        assert "warm blooded" in extra

    def test_register_taxonomy_with_eye(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        mock_eye = MagicMock()
        mock_eye.concepts.pairs = {}

        mock_warp = MagicMock()
        mock_warp.parts = {}

        registered = tax.register_taxonomy(mock_eye, "cat", warp=mock_warp)
        assert len(registered["subtypes"]) > 0
        assert len(registered["parts"]) > 0
        assert len(registered["part_subtypes"]) > 0
        assert len(registered["connected"]) > 0

        # Verify eye.define was called for each network
        assert mock_eye.define.called
        assert mock_eye.concepts.measured.called

        # Verify registration in warp.parts["pictures"]["classes"]
        assert "pictures" in mock_warp.parts
        pic_classes = mock_warp.parts["pictures"]["classes"]
        for st in registered["subtypes"]:
            assert st in pic_classes
        for pt in registered["parts"]:
            assert pt in pic_classes

        # Verify dedicated warp.part tasks were created
        assert mock_warp.part.called

    def test_all_subtypes_and_parts_become_own_networks(self, tmp_path: Path):
        from projects.behemoth_eye.eye import Eye
        eye = Eye()
        tax = ConceptTaxonomy(state_dir=tmp_path)
        tax.register_taxonomy(eye, "cat")

        networks = tax.get_networks_for(eye, "cat")

        # 1. Subtypes are their own ConceptPair networks
        assert len(networks["subtypes"]) > 0
        for name, net in networks["subtypes"].items():
            assert net is not None
            assert hasattr(net, "pair")  # ConceptPair owns a PopPair
            assert net.pair is not None
            assert net.name == name

        # 2. Structural parts are their own ConceptPair networks
        assert len(networks["parts"]) > 0
        for name, net in networks["parts"].items():
            assert net is not None
            assert hasattr(net, "pair")
            assert net.pair is not None
            assert net.name == name

        # 3. Part varieties are their own ConceptPair networks
        assert len(networks["part_subtypes"]) > 0
        for name, net in networks["part_subtypes"].items():
            assert net is not None
            assert hasattr(net, "pair")
            assert net.pair is not None

        # 4. Pose concepts are their own ConceptPair networks
        assert len(networks["poses"]) > 0
        for name, net in networks["poses"].items():
            assert net is not None
            assert hasattr(net, "pair")
            assert net.pair is not None

        # 5. Quality concepts are their own ConceptPair networks
        assert len(networks["qualities"]) > 0
        for name, net in networks["qualities"].items():
            assert net is not None
            assert hasattr(net, "pair")
            assert net.pair is not None

        # Verify they are separate network objects (not sharing the same PopPair instance)
        net_pairs = [net.pair for cat_dict in networks.values() for net in cat_dict.values()]
        assert len(net_pairs) == len(set(id(p) for p in net_pairs))

    def test_poses_and_qualities(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        poses = tax.poses_of("cat")
        assert "cat sitting pose" in poses
        assert "cat standing pose" in poses
        assert "cat profile view" in poses

        qualities = tax.qualities_of("cat")
        assert "cat sharp image" in qualities
        assert "cat blurry image" in qualities
        assert "cat fine details" in qualities

    def test_taxonomy_persistence(self, tmp_path: Path):
        tax1 = ConceptTaxonomy(state_dir=tmp_path)
        tax1.subtypes_of("cat", candidates=["bengal cat"])
        tax1.parts_of("cat", candidates=["fangs"])
        tax1.save()

        tax2 = ConceptTaxonomy(state_dir=tmp_path)
        assert "bengal cat" in tax2.subtypes_of("cat")
        assert "cat fangs" in tax2.parts_of("cat")

    def test_search_subtypes_and_parts(self, tmp_path: Path):
        tax = ConceptTaxonomy(state_dir=tmp_path)
        # Create mock reference file
        ref_dir = tmp_path / "references"
        ref_dir.mkdir(parents=True, exist_ok=True)
        import json
        (ref_dir / "cat_data.json").write_text(
            json.dumps({"tags": ["calico cat", "paws"], "notes": "domestic cat whiskers"}),
            encoding="utf-8"
        )

        # Create mock facts file
        facts_dir = tmp_path / "store" / "facts"
        facts_dir.mkdir(parents=True, exist_ok=True)
        (facts_dir / "facts.jsonl").write_text(
            json.dumps({"predicate": "subtype", "value": "manx cat"}) + "\n",
            encoding="utf-8"
        )

        results = tax.search_subtypes_and_parts("cat")
        assert "calico cat" in results["subtypes"]
        assert "manx cat" in results["subtypes"]
        assert "cat paws" in results["parts"]
        assert "cat whiskers" in results["parts"]

    def test_merge_with_hidden(self, tmp_path: Path):
        from unittest.mock import patch, MagicMock
        tax = ConceptTaxonomy(state_dir=tmp_path)

        mock_eye = MagicMock()
        mock_eye.concepts.pairs = {}

        # Real concept network
        real_pair = MagicMock()
        real_pair.kind = "concept"
        mock_eye.concepts.pairs["tabby cat"] = real_pair

        # Hidden network with strong signature on tabby cat
        hidden_pair = MagicMock()
        hidden_pair.kind = "hidden"
        hidden_pair.signature = {"tabby cat": 0.88}
        mock_eye.concepts.pairs["hidden_42"] = hidden_pair

        # Concept relations gram index
        mock_eye.concept_relations.own.names = []
        mock_eye.concept_relations.train.index = {}

        with patch("projects.behemoth_eye.eye.growth.close.merge_close", return_value={"status": "merged"}) as mock_mc:
            merges = tax.merge_with_hidden(mock_eye, "cat")
            assert len(merges) == 1
            assert merges[0]["hidden"] == "hidden_42"
            assert merges[0]["concept"] == "tabby cat"
            assert merges[0]["correlation"] == 0.88
            mock_mc.assert_called_once_with(mock_eye, goes="hidden_42", kept="tabby cat")


class TestAbilityBalancer:
    def test_record_and_update_ability(self, tmp_path: Path):
        balancer = AbilityBalancer(state_dir=tmp_path)
        # First record
        val1 = balancer.record_ability("cat ears", confidence=0.80, drawing_error=0.02)
        assert 0.0 <= val1 <= 1.0
        assert balancer.trials["cat ears"] == 1

        # Second record updates with EMA
        val2 = balancer.record_ability("cat ears", confidence=0.90, drawing_error=0.01)
        assert balancer.trials["cat ears"] == 2
        assert val2 > val1

    def test_equalize_weights_lagging_vs_proficient(self, tmp_path: Path):
        balancer = AbilityBalancer(state_dir=tmp_path)
        # Setup: cat is strong, cat tail is weak
        balancer.record_ability("cat", confidence=0.95, drawing_error=0.01)
        balancer.record_ability("cat paws", confidence=0.75, drawing_error=0.03)
        balancer.record_ability("cat tail", confidence=0.20, drawing_error=0.09)

        weights = balancer.equalize_weights(["cat", "cat paws", "cat tail"])
        # Lagging aspect (cat tail) should have higher training weight
        assert weights["cat tail"] > weights["cat"]
        assert weights["cat tail"] > 1.0
        assert weights["cat"] < 1.0

    def test_prioritize_underperforming(self, tmp_path: Path):
        balancer = AbilityBalancer(state_dir=tmp_path)
        balancer.record_ability("cat", confidence=0.90)
        balancer.record_ability("cat ears", confidence=0.85)
        balancer.record_ability("cat whiskers", confidence=0.30)
        balancer.record_ability("cat paws", confidence=0.40)

        lagging = balancer.prioritize_underperforming(["cat", "cat ears", "cat whiskers", "cat paws"], top_k=2)
        assert lagging[0] == "cat whiskers"
        assert lagging[1] == "cat paws"

    def test_balancer_persistence(self, tmp_path: Path):
        balancer1 = AbilityBalancer(state_dir=tmp_path)
        balancer1.record_ability("siamese cat", confidence=0.72)
        balancer1.save()

        balancer2 = AbilityBalancer(state_dir=tmp_path)
        assert "siamese cat" in balancer2.abilities
        assert balancer2.abilities["siamese cat"] == pytest.approx(0.72, abs=0.05)

    def test_record_visual_operations_pose_and_sharpening(self, tmp_path: Path):
        balancer = AbilityBalancer(state_dir=tmp_path)
        mock_v_ops = {
            "centering": {"score": 0.82},
            "contours": {"score": 0.75},
            "segmentation": {"score": 0.70},
            "frequency": {"high_ratio": 0.25},
            "pose": {"pose_type": "sitting pose", "score": 0.88},
            "sharpening": {"classification": "sharp image", "score": 0.85},
        }
        res = balancer.record_visual_operations("cat", mock_v_ops)
        assert "centering" in res
        assert "pose" in res
        assert "sharpening" in res
        assert "cat sitting pose" in balancer.abilities
        assert "cat sharp image" in balancer.abilities
        assert "cat pose matching" in balancer.abilities


class TestCompetenceMeasure:
    def test_is_competent_without_progress(self):
        # Without progress, requires minimum >= 0.70
        assert is_competent({"minimum": 0.85, "score": 0.90, "complete": True, "explicit": True}) is True
        assert is_competent({"minimum": 0.70, "score": 0.75, "complete": True, "explicit": True}) is True
        assert is_competent({"minimum": 0.65, "score": 0.75, "complete": True, "explicit": True}) is False
        assert is_competent({"minimum": 0.40, "score": 0.60, "complete": True, "explicit": True}) is False

    def test_is_competent_with_progress(self):
        # Intention (2026-10-09, fix 3.1, check B2): the bar relaxes to 0.60 only
        # on progress measured — the drawing error fell — not on rounds passing.
        improved = {"round": 2, "error_before": 0.15, "error_after": 0.10}
        assert is_competent({"minimum": 0.62, "score": 0.70, "complete": True, "explicit": True}, progress=improved) is True
        assert is_competent({"minimum": 0.55, "score": 0.65, "complete": True, "explicit": True}, progress=improved) is False
        assert is_competent({"minimum": 0.62, "score": 0.70, "complete": True, "explicit": True}, progress={"round": 2}) is False
        assert is_competent({"minimum": 0.60, "score": 0.68, "complete": True, "explicit": True},
                            progress={"round": 1, "error_before": 0.15}) is False

    def test_fully_recognised_backward_compatibility(self):
        # When progress is None, maintains strict 1.0 requirement for unit tests
        strict_evidence_pass = {"minimum": 1.0, "score": 1.0, "complete": True, "explicit": True}
        strict_evidence_fail = {"minimum": 0.90, "score": 0.95, "complete": True, "explicit": True}
        assert fully_recognised(strict_evidence_pass, progress=None) is True
        assert fully_recognised(strict_evidence_fail, progress=None) is False

        # When progress is provided, allows competent generation
        progress = {"round": 1}
        assert fully_recognised({"minimum": 0.80, "score": 0.85, "complete": True, "explicit": True}, progress=progress) is True
        assert fully_recognised({"minimum": 0.50, "score": 0.60, "complete": True, "explicit": True}, progress=progress) is False


class TestWarpPicturesNetworkIntegration:
    def test_train_example_activates_subtype_and_part_networks(self, tmp_path: Path):
        from PIL import Image
        import numpy as np
        from projects.behemoth_eye.eye.warp_pictures import EyePictures

        img_path = tmp_path / "test_cat.png"
        img_arr = (np.random.rand(16, 16, 3) * 255).astype(np.uint8)
        Image.fromarray(img_arr).save(img_path)

        model = EyePictures(state_dir=tmp_path, longest=16)
        example = {
            "image_path": str(img_path),
            "tag": "cat",
            "tags": ["cat", "orange tabby", "whiskers", "paws"],
            "score": 1.0,
        }

        result = model.train_example(example, weight=1.0, longest=16, side=True)
        assert result["trained"] == 1
        assert result["subject"] == "cat"

        # Verify all subtypes and parts have become their own networks in the Eye
        tax = model.taxonomy
        networks = tax.get_networks_for(model.eye, "cat")
        assert len(networks["subtypes"]) > 0
        assert len(networks["parts"]) > 0

        # Tabby cat and whiskers/paws should have been activated in trained_secondary
        secondary_concepts = {item["concept"] for item in result["trained_secondary"]}
        assert "tabby cat" in secondary_concepts or "cat whiskers" in secondary_concepts or "cat paws" in secondary_concepts

        # Verify parts registration in warp
        pic_classes = model.warp.parts["pictures"]["classes"]
        assert "tabby cat" in pic_classes
        # Intention (2026-10-09, fix 4.2): the parts the picture's tags name —
        # not every part there could be (no pair per word, 2026-10-04 review).
        assert "cat whiskers" in pic_classes and "cat ears" not in pic_classes
